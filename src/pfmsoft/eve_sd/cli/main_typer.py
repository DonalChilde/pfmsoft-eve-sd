"""Entrypoint for the rewrite-era eve-sd command-line interface."""

import logging

import typer

from pfmsoft.eve_sd import __app_name__, __version__
from pfmsoft.eve_sd.cli import app as main_app
from pfmsoft.eve_sd.cli.output import report_errors
from pfmsoft.eve_sd.logging_config import setup_logging
from pfmsoft.eve_sd.settings import SETTINGS_KEY, get_settings

logger = logging.getLogger(__name__)


def default_options(ctx: typer.Context) -> None:
    """Initialize logging and share settings with CLI subcommands."""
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
