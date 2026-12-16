"""Defaults and runtime settings for eve-sd.

Endpoint constants are the single source for the live service defaults.
``ApplicationSettingsPydantic`` loads the application directory from the
environment or ``.env`` files; endpoint URLs are not environment-overridden.
``get_settings`` converts that configuration to the runtime dataclass and
creates the application and logging directories.
"""

from dataclasses import dataclass
from pathlib import Path
from uuid import NAMESPACE_DNS, uuid5

from pydantic_settings import BaseSettings, SettingsConfigDict
from typer import get_app_dir

from pfmsoft.eve_sd import __app_name__, __url__, __version__
from pfmsoft.eve_sd.snippets.user_agent import HostIdentity, build_user_agent

EVE_SD_HOST_IDENTITY: HostIdentity = {
    "product_name": __app_name__,
    "version": __version__,
    "contact": __url__,
}
"""Identity used to identify eve-sd in outbound HTTP requests."""

USER_AGENT = build_user_agent([EVE_SD_HOST_IDENTITY])
"""HTTP user-agent identifying the application and its project URL."""
APP_DOMAIN = f"{__app_name__}"
"""Application name used as the user configuration domain."""
APP_NAMESPACE = uuid5(NAMESPACE_DNS, __app_name__)
"""Stable UUID namespace derived from the application name."""
ENV_PREFIX = __app_name__.replace(".", "_").replace("-", "_").upper() + "_"
"""Environment-variable prefix used by :class:`ApplicationSettingsPydantic`."""
SETTINGS_KEY = ENV_PREFIX + "SETTINGS"
"""Context key under which embedding Typer apps provide runtime settings."""

SERVICE_ROOT_URL: str = "https://sde.evetech.net/"
"""Service root endpoint that lists available tenants."""
DEFAULT_TENANT: str = "tranquility"
"""The default tenant used by SdeClient."""
RELEASE_URL: str = f"{SERVICE_ROOT_URL}{DEFAULT_TENANT}/"
"""Release-list endpoint for the default tenant."""
LATEST = "latest"
"""Selector that resolves to the service's current release manifest."""
LATEST_RELEASE_URL: str = f"{RELEASE_URL}{LATEST}/"
"""Latest-manifest endpoint for the default tenant."""


@dataclass(slots=True)
class EveSDSettings:
    """Resolved runtime settings consumed by eve-sd components.

    The application and logging directories are initialized by
    :func:`get_settings`. Service endpoint fields are populated from this
    module's constants so clients and commands share one set of defaults.
    """

    application_directory: Path
    """The directory where the application stores its data and logs."""
    sde_database_file: Path
    """The path to the SDE database file."""
    logging_directory: Path
    """The directory where the application stores its log files."""
    sde_latest_release_manifest_url: str = LATEST_RELEASE_URL
    """The URL to fetch the latest SDE release manifest."""
    sde_service_root_url: str = SERVICE_ROOT_URL
    """The root URL for the SDE service."""
    sde_release_url: str = RELEASE_URL
    """The release URL for the default tenant."""


class ApplicationSettingsPydantic(BaseSettings):
    """Load the user data directory from environment and optional dotenv files.

    The only configurable field is ``application_directory``. Its environment
    name uses ``ENV_PREFIX``; values may also come from ``.env`` or ``.env.dev``
    in the current working directory. Endpoint URLs remain code defaults.
    """

    model_config = SettingsConfigDict(
        env_prefix=ENV_PREFIX,
        env_file=(".env", ".env.dev"),
        env_file_encoding="utf-8",
    )

    application_directory: Path = Path(get_app_dir(__app_name__))


def get_settings(
    application_directory: Path | None = None,
) -> EveSDSettings:
    """Resolve runtime settings and create their application directories.

    Args:
        application_directory: Optional application directory. If omitted,
            load it from ``ApplicationSettingsPydantic``.

    Returns:
        Runtime settings dataclass used by the application.

    Raises:
        ValueError: If the application directory exists but is not a directory.
        OSError: If the application or logging directory cannot be created.
    """
    if application_directory is None:
        # If the application directory is not provided, use the value from the Pydantic
        # settings model. This allows for environment variable overrides and .env file loading.
        application_directory = ApplicationSettingsPydantic().application_directory
    application_directory = application_directory.expanduser().resolve()
    if application_directory.exists() and not application_directory.is_dir():
        raise ValueError(
            f"Application directory '{application_directory}' exists but is not a directory."
        )
    settings = _initialize_settings(application_directory)
    return settings


def _initialize_settings(application_directory: Path) -> EveSDSettings:
    """Build runtime settings and ensure the data and log directories exist.

    Endpoint URLs come from this module's constants; callers should not
    duplicate their defaults in CLI or client code.
    """
    settings = EveSDSettings(
        application_directory=application_directory,
        sde_database_file=application_directory / "sde_db.sqlite",
        logging_directory=application_directory / "logs",
        sde_service_root_url=SERVICE_ROOT_URL,
        sde_release_url=RELEASE_URL,
        sde_latest_release_manifest_url=LATEST_RELEASE_URL,
    )
    # Ensure that the application directories exist.
    settings.application_directory.mkdir(parents=True, exist_ok=True)
    settings.logging_directory.mkdir(parents=True, exist_ok=True)
    return settings
