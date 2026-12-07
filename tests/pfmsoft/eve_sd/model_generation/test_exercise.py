"""Tests for optional database-backed generated model exercising."""

import json
import sys
from collections.abc import Iterator
from dataclasses import replace
from pathlib import Path
from statistics import median
from types import ModuleType
from unittest.mock import Mock

import pytest

from pfmsoft.eve_sd import (
    FileStoreExerciseSource,
    ModelExerciseError,
    ModelExerciseFailure,
    ModelExerciseOptions,
    ModelExerciseTrial,
    ModelFormat,
    SdeDatabase,
    SQLiteExerciseSource,
)
from pfmsoft.eve_sd.database import DATABASE_VERSION
from pfmsoft.eve_sd.file_store import SdeFileStore
from pfmsoft.eve_sd.model_generation.exercise import (
    ExerciseDataset,
    ExerciseRequest,
    _exercise_dataset,  # pyright: ignore[reportPrivateUsage]
    _verify_records,  # pyright: ignore[reportPrivateUsage]
    exercise_models,
)
from tests.pfmsoft.eve_sd.database.test_queries import _write_release  # pyright: ignore[reportPrivateUsage]
from tests.pfmsoft.eve_sd.model_generation.test_generator import (
    SCHEMA,
)
from tests.pfmsoft.eve_sd.model_generation.test_generator import (
    imported_database as imported_database,
)


def test_exercise_verifies_all_formats_and_persists_report(
    imported_database: SdeDatabase, tmp_path: Path
) -> None:
    """Full reads verify nested objects and preserve the caller's import state."""
    original_path = list(sys.path)
    original_modules = {
        name: module
        for name, module in sys.modules.items()
        if name.startswith("eve_sde_")
    }
    result = imported_database.generate_models(
        output=tmp_path / "generated",
        formats=("typeddict", "dataclass", "msgspec"),
        exercise=ModelExerciseOptions(repeats=2),
    )
    report = result.exercise_report
    assert report is not None and report.success
    assert result.exercise_report_path is not None
    saved = json.loads(result.exercise_report_path.read_text(encoding="utf-8"))
    assert saved["schema_version"] == 2
    assert saved["source"]["kind"] == "sqlite"
    assert saved["source"]["sqlite_version"]
    assert isinstance(report.source, SQLiteExerciseSource)
    assert report.source.sqlite_version
    assert saved["success"] is True
    assert len(report.trials) == 12
    assert all(
        trial.status == "passed" and trial.record_count == 1 for trial in report.trials
    )
    assert all(summary.complete_trials == 2 for summary in report.summaries)
    for summary in report.summaries:
        expected = [
            sum(
                row.converted_seconds
                for row in report.trials
                if row.format == summary.format
                and row.trial == trial
                and row.converted_seconds is not None
            )
            for trial in (1, 2)
        ]
        assert summary.converted_median_seconds == median(expected)
    assert len(report.schema_hashes) == 2
    for trial in (1, 2):
        baseline = {
            row.raw_seconds
            for row in report.trials
            if row.trial == trial and row.dataset == "types"
        }
        assert len(baseline) == 1
    assert sys.path == original_path
    assert {
        name: module
        for name, module in sys.modules.items()
        if name.startswith("eve_sde_")
    } == original_modules


def test_exercise_collects_failures_and_attempts_other_datasets(
    imported_database: SdeDatabase, tmp_path: Path
) -> None:
    """Bad records fail two formats without preventing other comparisons."""
    bad: dict[str, object] = {"id": 1, "name": {"en": "x"}, "status": 0, "extra": True}
    good: dict[str, object] = {"id": 2, "name": {"en": "good"}, "status": 1}
    release = _write_release(
        tmp_path,
        release_id="release-2",
        release_date="2026-12-02T11:06:48Z",
        tables={
            "types": ("v2", SCHEMA, [bad]),
            "groups": ("v2", SCHEMA, [bad]),
            "valid": ("v1", SCHEMA, [good]),
        },
    )
    imported_database.import_release(release)
    with pytest.raises(ModelExerciseError) as caught:
        imported_database.generate_models(
            output=tmp_path / "generated",
            formats=("typeddict", "dataclass", "msgspec"),
            exercise=ModelExerciseOptions(),
        )
    error = caught.value
    assert len(error.report.failures) == 4
    assert len(error.report.trials) == 9
    assert sum(row.status == "passed" for row in error.report.trials) == 5
    assert all(
        row.converted_seconds is None and row.record_count is None
        for row in error.report.trials
        if row.status != "passed"
    )
    assert all(path.is_file() for path in error.result.files)
    assert error.result.exercise_report_path is not None
    saved = json.loads(error.result.exercise_report_path.read_text(encoding="utf-8"))
    assert saved["success"] is False
    assert len(saved["failures"]) == 4
    summaries = {item.format: item for item in error.report.summaries}
    assert summaries["typeddict"].complete_trials == 1
    assert summaries["msgspec"].converted_median_seconds is None


def test_exercise_is_opt_in(
    imported_database: SdeDatabase, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Ordinary generation never starts a worker or loads records."""

    def forbidden(*_args: object, **_kwargs: object) -> None:
        pytest.fail("Schema-only generation must not exercise models.")

    monkeypatch.setattr(
        "pfmsoft.eve_sd.model_generation.exercise.exercise_models", forbidden
    )
    monkeypatch.setattr(imported_database, "get_records", forbidden)
    result = imported_database.generate_models(
        output=tmp_path / "generated", formats=("msgspec",)
    )
    assert result.exercise_report is None
    assert result.exercise_report_path is None


@pytest.mark.parametrize("repeats", [0, -1, True, 1.5])
def test_invalid_repeats_are_rejected(repeats: object) -> None:
    """Invalid repeat counts cannot silently produce an empty successful run."""
    with pytest.raises(ValueError, match="positive integer"):
        ModelExerciseOptions(repeats=repeats)  # pyright: ignore[reportArgumentType]


def test_exercise_report_preflight_preserves_outputs(
    imported_database: SdeDatabase, tmp_path: Path
) -> None:
    """An existing report prevents generation before any packages are written."""
    output = tmp_path / "generated"
    output.mkdir()
    report = output / "model-exercise.json"
    report.write_text("keep", encoding="utf-8")
    with pytest.raises(FileExistsError):
        imported_database.generate_models(
            output=output, formats=("msgspec",), exercise=ModelExerciseOptions()
        )
    assert report.read_text(encoding="utf-8") == "keep"
    assert not (output / "eve_sde_msgspec").exists()


def test_worker_detects_stale_metadata_without_blocking_other_formats(
    imported_database: SdeDatabase, tmp_path: Path
) -> None:
    """Metadata mismatches block only the affected format and are reported."""
    result = imported_database.generate_models(
        output=tmp_path / "generated", formats=("dataclass", "msgspec")
    )
    path = result.output / "eve_sde_dataclass" / "converters.py"
    with path.open("a", encoding="utf-8") as file:
        file.write("\nRELEASE_ID = 'wrong-release'\n")
    with pytest.raises(ModelExerciseError) as caught:
        exercise_models(
            imported_database,
            result=result,
            manifest=imported_database.get_release(),
            datasets=tuple(imported_database.list_datasets()),
            options=ModelExerciseOptions(),
            generation_seconds=0.0,
            overwrite=False,
        )
    report = caught.value.report
    assert len(report.failures) == 1
    assert report.failures[0].stage == "import"
    assert all(
        row.status == ("blocked" if row.format == "dataclass" else "passed")
        for row in report.trials
    )


@pytest.mark.parametrize(
    "expression",
    [
        "{**record, 'status': True}",
        "{**record, 'id': 1.0}",
        "{**record, 'scores': {'23': 1.0, '24': 1.5}}",
        "None",
    ],
)
def test_worker_rejects_equal_values_with_wrong_types(
    imported_database: SdeDatabase, tmp_path: Path, expression: str
) -> None:
    """Whole-record verification catches nested scalar and root-type changes."""
    result = imported_database.generate_models(
        output=tmp_path / "generated", formats=("typeddict",)
    )
    path = result.output / "eve_sde_typeddict" / "converters.py"
    with path.open("a", encoding="utf-8") as file:
        file.write(
            "\ndef types(record: dict[str, object]) -> models.TypesRecord:\n"
            f"    return {expression}\n"
        )
    with pytest.raises(ModelExerciseError) as caught:
        exercise_models(
            imported_database,
            result=result,
            manifest=imported_database.get_release(),
            datasets=tuple(imported_database.list_datasets()),
            options=ModelExerciseOptions(),
            generation_seconds=0.0,
            overwrite=False,
        )
    report = caught.value.report
    assert len(report.failures) == 1
    assert report.failures[0].stage == "verification"
    assert report.failures[0].key == 1
    assert (
        next(row for row in report.trials if row.dataset == "groups").status == "passed"
    )


def test_corrupt_baseline_blocks_only_its_dataset(
    imported_database: SdeDatabase, tmp_path: Path
) -> None:
    """An unreadable raw dataset is blocked, not counted as a successful read."""
    with imported_database.connection:
        imported_database.connection.execute(
            "UPDATE records_int SET record_json = ? WHERE content_id IN "
            "(SELECT content_id FROM dataset_content WHERE dataset_name = 'types')",
            (b"[]",),
        )
    with pytest.raises(ModelExerciseError) as caught:
        imported_database.generate_models(
            output=tmp_path / "generated",
            formats=("dataclass", "msgspec"),
            exercise=ModelExerciseOptions(repeats=2),
        )
    report = caught.value.report
    assert len(report.failures) == 2
    assert all(failure.stage == "baseline" for failure in report.failures)
    assert all(
        row.status == ("blocked" if row.dataset == "types" else "passed")
        for row in report.trials
    )
    assert all(summary.complete_trials == 0 for summary in report.summaries)


def test_worker_uses_pinned_historical_release_and_fresh_packages(
    imported_database: SdeDatabase, tmp_path: Path
) -> None:
    """A changed current release and repeated package names cannot mix snapshots."""
    output = tmp_path / "generated"
    old = imported_database.generate_models(output=output, formats=("msgspec",))
    historical = imported_database.get_release()
    datasets = tuple(imported_database.list_datasets())
    release = _write_release(
        tmp_path,
        release_id="release-2",
        release_date="2026-12-02T11:06:48Z",
        tables={
            "types": ("v2", SCHEMA, [{"id": 22, "name": {"en": "new"}, "status": 0}])
        },
    )
    imported_database.import_release(release)
    checked = exercise_models(
        imported_database,
        result=old,
        manifest=historical,
        datasets=datasets,
        options=ModelExerciseOptions(),
        generation_seconds=0.0,
        overwrite=False,
    )
    assert checked.exercise_report is not None
    assert checked.exercise_report.release_id == "release-1"
    assert len(checked.exercise_report.trials) == 2
    marker = output / "unrelated.txt"
    marker.write_text("keep", encoding="utf-8")
    current = imported_database.generate_models(
        output=output,
        formats=("msgspec",),
        overwrite=True,
        exercise=ModelExerciseOptions(),
    )
    assert current.exercise_report is not None and current.exercise_report.success
    assert current.exercise_report.release_id == "release-2"
    assert len(current.exercise_report.trials) == 1
    assert marker.read_text(encoding="utf-8") == "keep"


def test_empty_and_string_key_datasets(tmp_path: Path) -> None:
    """Empty full reads and string keys participate in normal complete trials."""
    schema: dict[str, object] = {
        "type": "object",
        "x-sde-key": "name",
        "properties": {"name": {"type": "string"}},
        "required": ["name"],
        "additionalProperties": False,
    }
    release = _write_release(
        tmp_path,
        release_id="release-1",
        release_date="2026-12-01T11:07:01Z",
        tables={
            "names": ("v1", schema, [{"name": "001"}, {"name": "x"}]),
            "empty": ("v1", schema, []),
        },
    )
    with SdeDatabase.create(tmp_path / "sde.db", tenant="test") as database:
        database.import_release(release)
        result = database.generate_models(
            output=tmp_path / "generated",
            formats=("typeddict", "dataclass", "msgspec"),
            datasets=("names", "empty"),
            exercise=ModelExerciseOptions(),
        )
    report = result.exercise_report
    assert report is not None and report.success
    assert len(report.trials) == 6
    assert all(
        row.record_count == (0 if row.dataset == "empty" else 2)
        for row in report.trials
    )


def test_unexpected_worker_failure_is_explicit(
    imported_database: SdeDatabase, tmp_path: Path
) -> None:
    """A worker crash is not converted into an ordinary failed-record report."""
    result = imported_database.generate_models(
        output=tmp_path / "generated", formats=("msgspec",)
    )
    path = result.output / "eve_sde_msgspec" / "converters.py"
    with path.open("a", encoding="utf-8") as file:
        file.write("\nraise RuntimeError('unexpected worker defect')\n")
    with pytest.raises(RuntimeError, match="unexpected worker defect"):
        exercise_models(
            imported_database,
            result=result,
            manifest=imported_database.get_release(),
            datasets=tuple(imported_database.list_datasets()),
            options=ModelExerciseOptions(),
            generation_seconds=0.0,
            overwrite=False,
        )
    assert not (result.output / "model-exercise.json").exists()
    assert all(path.is_file() for path in result.files)


@pytest.mark.parametrize(
    "converted",
    [[], [("1", {"id": 1})], [(2, {"id": 1})]],
)
def test_verification_rejects_count_and_key_changes(
    converted: list[tuple[int | str, object]],
) -> None:
    """Full-record comparison cannot hide dropped records or changed key types."""
    with pytest.raises(ValueError, match="records|Key mismatch"):
        _verify_records(
            [(1, {"id": 1})],
            converted,
            root=dict,
            format_name="typeddict",
            missing=None,
        )


def test_worker_rejects_changed_schema_identity(
    imported_database: SdeDatabase, tmp_path: Path
) -> None:
    """A changed selected schema blocks its dataset without masking other results."""
    result = imported_database.generate_models(
        output=tmp_path / "generated", formats=("msgspec",)
    )
    snapshots = tuple(
        replace(item, schema_hash="wrong") if item.name == "types" else item
        for item in imported_database.list_datasets()
    )
    with pytest.raises(ModelExerciseError) as caught:
        exercise_models(
            imported_database,
            result=result,
            manifest=imported_database.get_release(),
            datasets=snapshots,
            options=ModelExerciseOptions(),
            generation_seconds=0.0,
            overwrite=False,
        )
    assert caught.value.report.failures[0].stage == "source"
    assert {row.dataset: row.status for row in caught.value.report.trials} == {
        "groups": "passed",
        "types": "blocked",
    }


def test_exercising_rejects_an_active_transaction(
    imported_database: SdeDatabase, tmp_path: Path
) -> None:
    """A separate worker must not pretend to see the caller's uncommitted state."""
    imported_database.connection.execute("BEGIN")
    output = tmp_path / "generated"
    try:
        with pytest.raises(ValueError, match="transaction"):
            imported_database.generate_models(
                output=output, formats=("msgspec",), exercise=ModelExerciseOptions()
            )
    finally:
        imported_database.connection.rollback()
    assert not output.exists()


def test_file_store_generates_and_exercises_models(
    tmp_path: Path,
) -> None:
    """The file-store backend generates models and reports its source hashes."""
    release = _write_release(
        tmp_path,
        release_id="release-1",
        release_date="2026-12-01T11:07:01Z",
        tables={
            "types": (
                "v1",
                SCHEMA,
                [{"id": 1, "name": {"en": "one"}, "status": 1}],
            ),
            "groups": (
                "v1",
                SCHEMA,
                [{"id": 2, "name": {"en": "group"}, "status": 0}],
            ),
        },
    )
    store = SdeFileStore.create(tmp_path / "store", tenant="test")
    store.import_release(release)

    result = store.generate_models(
        output=tmp_path / "generated",
        formats=("typeddict", "dataclass", "msgspec"),
        exercise=ModelExerciseOptions(repeats=2),
    )

    report = result.exercise_report
    assert report is not None and report.success
    assert report.schema_version == 2
    assert isinstance(report.source, FileStoreExerciseSource)
    assert report.source.format_version == 1
    assert report.source.asset_hashes == store.dataset_hashes()
    assert len(report.trials) == 12
    assert all(
        trial.status == "passed" and trial.record_count == 1 for trial in report.trials
    )
    assert report.method.startswith("Wall-clock JSONL iterator reads")
    assert "verified in a separate untimed read" in report.method


def test_file_store_verification_is_outside_conversion_timer(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A separate verification pass cannot inflate the converted-read timing."""
    store = SdeFileStore.create(tmp_path / "store", tenant="test")
    dataset = ExerciseDataset("types", "hash", "id", "integer", None)
    request = ExerciseRequest(
        source_kind="file_store",
        source_path=str(store.path),
        source_format_version=1,
        source_asset_hashes={},
        tenant=store.tenant,
        output="",
        release_id="release-1",
        build_number=1,
        release_date="2026-12-01T00:00:00Z",
        datasets=(dataset,),
        formats=("typeddict",),
        options=ModelExerciseOptions(),
        generation_seconds=0.0,
    )
    clock = [0.0]
    reads = [0]

    def read(*_args: object, **_kwargs: object) -> Iterator[dict[str, object]]:
        reads[0] += 1
        clock[0] += 2.0
        yield {"id": 1}

    def verify(*_args: object, **_kwargs: object) -> None:
        clock[0] += 100.0

    def convert(record: dict[str, object]) -> dict[str, object]:
        clock[0] += 3.0
        return record

    monkeypatch.setattr(store, "iter_records", read)
    monkeypatch.setattr(
        "pfmsoft.eve_sd.model_generation.exercise.perf_counter", lambda: clock[0]
    )
    monkeypatch.setattr(
        "pfmsoft.eve_sd.model_generation.exercise._converter",
        Mock(return_value=(convert, dict, None)),
    )
    monkeypatch.setattr(
        "pfmsoft.eve_sd.model_generation.exercise._verify_file_store_record", verify
    )
    trials: list[ModelExerciseTrial] = []
    failures: list[ModelExerciseFailure] = []
    _exercise_dataset(
        store, request, dataset, {"typeddict": ModuleType("test")}, trials, failures
    )
    assert not failures
    assert reads[0] == 3
    assert trials[0].raw_seconds == 2.0
    assert trials[0].converted_seconds == 5.0
    assert clock[0] == 112.0


@pytest.mark.parametrize("changed_count", [False, True])
def test_file_store_separate_verification_detects_failures(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, changed_count: bool
) -> None:
    """Value mismatches and records disappearing during verification fail the trial."""
    store = SdeFileStore.create(tmp_path / "store", tenant="test")
    dataset = ExerciseDataset("types", "hash", "id", "integer", None)
    request = ExerciseRequest(
        source_kind="file_store",
        source_path=str(store.path),
        source_format_version=1,
        source_asset_hashes={},
        tenant=store.tenant,
        output="",
        release_id="release-1",
        build_number=1,
        release_date="2026-12-01T00:00:00Z",
        datasets=(dataset,),
        formats=("typeddict",),
        options=ModelExerciseOptions(),
        generation_seconds=0.0,
    )
    reads = [0]

    def read(*_args: object, **_kwargs: object) -> Iterator[dict[str, object]]:
        reads[0] += 1
        if not changed_count or reads[0] != 3:
            yield {"id": 1}

    def convert(record: dict[str, object]) -> dict[str, object]:
        return record if changed_count else {"id": 2}

    monkeypatch.setattr(store, "iter_records", read)
    monkeypatch.setattr(
        "pfmsoft.eve_sd.model_generation.exercise._converter",
        Mock(return_value=(convert, dict, None)),
    )
    trials: list[ModelExerciseTrial] = []
    failures: list[ModelExerciseFailure] = []
    _exercise_dataset(
        store, request, dataset, {"typeddict": ModuleType("test")}, trials, failures
    )
    assert len(failures) == 1
    assert failures[0].stage == "verification"
    assert trials[0].status == "failed"
    assert trials[0].converted_seconds is None


def test_exercise_report_cannot_replace_the_source_database(
    imported_database: SdeDatabase, tmp_path: Path
) -> None:
    """Even overwrite cannot replace an unusually named source with its report."""
    source = tmp_path / "model-exercise.json"
    original = imported_database.path.read_bytes()
    source.write_bytes(original)
    with SdeDatabase.open(source) as database:
        with pytest.raises(ValueError, match="source database"):
            database.generate_models(
                output=tmp_path,
                formats=("msgspec",),
                overwrite=True,
                exercise=ModelExerciseOptions(),
            )
    assert source.read_bytes() == original
    assert not (tmp_path / "eve_sde_msgspec").exists()


@pytest.mark.parametrize("unexpected_error", [False, True])
def test_verification_is_outside_timers_and_unexpected_errors_propagate(
    imported_database: SdeDatabase,
    monkeypatch: pytest.MonkeyPatch,
    unexpected_error: bool,
) -> None:
    """Slow verification is excluded; verifier defects are not record failures."""
    clock = [0.0]

    def read(
        *_args: object, **_kwargs: object
    ) -> list[tuple[int | str, dict[str, object]]]:
        clock[0] += 2.0
        return [(1, {"id": 1})]

    def verify(*_args: object, **_kwargs: object) -> None:
        if unexpected_error:
            raise TypeError("unexpected verifier defect")
        clock[0] += 100.0

    monkeypatch.setattr(imported_database, "get_records", read)
    monkeypatch.setattr(
        "pfmsoft.eve_sd.model_generation.exercise.perf_counter", lambda: clock[0]
    )
    monkeypatch.setattr(
        "pfmsoft.eve_sd.model_generation.exercise._converter",
        Mock(return_value=(dict, dict, None)),
    )
    monkeypatch.setattr(
        "pfmsoft.eve_sd.model_generation.exercise._verify_records", verify
    )
    manifest = imported_database.get_release()
    summary = next(
        item for item in imported_database.list_datasets() if item.name == "types"
    )
    dataset = ExerciseDataset(
        name=summary.name,
        schema_hash=summary.schema_hash,
        key_field=summary.key_field,
        key_type=summary.key_type,
        record_count=summary.record_count,
    )
    request = ExerciseRequest(
        source_kind="sqlite",
        source_path=str(imported_database.path),
        source_format_version=DATABASE_VERSION,
        source_asset_hashes={},
        tenant=imported_database.tenant,
        output="",
        release_id=manifest.release_id,
        build_number=manifest.build_number,
        release_date=manifest.release_date.isoformat(),
        datasets=(dataset,),
        formats=("typeddict",),
        options=ModelExerciseOptions(),
        generation_seconds=0.0,
    )
    trials: list[ModelExerciseTrial] = []
    failures: list[ModelExerciseFailure] = []
    modules: dict[ModelFormat, ModuleType] = {"typeddict": ModuleType("test")}
    if unexpected_error:
        with pytest.raises(TypeError, match="unexpected verifier defect"):
            _exercise_dataset(
                imported_database, request, dataset, modules, trials, failures
            )
    else:
        _exercise_dataset(
            imported_database, request, dataset, modules, trials, failures
        )
        assert not failures
        assert trials[0].raw_seconds == 2.0
        assert trials[0].converted_seconds == 2.0
        assert clock[0] == 104.0
