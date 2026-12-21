"""Public factories for settings-driven eve-sd construction."""

from pfmsoft.eve_sd.client import SdeClient
from pfmsoft.eve_sd.database import SdeDatabase
from pfmsoft.eve_sd.settings import EveSDSettings


def create_sde_client(settings: EveSDSettings) -> SdeClient:
    """Create an SDE client from one resolved settings snapshot.

    Args:
        settings: Resolved runtime settings used for tenant and service selection.

    Returns:
        A caller-owned resource with the same behavior as direct construction.
    """
    return SdeClient(
        tenant=settings.default_tenant,
        service_root_url=settings.sde_service_root_url,
    )


def open_sde_database(settings: EveSDSettings) -> SdeDatabase:
    """Open the configured managed database and validate its tenant.

    Args:
        settings: Resolved runtime settings used for database and tenant selection.

    Returns:
        An open database using direct ``SdeDatabase.open`` behavior.
    """
    return SdeDatabase.open(
        settings.sde_database_file,
        tenant=settings.default_tenant,
    )


def init_sde_database(settings: EveSDSettings) -> SdeDatabase:
    """Create an empty managed database for the resolved tenant.

    Args:
        settings: Resolved runtime settings used for database and tenant selection.

    Returns:
        An open, initialized database using direct ``SdeDatabase.init`` behavior.
    """
    return SdeDatabase.init(
        settings.sde_database_file,
        tenant=settings.default_tenant,
    )
