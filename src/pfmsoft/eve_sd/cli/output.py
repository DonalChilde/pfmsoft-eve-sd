"""JSON output and error handling shared by CLI commands."""

from collections.abc import Generator
from contextlib import contextmanager
from typing import Annotated

import msgspec
import typer

from pfmsoft.eve_sd.errors import SdeError
from pfmsoft.eve_sd.models import DownloadProgress

DEFAULT_INDENT = 2
IndentOption = Annotated[
    int,
    typer.Option(
        "--indent",
        help="JSON indentation; 0 for one line, negative for compact output.",
    ),
]

_JSON_ENCODER = msgspec.json.Encoder()


def write_json(value: object, *, indent: int) -> None:
    """Write a JSON value to stdout.

    Args:
        value: Value supported by msgspec JSON encoding.
        indent: Spaces per indentation level; 0 writes one spaced line and a
            negative value writes compact JSON.
    """
    content = _JSON_ENCODER.encode(value)
    if indent >= 0:
        content = msgspec.json.format(content, indent=indent)
    typer.echo(content.decode("utf-8"))


def show_download_progress(progress: DownloadProgress) -> None:
    """Report a completed download asset on stderr."""
    typer.echo(
        f"[{progress.completed}/{progress.total}] "
        f"{progress.dataset} ({progress.asset_type})",
        err=True,
    )


@contextmanager
def report_errors() -> Generator[None]:
    """Report expected operation errors on stderr with a nonzero exit status."""
    try:
        yield
    except (SdeError, OSError, ValueError) as error:
        typer.echo(f"Error: {error}", err=True)
        raise typer.Exit(code=1) from error
