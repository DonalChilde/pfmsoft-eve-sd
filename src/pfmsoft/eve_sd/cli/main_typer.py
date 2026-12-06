"""Standalone entry point for the rewrite-era eve-sd Typer application.

This wrapper owns standalone settings and logging initialization, then mounts
the reusable command app. Embedded applications should mount
``pfmsoft.eve_sd.cli.app`` instead and provide settings/logging themselves.
"""

import logging

import typer

from pfmsoft.eve_sd import __app_name__, __version__
from pfmsoft.eve_sd.cli import app as main_app
from pfmsoft.eve_sd.cli.output import report_errors
from pfmsoft.eve_sd.logging_config import setup_logging
from pfmsoft.eve_sd.settings import SETTINGS_KEY, get_settings

logger = logging.getLogger(__name__)


def default_options(ctx: typer.Context) -> None:
    """Initialize standalone logging and provide settings in Typer context.

    Subcommands receive an object keyed by ``SETTINGS_KEY``. The reusable app
    does not call this callback, so an embedding host retains ownership of its
    own context and logging configuration.
    """
    with report_errors():
        settings = get_settings()
        setup_logging(log_dir=settings.logging_directory)
        logger.info("Starting %s v%s", __app_name__, __version__)
        ctx.obj = {SETTINGS_KEY: settings}


app = typer.Typer(
    no_args_is_help=True,
    callback=default_options,
    help="Work with EVE Online static data.",
)
app.add_typer(main_app)
