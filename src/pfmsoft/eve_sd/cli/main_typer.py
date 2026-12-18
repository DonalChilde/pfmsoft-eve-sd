"""Standalone entry point for the rewrite-era eve-sd Typer application.

This wrapper owns standalone settings and logging initialization, then mounts
the reusable command app. Embedded applications should mount
``pfmsoft.eve_sd.cli.app`` instead and provide settings/logging themselves.
"""

import logging
from pathlib import Path
from typing import Annotated

import typer

from pfmsoft.eve_sd import __app_name__, __version__
from pfmsoft.eve_sd.cli import app as main_app
from pfmsoft.eve_sd.cli.output import report_errors
from pfmsoft.eve_sd.logging_config import setup_logging
from pfmsoft.eve_sd.settings import (
    SETTINGS_KEY,
    get_settings,
    initialize_settings,
)

logger = logging.getLogger(__name__)


def _show_version(value: bool) -> None:
    """Print the version and exit before application initialization."""
    if value:
        typer.echo(f"{__app_name__} {__version__}")
        raise typer.Exit()


def default_options(
    ctx: typer.Context,
    application_directory: Annotated[
        Path | None,
        typer.Option(
            "--application-directory",
            file_okay=False,
            help="Application data and log directory (created if needed).",
        ),
    ] = None,
    version: Annotated[
        bool,
        typer.Option(
            "--version",
            callback=_show_version,
            is_eager=True,
            help="Show the version and exit.",
        ),
    ] = False,
) -> None:
    """Initialize standalone logging and provide settings in Typer context.

    Subcommands receive an object keyed by ``SETTINGS_KEY``. The reusable app
    does not call this callback, so an embedding host retains ownership of its
    own context and logging configuration.
    """
    with report_errors():
        settings = get_settings(application_directory=application_directory)
        settings = initialize_settings(settings)
        setup_logging(
            log_dir=settings.logging_directory,
            log_level=settings.log_level,
        )
        logger.info("Starting %s v%s", __app_name__, __version__)
        ctx.obj = {SETTINGS_KEY: settings}


app = typer.Typer(
    no_args_is_help=True,
    callback=default_options,
    help="Work with EVE Online static data.",
)
app.add_typer(main_app)
