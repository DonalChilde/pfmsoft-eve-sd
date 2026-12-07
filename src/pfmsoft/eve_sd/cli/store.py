"""Typer commands for creating and maintaining a file-backed SDE store."""

import os
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Annotated

import typer

from pfmsoft.eve_sd import SdeClient
from pfmsoft.eve_sd.cli.model_generation import generate_models
from pfmsoft.eve_sd.cli.output import (
    DEFAULT_INDENT,
    IndentOption,
    report_errors,
    show_download_progress,
    write_json,
)
from pfmsoft.eve_sd.file_store import SdeFileStore
from pfmsoft.eve_sd.settings import DEFAULT_TENANT

app = typer.Typer(no_args_is_help=True, help="Manage a directory-backed SDE store.")

StoreOption = Annotated[
    Path, typer.Option("--store", help="Path to the file-backed SDE store.")
]


@app.command()
def create(
    store: StoreOption,
    tenant: Annotated[
        str, typer.Option("--tenant", help="Tenant associated with this store.")
    ] = DEFAULT_TENANT,
    download: Annotated[
        bool, typer.Option("--download", help="Download the latest release.")
    ] = False,
    source: Annotated[
        Path | None,
        typer.Option(
            "--from",
            help="Import a complete release directory without network access.",
            file_okay=False,
            exists=True,
        ),
    ] = None,
    indent: IndentOption = DEFAULT_INDENT,
) -> None:
    """Create and seed a store from a download or a local release directory."""
    with report_errors():
        if download == (source is not None):
            raise ValueError("Choose exactly one source: --download or --from PATH.")
        destination = store.expanduser().resolve()
        if destination.exists() or destination.is_symlink():
            raise FileExistsError(f"File store already exists: {destination}")
        destination.parent.mkdir(parents=True, exist_ok=True)

        with TemporaryDirectory(
            prefix=f".{destination.name}.", dir=destination.parent
        ) as temporary:
            staging = Path(temporary) / destination.name
            file_store = SdeFileStore.create(staging, tenant=tenant)
            if source is not None:
                typer.echo(
                    "Warning: The downloaded release's tenant cannot be verified. "
                    f"Ensure it matches the selected tenant {tenant!r}.",
                    err=True,
                )
                release_directory = source
            else:
                with SdeClient(tenant=tenant) as client:
                    release_directory = client.download_release(
                        Path(temporary) / "download",
                        progress=show_download_progress,
                    )
            summary = file_store.import_release(release_directory)
            os.rename(staging, destination)
            write_json(
                {
                    "store": str(destination),
                    "tenant": tenant,
                    "release_id": summary.release_id,
                },
                indent=indent,
            )


@app.command()
def sync(
    store: StoreOption,
    indent: IndentOption = DEFAULT_INDENT,
) -> None:
    """Synchronize the store to the latest release."""
    with report_errors():
        file_store = SdeFileStore.open(store)
        with SdeClient(tenant=file_store.tenant) as client:
            summary = file_store.sync(client, progress=show_download_progress)
        write_json(summary, indent=indent)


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
    """Verify stored release and dataset digests on demand."""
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
        typer.Option("--format", help="Model format; repeat for multiple formats."),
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
    indent: IndentOption = DEFAULT_INDENT,
) -> None:
    """Generate model packages for a file-store release.

    With --exercise, an isolated worker times a full raw JSONL read and one
    converted read per format for each dataset and trial. It then reads and
    converts each dataset again to verify counts, model types, and values
    outside the timers. TypedDict converters are identity casts, not validation.

    With --exercise, the command writes model-exercise.json alongside the models.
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
            indent=indent,
        )
