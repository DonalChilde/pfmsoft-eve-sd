"""Generate format-specific model packages from stored release schemas."""

from __future__ import annotations

import builtins
import subprocess
import sys
from pathlib import Path
from typing import TYPE_CHECKING

from pfmsoft.eve_sd.model_render import render_converters, render_models
from pfmsoft.eve_sd.model_schema import SchemaParser
from pfmsoft.eve_sd.models import ModelFormat, ModelGenerationResult

if TYPE_CHECKING:
    from pfmsoft.eve_sd.database import SdeDatabase

_FORMATS = frozenset({"typeddict", "dataclass", "msgspec"})
_CONVERTER_RESERVED = set(dir(builtins)) | {
    "models",
    "msgspec",
    "json",
    "cast",
    "_SPECS",
    "_build",
    "_convert",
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
    database: SdeDatabase,
    *,
    output: Path,
    formats: tuple[ModelFormat, ...],
    datasets: tuple[str, ...] | None,
    release: str | None,
    overwrite: bool,
) -> ModelGenerationResult:
    """Render and write self-contained packages for a retained release."""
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
    available = {item.name: item for item in database.list_datasets(release_id)}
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
    parsed = SchemaParser(schemas).parse()
    files: dict[Path, str] = {}
    for format_name in selected_formats:
        package = output / f"eve_sde_{format_name}"
        files[package / "__init__.py"] = '"""Generated SDE model package."""\n'
        files[package / "models.py"] = _format_source(
            render_models(
                parsed,
                format_name,
                release_id=release_id,
                build_number=manifest.build_number,
            ),
            filename="models.py",
        )
        files[package / "converters.py"] = _format_source(
            render_converters(
                parsed,
                format_name,
                release_id=release_id,
                build_number=manifest.build_number,
            ),
            filename="converters.py",
        )

    if not overwrite:
        for path in files:
            if path.exists() or path.is_symlink():
                raise FileExistsError(f"Generated output already exists: {path}")
    changed: list[Path] = []
    for path, content in files.items():
        try:
            path.parent.mkdir(parents=True, exist_ok=True)
            with path.open(
                "w" if overwrite else "x", encoding="utf-8", newline="\n"
            ) as file:
                file.write(content)
        except OSError as error:
            raise OSError(
                f"Could not write {path}; already changed: {changed}; "
                "the failing path may be incomplete."
            ) from error
        changed.append(path)
    return ModelGenerationResult(
        release_id=release_id,
        output=output,
        formats=selected_formats,
        files=tuple(files),
    )
