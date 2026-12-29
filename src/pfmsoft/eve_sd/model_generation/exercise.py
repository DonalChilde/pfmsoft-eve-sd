"""Exercise generated packages against a pinned storage release in a worker."""

import gc
import importlib
import platform
import sqlite3
import subprocess
import sys
from collections.abc import Callable, Sequence
from dataclasses import dataclass, fields, is_dataclass, replace
from enum import IntEnum
from pathlib import Path
from statistics import median
from tempfile import TemporaryDirectory
from time import perf_counter
from types import ModuleType
from typing import Literal, cast, get_type_hints, is_typeddict

import msgspec

from pfmsoft.eve_sd.database import DATABASE_VERSION, SdeDatabase
from pfmsoft.eve_sd.errors import ModelExerciseError, SdeError
from pfmsoft.eve_sd.file_store import FILE_STORE_VERSION, SdeFileStore
from pfmsoft.eve_sd.file_store.store import FileDatasetSummary
from pfmsoft.eve_sd.localization import LocalizedLanguage
from pfmsoft.eve_sd.model_generation.models import (
    FileStoreExerciseSource,
    ModelExerciseFailure,
    ModelExerciseOptions,
    ModelExerciseReport,
    ModelExerciseSummary,
    ModelExerciseTrial,
    ModelFormat,
    ModelGenerationResult,
    SQLiteExerciseSource,
    exercise_report_name,
    model_package_name,
)
from pfmsoft.eve_sd.model_generation.source import ModelSource
from pfmsoft.eve_sd.models import DatasetSummary, KeyType, ReleaseManifest

type Converter = Callable[[dict[str, object]], object]
_SOURCE_ERRORS = (SdeError, OSError, ValueError)
_SQLITE_METHOD = (
    "Wall-clock full-list get_records(): SQLite reads, JSON decoding, optional "
    "conversion. One shared raw baseline per dataset/trial, then selected formats "
    "in reported order. No warmup or cache flushing. GC collected before each read "
    "and left enabled during reads. Worker startup, imports, verification, report "
    "writing and result disposal excluded. Summaries are medians of complete "
    "per-trial totals across all selected datasets, not sums across repeats. "
    "TypedDict is an identity cast; this is not full JSON Schema validation."
)
_FILE_STORE_METHOD = (
    "Wall-clock JSONL iterator reads and optional conversion, consuming records "
    "without materializing the dataset. One shared raw baseline per dataset/trial, "
    "then selected formats in reported order. Each format is converted again and "
    "verified in a separate untimed read. No warmup or cache flushing; GC collected "
    "before timed reads and left enabled. Worker startup, imports, verification and "
    "report writing excluded. Streaming includes incremental result disposal. "
    "Summaries are medians of complete per-trial totals across all selected datasets. "
    "TypedDict is an identity cast; this is not full JSON Schema validation. "
    "Digest verification is separate and on demand."
)


_LOCALIZED_METHOD = (
    "Both baseline and converted reads apply localization, so both timings include it."
)


class ExerciseDataset(msgspec.Struct):
    """Worker metadata for one selected dataset, independent of backend indexes."""

    name: str
    schema_hash: str
    key_field: str
    key_type: KeyType
    record_count: int | None


@dataclass(frozen=True, slots=True)
class ExerciseRequest:
    """Internal, JSON-serializable worker input with resolved source identities."""

    source_kind: Literal["sqlite", "file_store"]
    source_path: str
    source_format_version: int
    source_asset_hashes: dict[str, str]
    tenant: str
    output: str
    release_id: str
    build_number: int
    release_date: str
    datasets: tuple[ExerciseDataset, ...]
    formats: tuple[ModelFormat, ...]
    options: ModelExerciseOptions
    generation_seconds: float
    localized: LocalizedLanguage | None = None


def exercise_models(
    database: ModelSource,
    *,
    result: ModelGenerationResult,
    manifest: ReleaseManifest,
    datasets: Sequence[DatasetSummary | FileDatasetSummary],
    options: ModelExerciseOptions,
    generation_seconds: float,
    overwrite: bool,
    localized: bool = False,
) -> ModelGenerationResult:
    """Run isolated verification and atomically persist its completed report.

    Raises:
        ModelExerciseError: If completed comparisons contain failures.
        RuntimeError: If the worker crashes or returns an invalid report.
        OSError: If the worker cannot start or the report cannot be persisted.
    """
    if isinstance(database, SdeDatabase):
        source_kind: Literal["sqlite", "file_store"] = "sqlite"
        source_format_version = DATABASE_VERSION
        source_asset_hashes: dict[str, str] = {}
    elif isinstance(database, SdeFileStore):
        source_kind = "file_store"
        source_format_version = FILE_STORE_VERSION
        source_asset_hashes = database.dataset_hashes(manifest.release_id)
    else:
        raise TypeError(f"Unsupported model source: {type(database).__name__}")
    exercise_datasets = tuple(
        ExerciseDataset(
            name=item.name,
            schema_hash=item.schema_hash,
            key_field=item.key_field,
            key_type=item.key_type,
            record_count=(
                item.record_count if isinstance(item, DatasetSummary) else None
            ),
        )
        for item in datasets
    )
    request = ExerciseRequest(
        source_kind=source_kind,
        source_path=str(database.path.resolve()),
        source_format_version=source_format_version,
        source_asset_hashes=source_asset_hashes,
        tenant=database.tenant,
        output=str(result.output.resolve()),
        release_id=manifest.release_id,
        build_number=manifest.build_number,
        release_date=manifest.release_date.isoformat().replace("+00:00", "Z"),
        datasets=exercise_datasets,
        formats=result.formats,
        options=options,
        generation_seconds=generation_seconds,
        localized=options.language if localized else None,
    )
    report_path = result.output / exercise_report_name(localized=localized)
    with TemporaryDirectory(prefix=".eve-sd-exercise-", dir=result.output) as directory:
        temporary = Path(directory)
        # A fresh cache location also prevents reading stale generated bytecode.
        process = subprocess.run(
            [
                sys.executable,
                "-B",
                "-X",
                f"pycache_prefix={temporary / 'cache'}",
                "-m",
                "pfmsoft.eve_sd.model_generation._worker",
            ],
            input=msgspec.json.encode(request),
            capture_output=True,
            check=False,
        )
        if process.returncode:
            raise RuntimeError(
                f"Model exercise worker failed ({process.returncode}): "
                f"{process.stderr.decode('utf-8', errors='replace')}"
            )
        try:
            report = msgspec.json.decode(process.stdout, type=ModelExerciseReport)
        except msgspec.DecodeError as error:
            raise RuntimeError(
                "Model exercise worker returned an invalid report."
            ) from error
        pending = temporary / "report.json"
        pending.write_bytes(msgspec.json.format(msgspec.json.encode(report)) + b"\n")
        if overwrite:
            pending.replace(report_path)
        else:
            report_path.hardlink_to(pending)
    completed = replace(
        result, exercise_report=report, exercise_report_path=report_path
    )
    if not report.success:
        raise ModelExerciseError(result=completed, report=report)
    return completed


def _normalize(value: object, *, missing: object) -> object:
    """Normalize generated objects without conflating unset fields and nulls."""
    if isinstance(value, IntEnum):
        return int(value)
    if isinstance(value, dict):
        mapping = cast(dict[str, object], value)
        return {key: _normalize(item, missing=missing) for key, item in mapping.items()}
    if isinstance(value, list):
        return [_normalize(item, missing=missing) for item in cast(list[object], value)]
    if isinstance(value, msgspec.Struct):
        names = value.__struct_fields__
    elif is_dataclass(value) and not isinstance(value, type):
        names = tuple(field.name for field in fields(value))
    else:
        return value
    normalized: dict[str, object] = {}
    for name in names:
        item: object = getattr(value, name)
        if item is not missing and item is not msgspec.UNSET:
            normalized[name] = _normalize(item, missing=missing)
    return normalized


def _same_value(left: object, right: object) -> bool:
    """Compare normalized JSON recursively, retaining scalar type distinctions."""
    if type(left) is not type(right):
        return False
    if isinstance(left, dict):
        first = cast(dict[str, object], left)
        second = cast(dict[str, object], right)
        return first.keys() == second.keys() and all(
            _same_value(value, second[key]) for key, value in first.items()
        )
    if isinstance(left, list):
        first_list = cast(list[object], left)
        second_list = cast(list[object], right)
        return len(first_list) == len(second_list) and all(
            _same_value(a, b) for a, b in zip(first_list, second_list, strict=True)
        )
    return left == right


class _VerificationError(ValueError):
    """A record mismatch with its typed lookup key."""

    def __init__(self, message: str, *, key: int | str | None = None) -> None:
        self.key = key
        super().__init__(message)


def _verify_records(
    raw: list[tuple[int | str, dict[str, object]]],
    converted: list[tuple[int | str, object]],
    *,
    root: type[object],
    format_name: ModelFormat,
    missing: object,
) -> None:
    """Check all keys, root representations, and recursively normalized values."""
    if len(raw) != len(converted):
        raise _VerificationError(f"Expected {len(raw)} records, got {len(converted)}.")
    for (raw_key, original), (key, record) in zip(raw, converted, strict=True):
        if type(raw_key) is not type(key) or raw_key != key:
            raise _VerificationError(
                f"Key mismatch: {raw_key!r} != {key!r}.", key=raw_key
            )
        normalized = _normalize(record, missing=missing)
        expected = dict if format_name == "typeddict" else root
        if type(record) is not expected:
            raise _VerificationError(
                "Converted root has the wrong model type.", key=key
            )
        if not _same_value(original, normalized):
            raise _VerificationError(
                "Converted record changed values or types.", key=key
            )


def _load_format(request: ExerciseRequest, format_name: ModelFormat) -> ModuleType:
    """Import the written package and check both modules' release metadata."""
    package = model_package_name(format_name, localized=request.localized is not None)
    converters = importlib.import_module(f"{package}.converters")
    models = importlib.import_module(f"{package}.models")
    metadata: dict[str, object] = {
        "RELEASE_ID": request.release_id,
        "BUILD_NUMBER": request.build_number,
        "RELEASE_DATE": request.release_date,
    }
    for module, filename in ((models, "models.py"), (converters, "converters.py")):
        expected_path = Path(request.output) / package / filename
        if Path(module.__file__ or "").resolve() != expected_path.resolve():
            raise ValueError(f"{module.__name__} was not loaded from {expected_path}.")
        for name, expected in metadata.items():
            actual: object = getattr(module, name, None)
            if not _same_value(actual, expected):
                raise ValueError(
                    f"{module.__name__}.{name} does not match the release."
                )
    return converters


def _converter(
    module: ModuleType, dataset: str, format_name: ModelFormat
) -> tuple[Converter, type[object], object]:
    """Resolve a generated converter and validate its declared representation."""
    candidate: object = getattr(module, dataset, None)
    if not callable(candidate):
        raise TypeError(f"Missing generated converter for {dataset!r}.")
    root: object = get_type_hints(candidate).get("return")
    if not isinstance(root, type):
        raise TypeError(f"Converter {dataset!r} has no model return annotation.")
    if format_name == "typeddict":
        valid = is_typeddict(root)
    elif format_name == "dataclass":
        valid = is_dataclass(root)
    else:
        valid = issubclass(root, msgspec.Struct)
    if not valid:
        raise ValueError(f"Converter {dataset!r} has the wrong model representation.")
    missing: object = (
        module.models.MISSING if format_name == "dataclass" else msgspec.UNSET
    )
    return cast(Converter, candidate), root, missing


def _summaries(
    request: ExerciseRequest, trials: list[ModelExerciseTrial]
) -> tuple[ModelExerciseSummary, ...]:
    """Aggregate only complete successful trials for the entire selection."""
    summaries: list[ModelExerciseSummary] = []
    for format_name in request.formats:
        raw_totals: list[float] = []
        converted_totals: list[float] = []
        for trial in range(1, request.options.repeats + 1):
            selected = [
                row
                for row in trials
                if row.format == format_name and row.trial == trial
            ]
            if len(selected) != len(request.datasets) or any(
                row.status != "passed" for row in selected
            ):
                continue
            raw_total = converted_total = 0.0
            for row in selected:
                assert row.raw_seconds is not None and row.converted_seconds is not None
                raw_total += row.raw_seconds
                converted_total += row.converted_seconds
            raw_totals.append(raw_total)
            converted_totals.append(converted_total)
        summaries.append(
            ModelExerciseSummary(
                format=format_name,
                complete_trials=len(raw_totals),
                raw_median_seconds=median(raw_totals) if raw_totals else None,
                converted_median_seconds=median(converted_totals)
                if converted_totals
                else None,
            )
        )
    return tuple(summaries)


def _exercise_database_dataset(
    database: SdeDatabase,
    request: ExerciseRequest,
    dataset: ExerciseDataset,
    modules: dict[ModelFormat, ModuleType],
    trials: list[ModelExerciseTrial],
    failures: list[ModelExerciseFailure],
) -> None:
    """Collect failures for a dataset while attempting the remaining formats."""
    if dataset.record_count is None:
        raise ValueError("Database exercise metadata is missing its record count.")
    for trial in range(1, request.options.repeats + 1):
        raw: list[tuple[int | str, dict[str, object]]] = []
        try:
            gc.collect()
            start = perf_counter()
            raw = database.get_records(
                dataset.name, release=request.release_id, localized=request.localized
            )
            raw_seconds = perf_counter() - start
            if len(raw) != dataset.record_count:
                raise ValueError(
                    f"Expected {dataset.record_count} indexed records, got {len(raw)}."
                )
        except _SOURCE_ERRORS as error:
            failures.append(
                ModelExerciseFailure(
                    dataset.name,
                    None,
                    trial,
                    "baseline",
                    f"{type(error).__name__}: {error}",
                )
            )
            trials.extend(
                ModelExerciseTrial(dataset.name, name, trial, "blocked")
                for name in request.formats
            )
            del raw
            continue
        for format_name in request.formats:
            if format_name not in modules:
                trials.append(
                    ModelExerciseTrial(dataset.name, format_name, trial, "blocked")
                )
                continue
            failure: ModelExerciseFailure | None = None
            converted: list[tuple[int | str, object]] | None = None
            converted_seconds: float | None = None
            try:
                converter, root, missing = _converter(
                    modules[format_name], dataset.name, format_name
                )
                gc.collect()
                start = perf_counter()
                converted = database.get_records(
                    dataset.name,
                    release=request.release_id,
                    localized=request.localized,
                    converter=converter,
                )
                converted_seconds = perf_counter() - start
            except (SdeError, OSError, ValueError, TypeError) as error:
                failure = ModelExerciseFailure(
                    dataset.name,
                    format_name,
                    trial,
                    "conversion",
                    f"{type(error).__name__}: {error}",
                )
            else:
                try:
                    _verify_records(
                        raw,
                        converted,
                        root=root,
                        format_name=format_name,
                        missing=missing,
                    )
                except _VerificationError as error:
                    failure = ModelExerciseFailure(
                        dataset.name,
                        format_name,
                        trial,
                        "verification",
                        str(error),
                        key=error.key,
                    )
            if failure is not None:
                failures.append(failure)
                trials.append(
                    ModelExerciseTrial(
                        dataset.name,
                        format_name,
                        trial,
                        "failed",
                        raw_seconds=raw_seconds,
                    )
                )
            else:
                assert converted is not None and converted_seconds is not None
                trials.append(
                    ModelExerciseTrial(
                        dataset.name,
                        format_name,
                        trial,
                        "passed",
                        record_count=len(converted),
                        raw_seconds=raw_seconds,
                        converted_seconds=converted_seconds,
                    )
                )
            del converted
        del raw


def _verify_file_store_record(
    original: dict[str, object],
    record: object,
    *,
    dataset: ExerciseDataset,
    root: type[object],
    format_name: ModelFormat,
    missing: object,
) -> None:
    """Compare one streamed converted object with its JSON source record."""
    key_value = original.get(dataset.key_field)
    if type(key_value) is str:
        key: int | str | None = key_value
    elif type(key_value) is int:
        key = key_value
    else:
        key = None
    expected = dict if format_name == "typeddict" else root
    if type(record) is not expected:
        raise _VerificationError("Converted root has the wrong model type.", key=key)
    if not _same_value(original, _normalize(record, missing=missing)):
        raise _VerificationError("Converted record changed values or types.", key=key)


def _exercise_file_store_dataset(
    store: SdeFileStore,
    request: ExerciseRequest,
    dataset: ExerciseDataset,
    modules: dict[ModelFormat, ModuleType],
    trials: list[ModelExerciseTrial],
    failures: list[ModelExerciseFailure],
) -> None:
    """Exercise one file-store dataset in bounded-memory sequential passes."""
    for trial in range(1, request.options.repeats + 1):
        try:
            gc.collect()
            start = perf_counter()
            record_count = sum(
                1
                for _ in store.iter_records(
                    dataset.name,
                    release=request.release_id,
                    localized=request.localized,
                )
            )
            raw_seconds = perf_counter() - start
        except _SOURCE_ERRORS as error:
            failures.append(
                ModelExerciseFailure(
                    dataset.name,
                    None,
                    trial,
                    "baseline",
                    f"{type(error).__name__}: {error}",
                )
            )
            trials.extend(
                ModelExerciseTrial(dataset.name, name, trial, "blocked")
                for name in request.formats
            )
            continue

        for format_name in request.formats:
            if format_name not in modules:
                trials.append(
                    ModelExerciseTrial(dataset.name, format_name, trial, "blocked")
                )
                continue
            try:
                converter, root, missing = _converter(
                    modules[format_name], dataset.name, format_name
                )
            except (ImportError, ValueError, TypeError) as error:
                failure = ModelExerciseFailure(
                    dataset.name,
                    format_name,
                    trial,
                    "conversion",
                    f"{type(error).__name__}: {error}",
                )
                failures.append(failure)
                trials.append(
                    ModelExerciseTrial(
                        dataset.name,
                        format_name,
                        trial,
                        "failed",
                        raw_seconds=raw_seconds,
                    )
                )
                continue

            failure: ModelExerciseFailure | None = None
            converted_count = 0
            gc.collect()
            start = perf_counter()
            try:
                for original in store.iter_records(
                    dataset.name,
                    release=request.release_id,
                    localized=request.localized,
                ):
                    converter(original)
                    converted_count += 1
            except (SdeError, OSError, ValueError, TypeError) as error:
                failure = ModelExerciseFailure(
                    dataset.name,
                    format_name,
                    trial,
                    "conversion",
                    f"{type(error).__name__}: {error}",
                )
            converted_seconds = perf_counter() - start
            if failure is None and converted_count != record_count:
                failure = ModelExerciseFailure(
                    dataset.name,
                    format_name,
                    trial,
                    "verification",
                    f"Expected {record_count} records, got {converted_count}.",
                )
            if failure is None:
                verified_count = 0
                try:
                    for original in store.iter_records(
                        dataset.name,
                        release=request.release_id,
                        localized=request.localized,
                    ):
                        try:
                            converted = converter(original)
                        except (ValueError, TypeError) as error:
                            failure = ModelExerciseFailure(
                                dataset.name,
                                format_name,
                                trial,
                                "conversion",
                                f"{type(error).__name__}: {error}",
                            )
                            break
                        _verify_file_store_record(
                            original,
                            converted,
                            dataset=dataset,
                            root=root,
                            format_name=format_name,
                            missing=missing,
                        )
                        verified_count += 1
                except _VerificationError as error:
                    failure = ModelExerciseFailure(
                        dataset.name,
                        format_name,
                        trial,
                        "verification",
                        str(error),
                        key=error.key,
                    )
                except _SOURCE_ERRORS as error:
                    failure = ModelExerciseFailure(
                        dataset.name,
                        format_name,
                        trial,
                        "verification",
                        f"{type(error).__name__}: {error}",
                    )
                if failure is None and verified_count != record_count:
                    failure = ModelExerciseFailure(
                        dataset.name,
                        format_name,
                        trial,
                        "verification",
                        f"Expected {record_count} records, got {verified_count}.",
                    )
            if failure is not None:
                failures.append(failure)
                trials.append(
                    ModelExerciseTrial(
                        dataset.name,
                        format_name,
                        trial,
                        "failed",
                        raw_seconds=raw_seconds,
                    )
                )
            else:
                trials.append(
                    ModelExerciseTrial(
                        dataset.name,
                        format_name,
                        trial,
                        "passed",
                        record_count=converted_count,
                        raw_seconds=raw_seconds,
                        converted_seconds=converted_seconds,
                    )
                )


def _exercise_dataset(
    source: SdeDatabase | SdeFileStore,
    request: ExerciseRequest,
    dataset: ExerciseDataset,
    modules: dict[ModelFormat, ModuleType],
    trials: list[ModelExerciseTrial],
    failures: list[ModelExerciseFailure],
) -> None:
    """Dispatch one dataset exercise to its storage-specific read strategy."""
    if isinstance(source, SdeFileStore):
        _exercise_file_store_dataset(
            source, request, dataset, modules, trials, failures
        )
    else:
        _exercise_database_dataset(source, request, dataset, modules, trials, failures)


def run_exercise(request: ExerciseRequest) -> ModelExerciseReport:
    """Run in the isolated worker, retaining explicit source and format failures."""
    sys.path.insert(0, request.output)
    failures: list[ModelExerciseFailure] = []
    trials: list[ModelExerciseTrial] = []
    modules: dict[ModelFormat, ModuleType] = {}
    for format_name in request.formats:
        try:
            modules[format_name] = _load_format(request, format_name)
        except (ImportError, OSError, SyntaxError, ValueError, TypeError) as error:
            failures.append(
                ModelExerciseFailure(
                    None,
                    format_name,
                    None,
                    "import",
                    f"{type(error).__name__}: {error}",
                )
            )
    source: SdeDatabase | SdeFileStore | None = None
    try:
        if request.source_kind == "sqlite":
            source = SdeDatabase.open(Path(request.source_path), tenant=request.tenant)
            source.connection.execute("PRAGMA query_only = ON")
        else:
            source = SdeFileStore.open(Path(request.source_path), tenant=request.tenant)
        manifest = source.get_release(request.release_id)
        if (
            manifest.build_number != request.build_number
            or manifest.release_date.isoformat().replace("+00:00", "Z")
            != request.release_date
        ):
            raise ValueError("Source release metadata changed after generation.")
        available = {
            item.name: item for item in source.list_datasets(request.release_id)
        }
    except _SOURCE_ERRORS as error:
        failures.append(
            ModelExerciseFailure(
                None, None, None, "source", f"{type(error).__name__}: {error}"
            )
        )
        trials.extend(
            ModelExerciseTrial(dataset.name, name, trial, "blocked")
            for dataset in request.datasets
            for trial in range(1, request.options.repeats + 1)
            for name in request.formats
        )
    else:
        for dataset in request.datasets:
            try:
                item = available.get(dataset.name)
                if (
                    item is None
                    or item.schema_hash != dataset.schema_hash
                    or item.key_field != dataset.key_field
                    or item.key_type != dataset.key_type
                    or (
                        dataset.record_count is not None
                        and (
                            not isinstance(item, DatasetSummary)
                            or item.record_count != dataset.record_count
                        )
                    )
                ):
                    raise ValueError("Dataset metadata changed after generation.")
                source.get_schema(dataset.name, release=request.release_id)
            except _SOURCE_ERRORS as error:
                failures.append(
                    ModelExerciseFailure(
                        dataset.name,
                        None,
                        None,
                        "source",
                        f"{type(error).__name__}: {error}",
                    )
                )
                trials.extend(
                    ModelExerciseTrial(dataset.name, name, trial, "blocked")
                    for trial in range(1, request.options.repeats + 1)
                    for name in request.formats
                )
                continue
            _exercise_dataset(source, request, dataset, modules, trials, failures)
    finally:
        if isinstance(source, SdeDatabase):
            source.close()
    if request.source_kind == "sqlite":
        report_source = SQLiteExerciseSource(
            path=request.source_path,
            format_version=request.source_format_version,
            sqlite_version=sqlite3.sqlite_version,
        )
    else:
        report_source = FileStoreExerciseSource(
            path=request.source_path,
            format_version=request.source_format_version,
            asset_hashes=request.source_asset_hashes,
        )
    method = _SQLITE_METHOD if request.source_kind == "sqlite" else _FILE_STORE_METHOD
    if request.localized is not None:
        method = f"{method} {_LOCALIZED_METHOD}"
    return ModelExerciseReport(
        schema_version=3,
        source=report_source,
        tenant=request.tenant,
        release_id=request.release_id,
        build_number=request.build_number,
        release_date=request.release_date,
        datasets=tuple(item.name for item in request.datasets),
        schema_hashes={item.name: item.schema_hash for item in request.datasets},
        formats=request.formats,
        repeats=request.options.repeats,
        generation_seconds=request.generation_seconds,
        python=sys.version,
        platform=platform.platform(),
        msgspec_version=msgspec.__version__,
        method=method,
        success=not failures,
        trials=tuple(trials),
        failures=tuple(failures),
        summaries=_summaries(request, trials),
        localized=request.localized,
    )
