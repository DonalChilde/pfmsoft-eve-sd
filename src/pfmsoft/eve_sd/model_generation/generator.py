"""Generate format-specific model packages from stored release schemas."""

import builtins
import shutil
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter
from typing import TYPE_CHECKING

from pfmsoft.eve_sd.model_generation.models import (
    ModelExerciseOptions,
    ModelFormat,
    ModelGenerationResult,
    exercise_report_name,
    model_package_name,
)
from pfmsoft.eve_sd.model_generation.render import render_converters, render_models
from pfmsoft.eve_sd.model_generation.schema import SchemaParser
from pfmsoft.eve_sd.model_generation.source import ModelSource
from pfmsoft.eve_sd.models import DatasetSummary

if TYPE_CHECKING:
    from pfmsoft.eve_sd.file_store.store import FileDatasetSummary


_FORMATS = frozenset({"typeddict", "dataclass", "msgspec"})
_CONVERTER_RESERVED = set(dir(builtins)) | {
    "models",
    "msgspec",
    "json",
    "cast",
    "_SPECS",
    "_build",
    "_convert",
    "RELEASE_ID",
    "BUILD_NUMBER",
    "RELEASE_DATE",
}


def _format_source(content: str, *, filename: str) -> str:
    """Apply the generator's fixed Ruff formatting configuration."""
    result = subprocess.run(
        [
            sys.executable,
            "-m",
            "ruff",
            "format",
            "--isolated",
            "--line-length",
            "88",
            "--stdin-filename",
            filename,
            "-",
        ],
        input=content,
        text=True,
        capture_output=True,
        check=False,
    )
    if result.returncode:
        raise ValueError(
            f"Could not format generated {filename}: {result.stderr.strip()}"
        )
    return result.stdout


def generate_models(
    database: ModelSource,
    *,
    output: Path,
    formats: tuple[ModelFormat, ...],
    datasets: tuple[str, ...] | None,
    release: str | None,
    overwrite: bool,
    exercise: ModelExerciseOptions | None = None,
    localized: bool = False,
) -> ModelGenerationResult:
    """Render and write self-contained packages for a retained release."""
    start = perf_counter()
    if not isinstance(localized, bool):
        raise TypeError("localized must be True or False.")
    if exercise is not None:
        report_path = output / exercise_report_name(localized=localized)
        if report_path.resolve().is_relative_to(database.path.resolve()):
            raise ValueError(
                "The exercise report must not be written inside the source "
                "database or store."
            )
        if not overwrite and (report_path.exists() or report_path.is_symlink()):
            raise FileExistsError(f"Exercise report already exists: {report_path}")
        if report_path.is_dir():
            raise IsADirectoryError(f"Exercise report is a directory: {report_path}")
    if (
        isinstance(formats, str)
        or not formats
        or any(value not in _FORMATS for value in formats)
    ):
        raise ValueError("Select one or more supported model formats.")
    if datasets is not None and (isinstance(datasets, str) or not datasets):
        raise ValueError("Dataset selection must contain at least one dataset.")
    selected_formats = tuple(sorted(set(formats)))
    manifest = database.get_release(release)
    release_id = manifest.release_id
    release_date = manifest.release_date.isoformat().replace("+00:00", "Z")
    available: dict[str, DatasetSummary | FileDatasetSummary] = {
        item.name: item for item in database.list_datasets(release_id)
    }
    selected = sorted(available if datasets is None else set(datasets))
    for dataset in selected:
        if dataset not in available:
            raise ValueError(
                f"Dataset {dataset!r} is missing from release {release_id!r}."
            )
        if dataset in _CONVERTER_RESERVED:
            raise ValueError(f"Dataset {dataset!r} collides with a converter helper.")

    schemas = {
        dataset: database.get_schema(dataset, release=release_id)
        for dataset in selected
    }
    parsed = SchemaParser(schemas, localized=localized).parse()
    files: dict[Path, str] = {}
    for format_name in selected_formats:
        package = output / model_package_name(format_name, localized=localized)
        files[package / "__init__.py"] = '"""Generated SDE model package."""\n'
        files[package / "models.py"] = _format_source(
            render_models(
                parsed,
                format_name,
                release_id=release_id,
                build_number=manifest.build_number,
                release_date=release_date,
            ),
            filename="models.py",
        )
        files[package / "converters.py"] = _format_source(
            render_converters(
                parsed,
                format_name,
                release_id=release_id,
                build_number=manifest.build_number,
                release_date=release_date,
            ),
            filename="converters.py",
        )

    for path in files:
        if path.parent.is_symlink():
            raise FileExistsError(
                f"Generated package directory is a symbolic link: {path.parent}"
            )
        if not overwrite and (path.exists() or path.is_symlink()):
            raise FileExistsError(f"Generated output already exists: {path}")
    changed: list[Path] = []
    for path, content in files.items():
        try:
            path.parent.mkdir(parents=True, exist_ok=True)
            if overwrite:
                with TemporaryDirectory(
                    prefix=".eve-sd-model-", dir=path.parent
                ) as tmp:
                    staged = Path(tmp) / path.name
                    with staged.open("x", encoding="utf-8", newline="\n") as file:
                        file.write(content)
                    if not path.is_symlink() and path.is_file():
                        shutil.copymode(path, staged)
                    staged.replace(path)
            else:
                with path.open("x", encoding="utf-8", newline="\n") as file:
                    file.write(content)
        except OSError as error:
            raise OSError(
                f"Could not write {path}; already changed: {changed}; "
                "the failing path may be incomplete."
            ) from error
        changed.append(path)
    result = ModelGenerationResult(
        release_id=release_id,
        output=output,
        formats=selected_formats,
        files=tuple(files),
    )
    if exercise is not None:
        from pfmsoft.eve_sd.model_generation.exercise import exercise_models

        return exercise_models(
            database,
            result=result,
            manifest=manifest,
            datasets=tuple(available[name] for name in selected),
            options=exercise,
            generation_seconds=perf_counter() - start,
            overwrite=overwrite,
            localized=localized,
        )
    return result
