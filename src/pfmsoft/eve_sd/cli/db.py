"""Typer adapters for local SDE database operations.

``db init`` is the only command that creates a database file; it creates
missing parent directories and refuses to replace an existing path. All other
commands open an existing database. Results are JSON on stdout and expected
operation errors are diagnostics on stderr. Query release selectors default
to the current snapshot; ``--release`` selects a retained historical snapshot.
"""

from pathlib import Path
from typing import Annotated

import typer

from pfmsoft.eve_sd import SdeClient, SdeDatabase
from pfmsoft.eve_sd.cli.output import (
    DEFAULT_INDENT,
    IndentOption,
    report_errors,
    write_json,
)
from pfmsoft.eve_sd.errors import InvalidRecordKeyError
from pfmsoft.eve_sd.model_generation import ModelExerciseOptions, ModelFormat
from pfmsoft.eve_sd.settings import DEFAULT_TENANT

app = typer.Typer(no_args_is_help=True, help="Manage a local SDE database.")

DatabaseOption = Annotated[
    Path, typer.Option("--db", help="Path to the SDE database.", dir_okay=False)
]
ReleaseOption = Annotated[
    str | None,
    typer.Option("--release", help="Retained release ID; defaults to current."),
]
DatasetOption = Annotated[str, typer.Option("--dataset", help="Dataset name.")]


@app.command()
def init(
    db: DatabaseOption,
    tenant: Annotated[
        str, typer.Option("--tenant", help="Tenant the database will contain.")
    ] = DEFAULT_TENANT,
    indent: IndentOption = DEFAULT_INDENT,
) -> None:
    """Create an empty tenant database and refuse to replace an existing file.

    The database API creates missing parent directories. The JSON result
    reports the resolved tenant and destination path.
    """
    with report_errors(), SdeDatabase.create(db, tenant=tenant) as database:
        write_json(
            {"database": str(database.path), "tenant": database.tenant}, indent=indent
        )


@app.command(name="import")
def import_release(
    db: DatabaseOption,
    source: Annotated[
        Path,
        typer.Option(
            "--from",
            help="Directory containing a complete downloaded release.",
            file_okay=False,
        ),
    ],
    indent: IndentOption = DEFAULT_INDENT,
) -> None:
    """Import a complete release from local files without contacting the service.

    The database must already exist, and ``--from`` must point to a complete
    release download. Validation and publication are atomic; stdout contains
    the dataset change summary. The download's tenant cannot be verified;
    a warning is emitted on stderr before importing.
    """
    with report_errors(), SdeDatabase.open(db) as database:
        typer.echo(
            "Warning: The download's tenant cannot be verified. "
            f"Ensure it matches the database tenant {database.tenant!r}.",
            err=True,
        )
        write_json(database.import_release(source), indent=indent)


@app.command()
def sync(
    db: DatabaseOption,
    indent: IndentOption = DEFAULT_INDENT,
) -> None:
    """Synchronize the latest release and emit only its JSON change report."""
    with (
        report_errors(),
        SdeDatabase.open(db) as database,
        SdeClient(tenant=database.tenant) as client,
    ):
        write_json(database.sync(client), indent=indent)


@app.command()
def freshness(db: DatabaseOption, indent: IndentOption = DEFAULT_INDENT) -> None:
    """Compare local current data versions with remote latest without syncing.

    The result reports dataset membership and version changes. It does not
    compare remote schemas or modify the database.
    """
    with (
        report_errors(),
        SdeDatabase.open(db) as database,
        SdeClient(tenant=database.tenant) as client,
    ):
        write_json(database.freshness(client), indent=indent)


@app.command()
def releases(db: DatabaseOption, indent: IndentOption = DEFAULT_INDENT) -> None:
    """List retained local releases, newest first."""
    with report_errors(), SdeDatabase.open(db) as database:
        write_json(database.list_releases(), indent=indent)


@app.command()
def release(
    db: DatabaseOption,
    release: ReleaseOption = None,
    indent: IndentOption = DEFAULT_INDENT,
) -> None:
    """Show the complete stored manifest for current or selected release.

    With no ``--release``, the current snapshot is selected. The raw manifest
    is emitted so fields unknown to this eve-sd version are preserved.
    """
    with report_errors(), SdeDatabase.open(db) as database:
        write_json(database.get_release(release).raw, indent=indent)


@app.command()
def datasets(
    db: DatabaseOption,
    release: ReleaseOption = None,
    indent: IndentOption = DEFAULT_INDENT,
) -> None:
    """List datasets and local index metadata for a release snapshot.

    The optional release selector defaults to current; record bodies are not
    included in this listing.
    """
    with report_errors(), SdeDatabase.open(db) as database:
        write_json(database.list_datasets(release), indent=indent)


@app.command()
def schema(
    db: DatabaseOption,
    dataset: DatasetOption,
    release: ReleaseOption = None,
    indent: IndentOption = DEFAULT_INDENT,
) -> None:
    """Show the complete stored upstream JSON schema for one dataset."""
    with report_errors(), SdeDatabase.open(db) as database:
        write_json(database.get_schema(dataset, release=release), indent=indent)


@app.command()
def models(
    db: DatabaseOption,
    output: Annotated[
        Path,
        typer.Option("--to", help="Directory for generated packages.", file_okay=False),
    ],
    formats: Annotated[
        list[str],
        typer.Option("--format", help="Model format; repeat for multiple formats."),
    ],
    datasets: Annotated[
        list[str] | None,
        typer.Option(
            "--dataset", help="Dataset to generate; repeat to select multiple."
        ),
    ] = None,
    release: ReleaseOption = None,
    overwrite: Annotated[
        bool, typer.Option("--overwrite", help="Replace existing generated files.")
    ] = False,
    exercise: Annotated[
        bool,
        typer.Option(
            "--exercise", help="Time full dataset reads and verify generated models."
        ),
    ] = False,
    exercise_repeat: Annotated[
        int | None,
        typer.Option(
            "--exercise-repeat", min=1, help="Trials per dataset; requires --exercise."
        ),
    ] = None,
    indent: IndentOption = DEFAULT_INDENT,
) -> None:
    """Generate self-contained model packages for a retained release.

    With --exercise, an isolated worker reads every selected dataset once
    without conversion and once per selected format per trial. It verifies
    counts, keys, model types, and normalized record values outside the timed
    reads. TypedDict converters are identity casts, not validation.

    The command writes model-exercise.json alongside the generated packages.
    Failed checks produce a nonzero exit while preserving the report and models.
    Timings include SQLite retrieval, JSON decoding, and conversion, but not
    verification; they are exploratory rather than cold-cache benchmarks.
    """
    with report_errors(), SdeDatabase.open(db) as database:
        if exercise_repeat is not None and not exercise:
            raise ValueError("--exercise-repeat requires --exercise.")
        options = (
            ModelExerciseOptions(
                repeats=exercise_repeat if exercise_repeat is not None else 1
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
        result = database.generate_models(
            output=output,
            formats=tuple(selected),
            datasets=tuple(datasets) if datasets is not None else None,
            release=release,
            overwrite=overwrite,
            exercise=options,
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


@app.command()
def count(
    db: DatabaseOption,
    dataset: DatasetOption,
    release: ReleaseOption = None,
    indent: IndentOption = DEFAULT_INDENT,
) -> None:
    """Count indexed records in one dataset and selected release."""
    with report_errors(), SdeDatabase.open(db) as database:
        write_json(database.count(dataset, release=release), indent=indent)


@app.command()
def get(
    db: DatabaseOption,
    dataset: DatasetOption,
    key: Annotated[
        str,
        typer.Option("--key", help="Record key, parsed by the dataset key type."),
    ],
    release: ReleaseOption = None,
    indent: IndentOption = DEFAULT_INDENT,
) -> None:
    """Fetch one record using the dataset's declared integer or string key.

    The CLI parses the text key according to the selected dataset schema. A
    missing record is an error with a nonzero exit; only the record object is
    written to stdout on success.

    Raises:
        typer.Exit: If the record is missing.
    """
    with report_errors(), SdeDatabase.open(db) as database:
        typed_key = _parse_key(database, dataset=dataset, key=key, release=release)
        record = database.get_record(dataset, typed_key, release=release)
        if record is None:
            typer.echo(
                f"Error: Record {typed_key!r} is not present in dataset {dataset!r}.",
                err=True,
            )
            raise typer.Exit(code=1)
        write_json(record, indent=indent)


@app.command()
def records(
    db: DatabaseOption,
    dataset: DatasetOption,
    release: ReleaseOption = None,
    limit: Annotated[
        int, typer.Option("--limit", help="Maximum records to return.", min=1)
    ] = 100,
    offset: Annotated[
        int, typer.Option("--offset", help="Records to skip.", min=0)
    ] = 0,
    indent: IndentOption = DEFAULT_INDENT,
) -> None:
    """List a page of records as ordered ``[key, record]`` pairs.

    Keys are sorted by SQLite according to their declared integer or string
    type. ``limit`` must be positive and ``offset`` non-negative; both must
    fit in SQLite's signed 64-bit integer range.
    """
    with report_errors(), SdeDatabase.open(db) as database:
        write_json(
            database.get_paged_records(
                dataset, release=release, limit=limit, offset=offset
            ),
            indent=indent,
        )


@app.command()
def rollback(
    db: DatabaseOption,
    release: Annotated[
        str, typer.Option("--release", help="Earlier retained release to activate.")
    ],
    indent: IndentOption = DEFAULT_INDENT,
) -> None:
    """Activate an earlier retained release without deleting history.

    The API verifies the target before changing the current-release pointer.
    """
    with report_errors(), SdeDatabase.open(db) as database:
        write_json(database.rollback(release=release), indent=indent)


@app.command()
def retain(
    db: DatabaseOption,
    current: Annotated[str, typer.Option("--current", help="Release to make current.")],
    oldest: Annotated[
        str, typer.Option("--oldest", help="Oldest release to retain, inclusive.")
    ],
    apply: Annotated[
        bool,
        typer.Option(
            "--apply",
            help="Apply retention. Without this option, only preview the changes.",
        ),
    ] = False,
    indent: IndentOption = DEFAULT_INDENT,
) -> None:
    """Preview or apply retention for an inclusive release range.

    ``--current`` becomes active and ``--oldest`` through it are retained.
    Without ``--apply``, the command only reports releases and unreferenced
    data that would be removed. Do not run database queries during retention,
    including queries from other processes; this is not enforced by eve-sd.
    """
    with report_errors(), SdeDatabase.open(db) as database:
        result = database.retain_release_range(
            current=current,
            oldest=oldest,
            dry_run=not apply,
        )
        write_json(result, indent=indent)


def _parse_key(
    database: SdeDatabase, *, dataset: str, key: str, release: str | None
) -> int | str:
    """Convert a command-line key to the dataset's declared key type.

    Integer-key datasets require text accepted by ``int``; string keys are
    passed through unchanged. Unknown datasets return the text unchanged so
    the database query raises the canonical dataset-not-found error.

    Returns:
        The key converted to ``int`` for an integer-key dataset, or unchanged
        as ``str`` for a string-key or unknown dataset.

    Raises:
        InvalidRecordKeyError: If an integer-key dataset receives non-integer
            text.
    """
    key_types = {
        summary.name: summary.key_type for summary in database.list_datasets(release)
    }
    match key_types.get(dataset):
        case "integer":
            try:
                return int(key)
            except ValueError as error:
                raise InvalidRecordKeyError(
                    f"Dataset {dataset!r} requires an integer record key, not {key!r}."
                ) from error
        case _:
            return key
