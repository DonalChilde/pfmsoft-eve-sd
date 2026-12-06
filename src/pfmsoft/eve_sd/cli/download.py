"""Typer command for downloading one complete remote release.

The client creates the output root and publishes the selected release in a
release-ID subdirectory. Existing release directories are never overwritten.
JSON results and errors are kept separate from optional asset progress:
results go to stdout, progress to stderr, and ``--quiet``/``-q`` suppresses
only progress.
"""

from pathlib import Path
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
from pfmsoft.eve_sd.settings import DEFAULT_TENANT, LATEST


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
        bool, typer.Option("--quiet", "-q", help="Suppress download progress.")
    ] = False,
    indent: IndentOption = DEFAULT_INDENT,
) -> None:
    """Download all JSONL datasets and schemas for one release."""
    with report_errors(), SdeClient(tenant=tenant) as client:
        directory = client.download_release(
            to,
            release=release,
            progress=None if quiet else show_download_progress,
        )
        write_json({"directory": str(directory)}, indent=indent)
