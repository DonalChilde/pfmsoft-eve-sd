"""Shared CLI adapter for generating and exercising model packages."""

from pathlib import Path

import typer

from pfmsoft.eve_sd.cli.output import write_json
from pfmsoft.eve_sd.database import SdeDatabase
from pfmsoft.eve_sd.file_store import SdeFileStore
from pfmsoft.eve_sd.localization import normalize_localized_language
from pfmsoft.eve_sd.model_generation import ModelExerciseOptions, ModelFormat

FORMAT_HELP = (
    "Model format: typeddict, dataclass, or msgspec; repeat for multiple formats."
)
LOCALIZED_HELP = (
    "Write *_localized packages that match records read with a selected language."
)
EXERCISE_LANGUAGE_HELP = (
    "Language to exercise (default: en); requires --exercise and --localized."
)


def generate_models(
    source: SdeDatabase | SdeFileStore,
    *,
    output: Path,
    formats: list[str],
    datasets: list[str] | None,
    release: str | None,
    overwrite: bool,
    exercise: bool,
    exercise_repeat: int | None,
    localized: bool,
    exercise_language: str | None,
    indent: int,
) -> None:
    """Generate models and write the same JSON result for either backend."""
    if exercise_repeat is not None and not exercise:
        raise ValueError("--exercise-repeat requires --exercise.")
    if exercise_language is not None and not (exercise and localized):
        raise ValueError("--exercise-language requires --exercise and --localized.")
    options = (
        ModelExerciseOptions(
            repeats=exercise_repeat if exercise_repeat is not None else 1,
            language=normalize_localized_language(exercise_language or "en"),
        )
        if exercise
        else None
    )
    selected: list[ModelFormat] = []
    for value in formats:
        match value:
            case "typeddict" | "dataclass" | "msgspec":
                selected.append(value)
            case _:
                raise ValueError(f"Unsupported model format {value!r}.")
    if exercise:
        typer.echo("Exercising generated models after generation...", err=True)
    result = source.generate_models(
        output=output,
        formats=tuple(selected),
        datasets=tuple(datasets) if datasets is not None else None,
        release=release,
        overwrite=overwrite,
        exercise=options,
        localized=localized,
    )
    payload: dict[str, object] = {
        "release_id": result.release_id,
        "output": str(result.output),
        "formats": result.formats,
        "files": [str(path) for path in result.files],
        "warnings": result.warnings,
    }
    if result.exercise_report is not None:
        payload["exercise_report"] = result.exercise_report
        payload["exercise_report_path"] = str(result.exercise_report_path)
    write_json(payload, indent=indent)
