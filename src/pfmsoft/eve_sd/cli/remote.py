"""Commands for discovering remote SDE tenants and releases."""

from typing import Annotated

import typer

from pfmsoft.eve_sd import SdeClient
from pfmsoft.eve_sd.cli.output import (
    DEFAULT_INDENT,
    IndentOption,
    report_errors,
    write_json,
)
from pfmsoft.eve_sd.settings import DEFAULT_TENANT, LATEST

app = typer.Typer(no_args_is_help=True, help="Discover remote SDE releases.")


@app.command()
def tenants(indent: IndentOption = DEFAULT_INDENT) -> None:
    """List available SDE tenants."""
    with report_errors(), SdeClient() as client:
        write_json(client.list_tenants(), indent=indent)


@app.command()
def releases(
    tenant: Annotated[
        str, typer.Option("--tenant", help="Tenant whose releases to list.")
    ] = DEFAULT_TENANT,
    indent: IndentOption = DEFAULT_INDENT,
) -> None:
    """List releases available for a tenant."""
    with report_errors(), SdeClient(tenant=tenant) as client:
        write_json(client.list_releases(), indent=indent)


@app.command()
def release(
    tenant: Annotated[
        str, typer.Option("--tenant", help="Tenant whose release to retrieve.")
    ] = DEFAULT_TENANT,
    release: Annotated[
        str, typer.Option("--release", help="Release ID or latest.")
    ] = LATEST,
    indent: IndentOption = DEFAULT_INDENT,
) -> None:
    """Show a complete remote release manifest."""
    with report_errors(), SdeClient(tenant=tenant) as client:
        write_json(client.get_release(release=release).raw, indent=indent)
