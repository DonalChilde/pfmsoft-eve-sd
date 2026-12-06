"""Commands for creating and updating a local SDE database."""

from pathlib import Path
from typing import Annotated

import typer

from pfmsoft.eve_sd import SdeClient, SdeDatabase
from pfmsoft.eve_sd.cli.output import report_errors, show_download_progress, write_json
from pfmsoft.eve_sd.settings import DEFAULT_TENANT

app = typer.Typer(no_args_is_help=True, help="Manage a local SDE database.")

DatabaseOption = Annotated[
    Path, typer.Option("--db", help="Path to the SDE database.", dir_okay=False)
]


@app.command()
def init(
    db: DatabaseOption,
    tenant: Annotated[
        str, typer.Option("--tenant", help="Tenant the database will contain.")
    ] = DEFAULT_TENANT,
) -> None:
    """Create an empty database; refuse an existing path."""
    with report_errors(), SdeDatabase.create(db, tenant=tenant) as database:
        write_json({"database": str(database.path), "tenant": database.tenant})


@app.command(name="import")
def import_release(
    db: DatabaseOption,
    source: Annotated[
        Path,
        typer.Option(
            "--from",
            help="Directory containing a complete downloaded release.",
            file_okay=False,
        ),
    ],
) -> None:
    """Import a complete local release."""
    with report_errors(), SdeDatabase.open(db) as database:
        write_json(database.import_release(source))


@app.command()
def sync(
    db: DatabaseOption,
    quiet: Annotated[
        bool, typer.Option("--quiet", help="Suppress download progress.")
    ] = False,
) -> None:
    """Incrementally synchronize the latest release for the database tenant."""
    with (
        report_errors(),
        SdeDatabase.open(db) as database,
        SdeClient(tenant=database.tenant) as client,
    ):
        write_json(
            database.sync(client, progress=None if quiet else show_download_progress)
        )
