"""Command for downloading a complete remote release."""

from pathlib import Path
from typing import Annotated

import typer

from pfmsoft.eve_sd import DownloadProgress, SdeClient
from pfmsoft.eve_sd.cli.output import report_errors, write_json
from pfmsoft.eve_sd.settings import DEFAULT_TENANT, LATEST


def _show_progress(progress: DownloadProgress) -> None:
    """Report a completed download asset on stderr."""
    typer.echo(
        f"[{progress.completed}/{progress.total}] "
        f"{progress.dataset} ({progress.asset_type})",
        err=True,
    )


def download(
    to: Annotated[
        Path,
        typer.Option("--to", help="Output directory for the release.", file_okay=False),
    ],
    tenant: Annotated[
        str, typer.Option("--tenant", help="Tenant whose release to download.")
    ] = DEFAULT_TENANT,
    release: Annotated[
        str, typer.Option("--release", help="Release ID or latest.")
    ] = LATEST,
    quiet: Annotated[
        bool, typer.Option("--quiet", help="Suppress download progress.")
    ] = False,
) -> None:
    """Download a complete release and its schemas."""
    with report_errors(), SdeClient(tenant=tenant) as client:
        directory = client.download_release(
            to,
            release=release,
            progress=None if quiet else _show_progress,
        )
        write_json({"directory": str(directory)})
