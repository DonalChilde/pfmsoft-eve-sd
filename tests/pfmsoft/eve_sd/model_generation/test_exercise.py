"""Tests for optional database-backed generated model exercising."""

import json
import sys
from collections.abc import Iterator
from dataclasses import dataclass, replace
from enum import IntEnum
from pathlib import Path
from statistics import median
from types import ModuleType
from typing import TypedDict
from unittest.mock import Mock

import msgspec
import pytest

from pfmsoft.eve_sd import (
    FileStoreExerciseSource,
    LocalizedLanguage,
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
    _converter,  # pyright: ignore[reportPrivateUsage]
    _exercise_dataset,  # pyright: ignore[reportPrivateUsage]
    _normalize,  # pyright: ignore[reportPrivateUsage]
    _same_value,  # pyright: ignore[reportPrivateUsage]
    _verify_records,  # pyright: ignore[reportPrivateUsage]
    exercise_models,
    run_exercise,
)
from tests.pfmsoft.eve_sd.database.test_queries import _write_release  # pyright: ignore[reportPrivateUsage]
from tests.pfmsoft.eve_sd.model_generation.test_generator import (
    SCHEMA,
)
from tests.pfmsoft.eve_sd.model_generation.test_generator import (
    imported_database as imported_database,  # noqa: PLC0414 - Pytest fixture re-export.
)
from tests.pfmsoft.eve_sd.test_localization import (
    _write_localized_release,  # pyright: ignore[reportPrivateUsage]
)


@pytest.mark.parametrize("backend", ["sqlite", "file_store"])
def test_exercise_localized_models(backend: str, tmp_path: Path) -> None:
    """Localized exercising compares localized reads and keeps a separate report."""
    release = _write_localized_release(tmp_path)
    source: SdeDatabase | SdeFileStore = (
        SdeDatabase.init(tmp_path / "sde.db", tenant="test")
        if backend == "sqlite"
        else SdeFileStore.init(tmp_path / "store", tenant="test")
    )
    source.sync(release)
    try:
        result = source.generate_models(
            output=tmp_path / "generated",
            formats=("typeddict", "dataclass", "msgspec"),
            localized=True,
            exercise=ModelExerciseOptions(language=LocalizedLanguage.DE),
        )
    finally:
        if isinstance(source, SdeDatabase):
            source.close()

    report = result.exercise_report
    assert report is not None and report.success
    assert report.localized == "de"
    assert [trial.record_count for trial in report.trials] == [3, 3, 3]
    assert result.exercise_report_path == (
        tmp_path / "generated" / "model-exercise-localized.json"
    )
    assert not (tmp_path / "generated" / "model-exercise.json").exists()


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
    assert saved["schema_version"] == 3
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
    imported_database.sync(release)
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


@pytest.mark.parametrize("repeats_json", ["0", "-1", "true", "1.5"])
def test_invalid_repeats_are_rejected(repeats_json: str) -> None:
    """Invalid repeat counts cannot silently produce an empty successful run."""
    repeats = json.loads(repeats_json)
    with pytest.raises(ValueError, match="positive integer"):
        ModelExerciseOptions(repeats=repeats)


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
    imported_database.sync(release)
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
    with SdeDatabase.init(tmp_path / "sde.db", tenant="test") as database:
        database.sync(release)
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


def test_invalid_worker_report_is_explicit(
    imported_database: SdeDatabase,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A successful worker with invalid output is not treated as a report."""
    result = imported_database.generate_models(
        output=tmp_path / "generated", formats=("msgspec",)
    )
    process = Mock(returncode=0, stdout=b"not-json", stderr=b"")
    monkeypatch.setattr(
        "pfmsoft.eve_sd.model_generation.exercise.subprocess.run",
        Mock(return_value=process),
    )

    with pytest.raises(RuntimeError, match="invalid report"):
        exercise_models(
            imported_database,
            result=result,
            manifest=imported_database.get_release(),
            datasets=tuple(imported_database.list_datasets()),
            options=ModelExerciseOptions(),
            generation_seconds=0.0,
            overwrite=False,
        )


def test_exercise_rejects_unsupported_source(
    imported_database: SdeDatabase, tmp_path: Path
) -> None:
    """Exercise requests require one of the supported public backends."""
    result = imported_database.generate_models(
        output=tmp_path / "generated", formats=("msgspec",)
    )

    with pytest.raises(TypeError, match="Unsupported model source"):
        exercise_models(
            Mock(),
            result=result,
            manifest=imported_database.get_release(),
            datasets=tuple(imported_database.list_datasets()),
            options=ModelExerciseOptions(),
            generation_seconds=0.0,
            overwrite=False,
        )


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


def test_run_exercise_builds_sqlite_report(
    imported_database: SdeDatabase, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The in-process worker assembles SQLite source and trial metadata."""
    manifest = imported_database.get_release()
    datasets = tuple(imported_database.list_datasets())
    request = ExerciseRequest(
        source_kind="sqlite",
        source_path=str(imported_database.path),
        source_format_version=DATABASE_VERSION,
        source_asset_hashes={},
        tenant=imported_database.tenant,
        output=".",
        release_id=manifest.release_id,
        build_number=manifest.build_number,
        release_date=manifest.release_date.isoformat().replace("+00:00", "Z"),
        datasets=tuple(
            ExerciseDataset(
                item.name,
                item.schema_hash,
                item.key_field,
                item.key_type,
                item.record_count,
            )
            for item in datasets
        ),
        formats=("typeddict",),
        options=ModelExerciseOptions(),
        generation_seconds=1.5,
    )

    def exercise(
        _source: SdeDatabase | SdeFileStore,
        _request: ExerciseRequest,
        dataset: ExerciseDataset,
        _modules: dict[ModelFormat, ModuleType],
        trials: list[ModelExerciseTrial],
        _failures: list[ModelExerciseFailure],
    ) -> None:
        trials.append(
            ModelExerciseTrial(
                dataset.name,
                "typeddict",
                1,
                "passed",
                record_count=1,
                raw_seconds=0.2,
                converted_seconds=0.3,
            )
        )

    monkeypatch.setattr(
        "pfmsoft.eve_sd.model_generation.exercise._load_format",
        Mock(return_value=ModuleType("converters")),
    )
    monkeypatch.setattr(
        "pfmsoft.eve_sd.model_generation.exercise._exercise_dataset", exercise
    )
    monkeypatch.setattr(sys, "path", [*sys.path])

    report = run_exercise(request)

    assert report.success
    assert isinstance(report.source, SQLiteExerciseSource)
    assert len(report.trials) == len(datasets)
    assert all(summary.complete_trials == 1 for summary in report.summaries)


def test_run_exercise_builds_file_store_report(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The in-process worker preserves file-store asset identities."""
    release = _write_release(
        tmp_path,
        release_id="release-1",
        release_date="2026-12-01T00:00:00Z",
        tables={"types": ("v1", SCHEMA, [{"id": 1}])},
    )
    store = SdeFileStore.init(tmp_path / "store", tenant="test")
    store.sync(release)
    manifest = store.get_release()
    datasets = store.list_datasets()
    request = ExerciseRequest(
        source_kind="file_store",
        source_path=str(store.path),
        source_format_version=1,
        source_asset_hashes=store.dataset_hashes(),
        tenant=store.tenant,
        output=".",
        release_id=manifest.release_id,
        build_number=manifest.build_number,
        release_date=manifest.release_date.isoformat().replace("+00:00", "Z"),
        datasets=tuple(
            ExerciseDataset(
                item.name,
                item.schema_hash,
                item.key_field,
                item.key_type,
                None,
            )
            for item in datasets
        ),
        formats=("dataclass",),
        options=ModelExerciseOptions(),
        generation_seconds=0.0,
    )
    monkeypatch.setattr(
        "pfmsoft.eve_sd.model_generation.exercise._load_format",
        Mock(return_value=ModuleType("converters")),
    )
    monkeypatch.setattr(
        "pfmsoft.eve_sd.model_generation.exercise._exercise_dataset",
        Mock(),
    )
    monkeypatch.setattr(sys, "path", [*sys.path])

    report = run_exercise(request)

    assert report.success
    assert isinstance(report.source, FileStoreExerciseSource)
    assert report.source.asset_hashes == request.source_asset_hashes
    assert report.method.startswith("Wall-clock JSONL iterator reads")


def test_run_exercise_reports_import_and_missing_source_failures(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Worker setup failures block every requested trial and remain explicit."""
    request = ExerciseRequest(
        source_kind="sqlite",
        source_path=str(tmp_path / "missing.db"),
        source_format_version=DATABASE_VERSION,
        source_asset_hashes={},
        tenant="test",
        output=".",
        release_id="release-1",
        build_number=2026,
        release_date="2026-12-01T00:00:00Z",
        datasets=(ExerciseDataset("types", "hash", "id", "integer", 1),),
        formats=("typeddict",),
        options=ModelExerciseOptions(repeats=2),
        generation_seconds=0.0,
    )

    def import_failure(*_args: object, **_kwargs: object) -> ModuleType:
        raise ImportError("broken generated package")

    monkeypatch.setattr(
        "pfmsoft.eve_sd.model_generation.exercise._load_format", import_failure
    )
    monkeypatch.setattr(sys, "path", [*sys.path])

    report = run_exercise(request)

    assert not report.success
    assert [failure.stage for failure in report.failures] == ["import", "source"]
    assert len(report.trials) == 2
    assert all(trial.status == "blocked" for trial in report.trials)
    assert report.summaries[0].complete_trials == 0


def test_run_exercise_blocks_stale_dataset_metadata(
    imported_database: SdeDatabase, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A dataset changed after generation blocks only that dataset."""
    manifest = imported_database.get_release()
    datasets = tuple(imported_database.list_datasets())
    request = ExerciseRequest(
        source_kind="sqlite",
        source_path=str(imported_database.path),
        source_format_version=DATABASE_VERSION,
        source_asset_hashes={},
        tenant=imported_database.tenant,
        output=".",
        release_id=manifest.release_id,
        build_number=manifest.build_number,
        release_date=manifest.release_date.isoformat().replace("+00:00", "Z"),
        datasets=tuple(
            ExerciseDataset(
                item.name,
                "stale" if item.name == "types" else item.schema_hash,
                item.key_field,
                item.key_type,
                item.record_count,
            )
            for item in datasets
        ),
        formats=("typeddict",),
        options=ModelExerciseOptions(repeats=2),
        generation_seconds=0.0,
    )
    monkeypatch.setattr(
        "pfmsoft.eve_sd.model_generation.exercise._load_format",
        Mock(return_value=ModuleType("converters")),
    )
    exercised: list[str] = []

    def exercise(
        _source: SdeDatabase | SdeFileStore,
        _request: ExerciseRequest,
        dataset: ExerciseDataset,
        _modules: dict[ModelFormat, ModuleType],
        trials: list[ModelExerciseTrial],
        _failures: list[ModelExerciseFailure],
    ) -> None:
        exercised.append(dataset.name)
        trials.extend(
            ModelExerciseTrial(dataset.name, "typeddict", trial, "passed")
            for trial in (1, 2)
        )

    monkeypatch.setattr(
        "pfmsoft.eve_sd.model_generation.exercise._exercise_dataset", exercise
    )
    monkeypatch.setattr(sys, "path", [*sys.path])

    report = run_exercise(request)

    assert not report.success
    assert exercised == ["groups"]
    assert [failure.stage for failure in report.failures] == ["source"]
    assert sum(trial.status == "blocked" for trial in report.trials) == 2


def test_normalization_preserves_unset_fields_and_json_types() -> None:
    """Normalization supports generated representations without coercing values."""
    missing = object()

    @dataclass
    class Data:
        required: int
        omitted: object = missing

    class Struct(msgspec.Struct):
        required: int
        omitted: int | msgspec.UnsetType = msgspec.UNSET

    class State(IntEnum):
        READY = 1

    assert _normalize(Data(1), missing=missing) == {"required": 1}
    assert _normalize(Struct(1), missing=missing) == {"required": 1}
    assert _normalize(
        {"state": State.READY, "items": [State.READY]}, missing=missing
    ) == {
        "state": 1,
        "items": [1],
    }
    assert not _same_value(1, 1.0)
    assert not _same_value([1], [1, 2])
    assert not _same_value({"id": 1}, {"id": 2})


def test_converter_validates_generated_contract() -> None:
    """Generated converters must be callable, annotated, and use the right model."""

    class TypedRecord(TypedDict):
        id: int

    class DataRecord(msgspec.Struct):
        id: int

    def typed(record: dict[str, object]) -> TypedRecord:
        record_id = record["id"]
        assert isinstance(record_id, int)
        return TypedRecord(id=record_id)

    module = ModuleType("converter")
    module.__dict__["typed"] = typed
    module.__dict__["unannotated"] = lambda record: record
    module.__dict__["msgspec"] = typed

    converter, root, missing = _converter(module, "typed", "typeddict")
    assert converter({"id": 1}) == {"id": 1}
    assert root is TypedRecord
    assert missing is msgspec.UNSET

    with pytest.raises(TypeError, match="Missing generated converter"):
        _converter(module, "missing", "typeddict")
    with pytest.raises(TypeError, match="no model return annotation"):
        _converter(module, "unannotated", "typeddict")
    with pytest.raises(ValueError, match="wrong model representation"):
        _converter(module, "msgspec", "msgspec")

    msgspec_record = Mock(return_value=DataRecord(1))
    msgspec_record.__annotations__ = {"return": DataRecord}
    module.__dict__["msgspec_record"] = msgspec_record
    converted, root, missing = _converter(module, "msgspec_record", "msgspec")
    assert converted({"id": 1}) == DataRecord(1)
    assert root is DataRecord
    assert missing is msgspec.UNSET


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
    store = SdeFileStore.init(tmp_path / "store", tenant="test")
    store.sync(release)

    result = store.generate_models(
        output=tmp_path / "generated",
        formats=("typeddict", "dataclass", "msgspec"),
        exercise=ModelExerciseOptions(repeats=2),
    )

    report = result.exercise_report
    assert report is not None and report.success
    assert report.schema_version == 3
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
    store = SdeFileStore.init(tmp_path / "store", tenant="test")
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
    store = SdeFileStore.init(tmp_path / "store", tenant="test")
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
    with (
        SdeDatabase.open(source) as database,
        pytest.raises(ValueError, match="source database"),
    ):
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
