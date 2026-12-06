"""JSON output and error handling shared by CLI commands."""

from collections.abc import Iterator
from contextlib import contextmanager

import msgspec
import typer

from pfmsoft.eve_sd.errors import SdeError
from pfmsoft.eve_sd.models import DownloadProgress


def write_json(value: object) -> None:
    """Write a JSON value to stdout."""
    typer.echo(msgspec.json.encode(value).decode("utf-8"))


def show_download_progress(progress: DownloadProgress) -> None:
    """Report a completed download asset on stderr."""
    typer.echo(
        f"[{progress.completed}/{progress.total}] "
        f"{progress.dataset} ({progress.asset_type})",
        err=True,
    )


@contextmanager
def report_errors() -> Iterator[None]:
    """Report expected operation errors on stderr with a nonzero exit status."""
    try:
        yield
    except (SdeError, OSError, ValueError) as error:
        typer.echo(f"Error: {error}", err=True)
        raise typer.Exit(code=1) from error
