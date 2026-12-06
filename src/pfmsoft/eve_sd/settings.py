"""Application settings for eve-sd.

This module defines two settings models:
- ``EveSDSettingsPydantic`` for loading values from environment variables
    and optional ``.env`` files.
- ``EveSDSettings`` as the runtime dataclass used by the app.
"""

from dataclasses import dataclass
from pathlib import Path
from uuid import NAMESPACE_DNS, uuid5

from pydantic_settings import BaseSettings, SettingsConfigDict
from typer import get_app_dir

from pfmsoft.eve_sd import __app_name__, __url__, __version__

# Typical application settings
USER_AGENT = f"{__app_name__}/{__version__} ({__url__})"
APP_DOMAIN = f"{__app_name__}"
APP_NAMESPACE = uuid5(NAMESPACE_DNS, __app_name__)
ENV_PREFIX = __app_name__.replace(".", "_").replace("-", "_").upper() + "_"
SETTINGS_KEY = ENV_PREFIX + "SETTINGS"

# Application settings for eve-sd.
SERVICE_ROOT_URL: str = "https://sde.evetech.net/"
"""Lists tenants, with the tenant url."""
DEFAULT_TENANT: str = "tranquility"
"""The default tenant used by SdeClient."""
RELEASE_URL: str = f"{SERVICE_ROOT_URL}{DEFAULT_TENANT}/"
"""Lists releases for the default tenant."""
LATEST = "latest"
"""The latest release identifier used in URLs."""
LATEST_RELEASE_URL: str = f"{RELEASE_URL}{LATEST}/"
"""Provides the latest manifest for the default tenant."""


@dataclass(slots=True)
class EveSDSettings:
    """Runtime settings consumed by eve-sd components."""

    application_directory: Path
    """The directory where the application stores its data and logs."""
    logging_directory: Path
    """The directory where the application stores its log files."""
    sde_latest_release_manifest_url: str = LATEST_RELEASE_URL
    """The URL to fetch the latest SDE release manifest."""
    sde_service_root_url: str = SERVICE_ROOT_URL
    """The root URL for the SDE service."""
    sde_release_url: str = RELEASE_URL
    """The release URL for the default tenant."""


class ApplicationSettingsPydantic(BaseSettings):
    """Settings for the application loaded from environment variables and optional `.env` files.

    Values are read from environment variables prefixed with the application name,
    altered to uppercase and with non-alphanumeric characters replaced by underscores.
    Values are also read from `.env` or `.env.dev` when present.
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
    """Build runtime settings from a Pydantic settings model or application directory.

    Args:
        application_directory (Path | None): Optional application directory path.
            If not provided, the default application directory is used.

    Returns:
        Runtime settings dataclass used by the application.

    Raises:
        ValueError: If the provided application directory exists but is not a directory.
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
    """Build default runtime settings.

    Also ensures that the application directories exist.
    """
    settings = EveSDSettings(
        application_directory=application_directory,
        logging_directory=application_directory / "logs",
        sde_service_root_url=SERVICE_ROOT_URL,
        sde_release_url=RELEASE_URL,
        sde_latest_release_manifest_url=LATEST_RELEASE_URL,
    )
    # Ensure that the application directories exist.
    settings.application_directory.mkdir(parents=True, exist_ok=True)
    settings.logging_directory.mkdir(parents=True, exist_ok=True)
    return settings
