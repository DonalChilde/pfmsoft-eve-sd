"""Reusable Typer app for embedding the rewrite-era SDE commands.

This module composes remote discovery, download, and database subcommands but
does not initialize settings or configure logging. A standalone executable
wraps this app; an embedding Typer host supplies its own settings context.
"""

import typer

from pfmsoft.eve_sd.cli.db import app as db_app
from pfmsoft.eve_sd.cli.download import download as download_command
from pfmsoft.eve_sd.cli.remote import app as remote_app
from pfmsoft.eve_sd.cli.store import app as store_app

app = typer.Typer(no_args_is_help=True, help="Work with EVE Online static data.")
app.add_typer(remote_app, name="remote")
app.add_typer(db_app, name="db")
app.add_typer(store_app, name="store")
app.command(name="download")(download_command)
