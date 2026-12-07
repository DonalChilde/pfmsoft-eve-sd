"""Generate and optionally exercise schema-derived SDE model packages."""

from pfmsoft.eve_sd.model_generation.generator import generate_models
from pfmsoft.eve_sd.model_generation.models import (
    FileStoreExerciseSource,
    ModelExerciseFailure,
    ModelExerciseOptions,
    ModelExerciseReport,
    ModelExerciseSource,
    ModelExerciseSummary,
    ModelExerciseTrial,
    ModelFormat,
    ModelGenerationResult,
    SQLiteExerciseSource,
)

__all__ = [
    "FileStoreExerciseSource",
    "ModelExerciseFailure",
    "ModelExerciseOptions",
    "ModelExerciseReport",
    "ModelExerciseSource",
    "ModelExerciseSummary",
    "ModelExerciseTrial",
    "ModelFormat",
    "ModelGenerationResult",
    "SQLiteExerciseSource",
    "generate_models",
]
