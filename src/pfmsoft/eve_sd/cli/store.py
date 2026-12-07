"""Typer commands for creating and maintaining a file-backed SDE store."""

import os
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Annotated

import typer

from pfmsoft.eve_sd import SdeClient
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
