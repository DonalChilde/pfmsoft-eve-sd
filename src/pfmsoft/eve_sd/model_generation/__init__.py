"""Generate and optionally exercise schema-derived SDE model packages."""

from pfmsoft.eve_sd.model_generation.generator import generate_models
from pfmsoft.eve_sd.model_generation.models import (
    ModelExerciseFailure,
    ModelExerciseOptions,
    ModelExerciseReport,
    ModelExerciseSummary,
    ModelExerciseTrial,
    ModelFormat,
    ModelGenerationResult,
)

__all__ = [
    "ModelExerciseFailure",
    "ModelExerciseOptions",
    "ModelExerciseReport",
    "ModelExerciseSummary",
    "ModelExerciseTrial",
    "ModelFormat",
    "ModelGenerationResult",
    "generate_models",
]
