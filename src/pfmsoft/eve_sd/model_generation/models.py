"""Public options and results for model generation and database exercising."""

from dataclasses import dataclass
from pathlib import Path
from typing import Literal

ModelFormat = Literal["typeddict", "dataclass", "msgspec"]
"""Supported generated model package formats."""


@dataclass(frozen=True, slots=True)
class ModelExerciseOptions:
    """Opt into complete dataset retrieval and verification after generation."""

    repeats: int = 1

    def __post_init__(self) -> None:
        """Reject repeat counts that cannot describe complete trials."""
        if type(self.repeats) is not int or self.repeats < 1:
            raise ValueError("Exercise repeats must be a positive integer.")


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
    """Versioned results for a pinned database release and schema selection."""

    schema_version: int
    database: str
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
    sqlite: str
    msgspec_version: str
    method: str
    success: bool
    trials: tuple[ModelExerciseTrial, ...]
    failures: tuple[ModelExerciseFailure, ...]
    summaries: tuple[ModelExerciseSummary, ...]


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
