"""Shared helpers for eve-sd CLI commands."""

from enum import StrEnum
from typing import cast

import typer

from pfmsoft.eve_sd.old.settings import SETTINGS_KEY, EveSDSettings


def get_esd_settings_from_context(ctx: typer.Context) -> EveSDSettings:
    """Get the EveStaticDataSettings instance from the Typer context."""
    if ctx.obj is None or SETTINGS_KEY not in ctx.obj:
        raise ValueError("ESD settings not found in context.")
    return cast(EveSDSettings, ctx.obj[SETTINGS_KEY])


class ReportChoice(StrEnum):
    """Enumeration of report types for schema reporting output."""

    JSON = "json"
    MARKDOWN = "markdown"
    NONE = "none"
