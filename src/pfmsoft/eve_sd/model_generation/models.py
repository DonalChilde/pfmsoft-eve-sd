"""Public options and results for model generation and database exercising."""

from dataclasses import dataclass
from pathlib import Path
from typing import Literal

import msgspec

from pfmsoft.eve_sd.localization import (
    LocalizedLanguage,
    normalize_localized_language,
)

ModelFormat = Literal["typeddict", "dataclass", "msgspec"]
"""Supported generated model package formats."""


def exercise_report_name(*, localized: bool) -> str:
    """Return the report filename for raw or localized model exercising."""
    return f"model-exercise{'-localized' if localized else ''}.json"


def model_package_name(format_name: ModelFormat, *, localized: bool) -> str:
    """Return the generated package name for a format."""
    return f"eve_sde_{format_name}{'_localized' if localized else ''}"


class SQLiteExerciseSource(msgspec.Struct, tag="sqlite", tag_field="kind"):
    """Source metadata for a SQLite-backed exercise report."""

    path: str
    format_version: int
    sqlite_version: str


class FileStoreExerciseSource(msgspec.Struct, tag="file_store", tag_field="kind"):
    """Source metadata for a file-store exercise report."""

    path: str
    format_version: int
    asset_hashes: dict[str, str]


type ModelExerciseSource = SQLiteExerciseSource | FileStoreExerciseSource
"""Tagged source metadata variants used by exercise reports."""


@dataclass(frozen=True, slots=True)
class ModelExerciseOptions:
    """Opt into complete dataset retrieval and verification after generation.

    Attributes:
        repeats: Number of complete trials per dataset.
        language: Language used when exercising localized models. Ignored for
            default models.
    """

    repeats: int = 1
    language: LocalizedLanguage = LocalizedLanguage.EN

    def __post_init__(self) -> None:
        """Reject invalid repeat counts and normalize the language.

        Raises:
            TypeError: If ``language`` is not a string.
            ValueError: If ``repeats`` or ``language`` is unsupported.
        """
        if type(self.repeats) is not int or self.repeats < 1:
            raise ValueError("Exercise repeats must be a positive integer.")
        object.__setattr__(
            self, "language", normalize_localized_language(self.language)
        )


@dataclass(frozen=True, slots=True)
class ModelExerciseFailure:
    """One failed stage; absent selectors indicate a source-wide failure."""

    dataset: str | None
    format: ModelFormat | None
    trial: int | None
    stage: str
    message: str
    key: int | str | None = None


@dataclass(frozen=True, slots=True)
class ModelExerciseTrial:
    """A comparison whose timings/count describe only successful full reads."""

    dataset: str
    format: ModelFormat
    trial: int
    status: Literal["passed", "failed", "blocked"]
    record_count: int | None = None
    raw_seconds: float | None = None
    converted_seconds: float | None = None


@dataclass(frozen=True, slots=True)
class ModelExerciseSummary:
    """Median full-selection totals, excluding incomplete or failed trials."""

    format: ModelFormat
    complete_trials: int
    raw_median_seconds: float | None
    converted_median_seconds: float | None


@dataclass(frozen=True, slots=True)
class ModelExerciseReport:
    """Versioned results for one pinned storage source and release."""

    schema_version: int
    source: ModelExerciseSource
    tenant: str
    release_id: str
    build_number: int
    release_date: str
    datasets: tuple[str, ...]
    schema_hashes: dict[str, str]
    formats: tuple[ModelFormat, ...]
    repeats: int
    generation_seconds: float
    python: str
    platform: str
    msgspec_version: str
    method: str
    success: bool
    trials: tuple[ModelExerciseTrial, ...]
    failures: tuple[ModelExerciseFailure, ...]
    summaries: tuple[ModelExerciseSummary, ...]
    localized: LocalizedLanguage | None = None
    """Language exercised, or ``None`` for default models."""


@dataclass(frozen=True, slots=True)
class ModelGenerationResult:
    """Files generated from one retained release."""

    release_id: str
    output: Path
    formats: tuple[ModelFormat, ...]
    files: tuple[Path, ...]
    warnings: tuple[str, ...] = ()
    exercise_report: ModelExerciseReport | None = None
    exercise_report_path: Path | None = None
