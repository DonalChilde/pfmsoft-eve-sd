"""Shared CLI source selection for storage operations."""

from collections.abc import Generator
from contextlib import contextmanager
from pathlib import Path
from typing import Annotated

import typer

from pfmsoft.eve_sd.client import SdeClient

SourceOption = Annotated[
    Path | None,
    typer.Option(
        "--from", help="Previously downloaded release directory.", file_okay=False
    ),
]


@contextmanager
def release_source(
    tenant: str, *, directory: Path | None
) -> Generator[Path | SdeClient]:
    """Yield a local source or an owned client, warning about local tenant identity."""
    if directory is not None:
        typer.echo(
            "Warning: The download's tenant cannot be verified. "
            f"Ensure it matches the target tenant {tenant!r}.",
            err=True,
        )
        yield directory
    else:
        with SdeClient(tenant=tenant) as client:
            yield client
