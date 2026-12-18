"""CLI resolution helpers for settings-backed command defaults."""

from collections.abc import Mapping

import typer

from pfmsoft.eve_sd.settings import DEFAULT_TENANT, SETTINGS_KEY, EveSDSettings


def resolve_tenant(ctx: typer.Context, tenant: str | None) -> str:
    """Resolve an explicit, host-configured, or fallback CLI tenant.

    Args:
        ctx: Current command context.
        tenant: Explicit ``--tenant`` value, or ``None`` when omitted.

    Returns:
        The explicit tenant, host settings default, or code fallback.
    """
    if tenant is not None:
        return tenant

    root_object = ctx.find_root().obj
    if isinstance(root_object, Mapping):
        settings = root_object.get(SETTINGS_KEY)
        if isinstance(settings, EveSDSettings):
            return settings.default_tenant
    return DEFAULT_TENANT
