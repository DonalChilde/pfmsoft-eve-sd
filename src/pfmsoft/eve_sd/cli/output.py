"""Shared JSON serialization, progress reporting, and expected-error handling.

Structured command results are written only to stdout. Download progress and
expected operational diagnostics use stderr, preserving stdout for redirection
and pipelines. Unexpected exceptions are deliberately not converted into
success-shaped output or silently swallowed.
"""

from collections.abc import Generator
from contextlib import contextmanager
from typing import Annotated

import msgspec
import typer

from pfmsoft.eve_sd.errors import SdeError
from pfmsoft.eve_sd.models import DownloadProgress

DEFAULT_INDENT = 2
"""Default JSON indentation used by every structured-output command."""
IndentOption = Annotated[
    int,
    typer.Option(
        "--indent",
        help="JSON indentation; 0 for one line, negative for compact output.",
    ),
]

_JSON_ENCODER = msgspec.json.Encoder()
"""Reusable CLI encoder; presentation formatting is separate from stored data."""


def write_json(value: object, *, indent: int) -> None:
    """Write a JSON value to stdout.

    Args:
        value: Value supported by msgspec JSON encoding.
        indent: Spaces per indentation level. Zero writes one line with
            separator spaces; a negative value strips unnecessary whitespace.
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
    """Translate expected operation failures to stderr and exit status 1.

    Only domain errors, OS errors, and invalid-value errors are intercepted.
    Programming errors propagate normally to avoid masking defects.

    Raises:
        typer.Exit: With status 1 when an expected operation error is caught.
    """
    try:
        yield
    except (SdeError, OSError, ValueError) as error:
        typer.echo(f"Error: {error}", err=True)
        raise typer.Exit(code=1) from error
