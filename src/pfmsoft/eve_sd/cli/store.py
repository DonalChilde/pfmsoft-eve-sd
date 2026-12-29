"""Typer commands for creating and maintaining a file-backed SDE store."""

from pathlib import Path
from typing import Annotated

import typer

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
from pfmsoft.eve_sd.file_store import SdeFileStore

app = typer.Typer(no_args_is_help=True, help="Manage a directory-backed SDE store.")

StoreOption = Annotated[
    Path, typer.Option("--store", help="Path to the file-backed SDE store.")
]


@app.command()
def init(
    ctx: typer.Context,
    store: StoreOption,
    tenant: Annotated[
        str | None, typer.Option("--tenant", help="Tenant associated with this store.")
    ] = None,
    indent: IndentOption = DEFAULT_INDENT,
) -> None:
    """Create an empty tenant-bound file store."""
    with report_errors():
        selected_tenant = resolve_tenant(ctx, tenant)
        file_store = SdeFileStore.init(store, tenant=selected_tenant)
        write_json(
            {"store": str(file_store.path), "tenant": selected_tenant},
            indent=indent,
        )


@app.command()
def create(
    ctx: typer.Context,
    store: StoreOption,
    tenant: Annotated[
        str | None, typer.Option("--tenant", help="Tenant associated with this store.")
    ] = None,
    download: Annotated[
        bool, typer.Option("--download", help="Download the latest release.")
    ] = False,
    source: SourceOption = None,
    indent: IndentOption = DEFAULT_INDENT,
) -> None:
    """Create and seed a store from a download or a local release directory.

    Choose exactly one source: --download or --from PATH.
    """
    with report_errors():
        if download == (source is not None):
            raise ValueError("Choose exactly one source: --download or --from PATH.")
        selected_tenant = resolve_tenant(ctx, tenant)
        with release_source(selected_tenant, directory=source) as selected:
            file_store = SdeFileStore.create(
                store,
                tenant=selected_tenant,
                source=selected,
                progress=show_download_progress,
            )
            write_json(
                {
                    "store": str(file_store.path),
                    "tenant": selected_tenant,
                    "release_id": file_store.get_release().release_id,
                },
                indent=indent,
            )


@app.command()
def sync(
    store: StoreOption,
    source: SourceOption = None,
    indent: IndentOption = DEFAULT_INDENT,
) -> None:
    """Synchronize remote latest or a complete local release."""
    with report_errors():
        file_store = SdeFileStore.open(store)
        with release_source(file_store.tenant, directory=source) as selected:
            summary = file_store.sync(selected, progress=show_download_progress)
        write_json(summary, indent=indent)


@app.command()
def freshness(
    store: StoreOption,
    source: SourceOption = None,
    indent: IndentOption = DEFAULT_INDENT,
) -> None:
    """Compare current dataset versions with remote latest or a local manifest."""
    with report_errors():
        file_store = SdeFileStore.open(store)
        with release_source(file_store.tenant, directory=source) as selected:
            write_json(file_store.freshness(selected), indent=indent)


@app.command()
def releases(store: StoreOption, indent: IndentOption = DEFAULT_INDENT) -> None:
    """List retained releases, newest first."""
    with report_errors():
        write_json(SdeFileStore.open(store).list_releases(), indent=indent)


@app.command()
def release(
    store: StoreOption,
    release: Annotated[
        str | None,
        typer.Option("--release", help="Retained release ID; defaults to current."),
    ] = None,
    indent: IndentOption = DEFAULT_INDENT,
) -> None:
    """Show the complete stored manifest for current or selected release."""
    with report_errors():
        write_json(SdeFileStore.open(store).get_release(release).raw, indent=indent)


@app.command()
def datasets(
    store: StoreOption,
    release: Annotated[
        str | None,
        typer.Option("--release", help="Retained release ID; defaults to current."),
    ] = None,
    indent: IndentOption = DEFAULT_INDENT,
) -> None:
    """List dataset and schema metadata for a release."""
    with report_errors():
        write_json(SdeFileStore.open(store).list_datasets(release), indent=indent)


@app.command()
def schema(
    store: StoreOption,
    dataset: Annotated[str, typer.Option("--dataset", help="Dataset name.")],
    release: Annotated[
        str | None,
        typer.Option("--release", help="Retained release ID; defaults to current."),
    ] = None,
    indent: IndentOption = DEFAULT_INDENT,
) -> None:
    """Show the stored upstream JSON schema for a dataset."""
    with report_errors():
        write_json(
            SdeFileStore.open(store).get_schema(dataset, release=release), indent=indent
        )


@app.command()
def rollback(
    store: StoreOption,
    release: Annotated[
        str, typer.Option("--release", help="Earlier retained release to activate.")
    ],
    indent: IndentOption = DEFAULT_INDENT,
) -> None:
    """Activate an earlier retained release without deleting history.

    Before switching, reads the target manifest and all data and schema assets
    in full to verify their hashes and sizes. Integrity failures leave the
    current release unchanged.
    """
    with report_errors():
        write_json(SdeFileStore.open(store).rollback(release=release), indent=indent)


@app.command()
def verify(
    store: StoreOption,
    release: Annotated[
        str | None,
        typer.Option("--release", help="Release ID; defaults to current."),
    ] = None,
    dataset: Annotated[
        str | None, typer.Option("--dataset", help="Dataset name to verify.")
    ] = None,
    indent: IndentOption = DEFAULT_INDENT,
) -> None:
    """Verify stored release and dataset digests on demand.

    --dataset limits asset hashing, but metadata, paths, and sizes for every
    dataset in the selected release are checked. Opening the store also
    validates its current release.
    """
    with report_errors():
        file_store = SdeFileStore.open(store)
        file_store.verify(release=release, dataset=dataset)
        write_json(
            {
                "store": str(file_store.path),
                "release": release or file_store.current_release_id,
                "dataset": dataset,
                "verified": True,
            },
            indent=indent,
        )


@app.command()
def models(
    store: StoreOption,
    output: Annotated[
        Path,
        typer.Option("--to", help="Directory for generated packages.", file_okay=False),
    ],
    formats: Annotated[
        list[str],
        typer.Option("--format", help=FORMAT_HELP),
    ],
    datasets: Annotated[
        list[str] | None,
        typer.Option(
            "--dataset", help="Dataset to generate; repeat to select multiple."
        ),
    ] = None,
    release: Annotated[
        str | None,
        typer.Option("--release", help="Retained release ID; defaults to current."),
    ] = None,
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
    """Generate model packages for a file-store release.

    With --exercise, an isolated worker times a full raw JSONL read and one
    converted read per format for each dataset and trial. It then reads and
    converts each dataset again to verify counts, model types, and values
    outside the timers. TypedDict converters are identity casts, not validation.

    With --exercise, the command writes model-exercise.json alongside the models.
    With --localized, the report is model-exercise-localized.json.
    Failed checks produce a nonzero exit while preserving the report and models.
    Timings are exploratory and differ from SQLite's full-list retrieval.
    """
    with report_errors():
        file_store = SdeFileStore.open(store)
        generate_models(
            file_store,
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
