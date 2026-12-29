"""Typer adapters for local SDE database operations.

``db init`` creates an empty database and ``db create`` creates a seeded one.
Both refuse to replace an existing path. Other commands open an existing
database. Results are JSON on stdout and expected operation errors are
diagnostics on stderr. Query release selectors default to the current
snapshot; ``--release`` selects a retained historical snapshot. Commands use
the application-managed database unless ``--db`` selects a user-provided path.
"""

from collections.abc import Mapping
from pathlib import Path
from typing import Annotated

import typer

from pfmsoft.eve_sd import LocalizedLanguage, SdeDatabase
from pfmsoft.eve_sd.cli.model_generation import (
    EXERCISE_LANGUAGE_HELP,
    FORMAT_HELP,
    LOCALIZED_HELP,
    generate_models,
)
from pfmsoft.eve_sd.cli.output import (
    DEFAULT_INDENT,
    IndentOption,
    report_errors,
    show_download_progress,
    write_json,
)
from pfmsoft.eve_sd.cli.settings import resolve_tenant
from pfmsoft.eve_sd.cli.storage import SourceOption, release_source
from pfmsoft.eve_sd.errors import InvalidRecordKeyError
from pfmsoft.eve_sd.settings import SETTINGS_KEY, EveSDSettings

app = typer.Typer(no_args_is_help=True, help="Manage a local SDE database.")

DatabaseOption = Annotated[
    Path | None,
    typer.Option(
        "--db",
        help=(
            "Path to a user-provided SDE database; defaults to the "
            "application-managed database."
        ),
        dir_okay=False,
    ),
]
ReleaseOption = Annotated[
    str | None,
    typer.Option("--release", help="Retained release ID; defaults to current."),
]
DatasetOption = Annotated[str, typer.Option("--dataset", help="Dataset name.")]


@app.command()
def init(
    ctx: typer.Context,
    db: DatabaseOption = None,
    tenant: Annotated[
        str | None, typer.Option("--tenant", help="Tenant the database will contain.")
    ] = None,
    indent: IndentOption = DEFAULT_INDENT,
) -> None:
    """Create an empty tenant database and refuse to replace an existing file.

    The database API creates missing parent directories. The JSON result
    reports the resolved tenant and destination path.
    """
    with report_errors():
        database_path = _resolve_database_path(ctx, db)
        selected_tenant = resolve_tenant(ctx, tenant)
        with SdeDatabase.init(database_path, tenant=selected_tenant) as database:
            write_json(
                {"database": str(database.path), "tenant": database.tenant},
                indent=indent,
            )


@app.command()
def create(
    ctx: typer.Context,
    db: DatabaseOption = None,
    tenant: Annotated[
        str | None, typer.Option("--tenant", help="Tenant the database will contain.")
    ] = None,
    download: Annotated[
        bool, typer.Option("--download", help="Download the latest release.")
    ] = False,
    source: SourceOption = None,
    indent: IndentOption = DEFAULT_INDENT,
) -> None:
    """Create and seed a database from a download or a local release.

    Choose exactly one source: --download or --from PATH.
    """
    with report_errors():
        if download == (source is not None):
            raise ValueError("Choose exactly one source: --download or --from PATH.")
        database_path = _resolve_database_path(ctx, db)
        selected_tenant = resolve_tenant(ctx, tenant)
        with (
            release_source(selected_tenant, directory=source) as selected,
            SdeDatabase.create(
                database_path,
                tenant=selected_tenant,
                source=selected,
                progress=show_download_progress,
            ) as database,
        ):
            write_json(
                {
                    "database": str(database.path),
                    "tenant": database.tenant,
                    "release_id": database.get_release().release_id,
                },
                indent=indent,
            )


@app.command()
def sync(
    ctx: typer.Context,
    db: DatabaseOption = None,
    source: SourceOption = None,
    indent: IndentOption = DEFAULT_INDENT,
) -> None:
    """Synchronize remote latest or a complete local release."""
    with (
        report_errors(),
        SdeDatabase.open(_resolve_database_path(ctx, db)) as database,
        release_source(database.tenant, directory=source) as selected,
    ):
        write_json(
            database.sync(selected, progress=show_download_progress),
            indent=indent,
        )


@app.command()
def freshness(
    ctx: typer.Context,
    db: DatabaseOption = None,
    source: SourceOption = None,
    indent: IndentOption = DEFAULT_INDENT,
) -> None:
    """Compare current data versions with remote latest or a local manifest.

    The result reports dataset membership and version changes. It does not
    compare schemas or modify the database.
    """
    with (
        report_errors(),
        SdeDatabase.open(_resolve_database_path(ctx, db)) as database,
        release_source(database.tenant, directory=source) as selected,
    ):
        write_json(database.freshness(selected), indent=indent)


@app.command()
def releases(
    ctx: typer.Context,
    db: DatabaseOption = None,
    indent: IndentOption = DEFAULT_INDENT,
) -> None:
    """List retained local releases, newest first."""
    with (
        report_errors(),
        SdeDatabase.open(_resolve_database_path(ctx, db)) as database,
    ):
        write_json(database.list_releases(), indent=indent)


@app.command()
def release(
    ctx: typer.Context,
    db: DatabaseOption = None,
    release: ReleaseOption = None,
    indent: IndentOption = DEFAULT_INDENT,
) -> None:
    """Show the complete stored manifest for current or selected release.

    With no ``--release``, the current snapshot is selected. The raw manifest
    is emitted so fields unknown to this eve-sd version are preserved.
    """
    with (
        report_errors(),
        SdeDatabase.open(_resolve_database_path(ctx, db)) as database,
    ):
        write_json(database.get_release(release).raw, indent=indent)


@app.command()
def datasets(
    ctx: typer.Context,
    db: DatabaseOption = None,
    release: ReleaseOption = None,
    indent: IndentOption = DEFAULT_INDENT,
) -> None:
    """List datasets and local index metadata for a release snapshot.

    The optional release selector defaults to current; record bodies are not
    included in this listing.
    """
    with (
        report_errors(),
        SdeDatabase.open(_resolve_database_path(ctx, db)) as database,
    ):
        write_json(database.list_datasets(release), indent=indent)


@app.command()
def schema(
    ctx: typer.Context,
    dataset: DatasetOption,
    db: DatabaseOption = None,
    release: ReleaseOption = None,
    indent: IndentOption = DEFAULT_INDENT,
) -> None:
    """Show the complete stored upstream JSON schema for one dataset."""
    with (
        report_errors(),
        SdeDatabase.open(_resolve_database_path(ctx, db)) as database,
    ):
        write_json(database.get_schema(dataset, release=release), indent=indent)


@app.command()
def models(
    ctx: typer.Context,
    output: Annotated[
        Path,
        typer.Option("--to", help="Directory for generated packages.", file_okay=False),
    ],
    formats: Annotated[
        list[str],
        typer.Option("--format", help=FORMAT_HELP),
    ],
    db: DatabaseOption = None,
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
    localized: Annotated[
        bool, typer.Option("--localized", help=LOCALIZED_HELP)
    ] = False,
    exercise_language: Annotated[
        str | None,
        typer.Option("--exercise-language", help=EXERCISE_LANGUAGE_HELP),
    ] = None,
    indent: IndentOption = DEFAULT_INDENT,
) -> None:
    """Generate self-contained model packages for a retained release.

    With --exercise, an isolated worker reads every selected dataset once
    without conversion and once per selected format per trial. It verifies
    counts, keys, model types, and normalized record values outside the timed
    reads. TypedDict converters are identity casts, not validation.

    With --exercise, the command writes model-exercise.json alongside the models.
    With --localized, the report is model-exercise-localized.json.
    Failed checks produce a nonzero exit while preserving the report and models.
    Timings include SQLite retrieval, JSON decoding, and conversion, but not
    verification; they are exploratory rather than cold-cache benchmarks.
    """
    with (
        report_errors(),
        SdeDatabase.open(_resolve_database_path(ctx, db)) as database,
    ):
        generate_models(
            database,
            output=output,
            formats=formats,
            datasets=datasets,
            release=release,
            overwrite=overwrite,
            exercise=exercise,
            exercise_repeat=exercise_repeat,
            localized=localized,
            exercise_language=exercise_language,
            indent=indent,
        )


@app.command()
def count(
    ctx: typer.Context,
    dataset: DatasetOption,
    db: DatabaseOption = None,
    release: ReleaseOption = None,
    indent: IndentOption = DEFAULT_INDENT,
) -> None:
    """Count indexed records in one dataset and selected release."""
    with (
        report_errors(),
        SdeDatabase.open(_resolve_database_path(ctx, db)) as database,
    ):
        write_json(database.count(dataset, release=release), indent=indent)


@app.command()
def get(
    ctx: typer.Context,
    dataset: DatasetOption,
    key: Annotated[
        str,
        typer.Option("--key", help="Record key, parsed by the dataset key type."),
    ],
    db: DatabaseOption = None,
    release: ReleaseOption = None,
    localized: Annotated[
        LocalizedLanguage | None,
        typer.Option(
            "--localized",
            help="Select a language; fall back to English, then None or NotAvailable.",
        ),
    ] = None,
    indent: IndentOption = DEFAULT_INDENT,
) -> None:
    """Fetch one record using the dataset's declared integer or string key.

    The CLI parses the text key according to the selected dataset schema. A
    missing record is an error with a nonzero exit. ``--localized`` replaces
    schema-identified localized objects with the selected language, falling
    back to English. Only the record object is written to stdout on success.

    Raises:
        typer.Exit: If the record is missing.
    """
    with (
        report_errors(),
        SdeDatabase.open(_resolve_database_path(ctx, db)) as database,
    ):
        typed_key = _parse_key(database, dataset=dataset, key=key, release=release)
        record = database.get_record(
            dataset, typed_key, release=release, localized=localized
        )
        if record is None:
            typer.echo(
                f"Error: Record {typed_key!r} is not present in dataset {dataset!r}.",
                err=True,
            )
            raise typer.Exit(code=1)
        write_json(record, indent=indent)


@app.command()
def records(
    ctx: typer.Context,
    dataset: DatasetOption,
    db: DatabaseOption = None,
    release: ReleaseOption = None,
    localized: Annotated[
        LocalizedLanguage | None,
        typer.Option(
            "--localized",
            help="Select a language; fall back to English, then None or NotAvailable.",
        ),
    ] = None,
    limit: Annotated[
        int, typer.Option("--limit", help="Maximum records to return.", min=1)
    ] = 100,
    offset: Annotated[
        int, typer.Option("--offset", help="Records to skip.", min=0)
    ] = 0,
    indent: IndentOption = DEFAULT_INDENT,
) -> None:
    """List a page of records as ordered key and record pairs.

    Each pair is a two-element JSON array containing the key and record.
    Keys are sorted by SQLite according to their declared integer or string
    type. ``limit`` must be positive and ``offset`` non-negative; both must
    fit in SQLite's signed 64-bit integer range. ``--localized`` replaces
    schema-identified localized objects with the selected language, falling
    back to English.
    """
    with (
        report_errors(),
        SdeDatabase.open(_resolve_database_path(ctx, db)) as database,
    ):
        write_json(
            database.get_paged_records(
                dataset,
                release=release,
                localized=localized,
                limit=limit,
                offset=offset,
            ),
            indent=indent,
        )


@app.command()
def rollback(
    ctx: typer.Context,
    release: Annotated[
        str, typer.Option("--release", help="Earlier retained release to activate.")
    ],
    db: DatabaseOption = None,
    indent: IndentOption = DEFAULT_INDENT,
) -> None:
    """Activate an earlier retained release without deleting history.

    The API verifies the target before changing the current-release pointer.
    """
    with (
        report_errors(),
        SdeDatabase.open(_resolve_database_path(ctx, db)) as database,
    ):
        write_json(database.rollback(release=release), indent=indent)


@app.command()
def retain(
    ctx: typer.Context,
    current: Annotated[str, typer.Option("--current", help="Release to make current.")],
    oldest: Annotated[
        str, typer.Option("--oldest", help="Oldest release to retain, inclusive.")
    ],
    db: DatabaseOption = None,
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
    with (
        report_errors(),
        SdeDatabase.open(_resolve_database_path(ctx, db)) as database,
    ):
        result = database.retain_release_range(
            current=current,
            oldest=oldest,
            dry_run=not apply,
        )
        write_json(result, indent=indent)


def _resolve_database_path(ctx: typer.Context, database: Path | None) -> Path:
    """Resolve an explicit database override or the managed application path.

    Args:
        ctx: Current Typer context, whose root object may contain host settings.
        database: Explicit ``--db`` value, or ``None`` for the managed path.

    Returns:
        The selected database path.

    Raises:
        ValueError: If no explicit path was provided and usable settings are
            unavailable from the embedding host.
    """
    if database is not None:
        return database
    root_object = ctx.find_root().obj
    if isinstance(root_object, Mapping):
        settings = root_object.get(SETTINGS_KEY)
        if isinstance(settings, EveSDSettings):
            return settings.sde_database_file
    raise ValueError(
        "Application settings are unavailable; provide the database path with --db."
    )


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
