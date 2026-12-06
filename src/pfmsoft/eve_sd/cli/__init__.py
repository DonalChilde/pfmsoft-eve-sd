"""Reusable Typer commands for the rewrite-era SDE API."""

import typer

from pfmsoft.eve_sd.cli.db import app as db_app
from pfmsoft.eve_sd.cli.download import download as download_command
from pfmsoft.eve_sd.cli.remote import app as remote_app

app = typer.Typer(no_args_is_help=True, help="Work with EVE Online static data.")
app.add_typer(remote_app, name="remote")
app.add_typer(db_app, name="db")
app.command(name="download")(download_command)
