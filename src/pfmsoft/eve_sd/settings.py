"""Application settings and user configuration."""

import os
import tomllib
from dataclasses import dataclass
from importlib.resources import files
from pathlib import Path
from typing import Any, Literal
from urllib.parse import quote
from uuid import NAMESPACE_DNS, uuid5

import msgspec
from dotenv import dotenv_values
from typer import get_app_dir

from pfmsoft.eve_sd import __app_name__, __url__, __version__
from pfmsoft.eve_sd.snippets.toml_config import (
    initialize_config,
    load_config,
    reset_config,
)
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
"""Environment-variable prefix for the application-directory bootstrap."""
SETTINGS_KEY = ENV_PREFIX + "SETTINGS"
"""Context key under which embedding Typer apps provide runtime settings."""
APPLICATION_DIRECTORY_ENV = ENV_PREFIX + "APPLICATION_DIRECTORY"
"""Environment variable selecting the application directory."""
CONFIG_FILENAME = "config.toml"
"""User configuration filename within the application directory."""
DEFAULT_CONFIG_RESOURCE = "default_config.toml"
"""Packaged UTF-8 resource used to initialize user configuration."""

SERVICE_ROOT_URL: str = "https://sde.evetech.net/"
"""Service root endpoint that lists available tenants."""
DEFAULT_TENANT: str = "tranquility"
"""The fallback tenant used by direct Python calls."""
RELEASE_URL: str = f"{SERVICE_ROOT_URL}{DEFAULT_TENANT}/"
"""Release-list endpoint for the default tenant."""
LATEST = "latest"
"""Selector that resolves to the service's current release manifest."""
LATEST_RELEASE_URL: str = f"{RELEASE_URL}{LATEST}/"
"""Latest-manifest endpoint for the default tenant."""

type LogLevel = Literal["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"]


class SettingsError(ValueError):
    """Report invalid or inaccessible application configuration."""


class ApplicationConfig(
    msgspec.Struct,
    frozen=True,
    kw_only=True,
    forbid_unknown_fields=True,
):
    """User-editable application configuration loaded from ``config.toml``."""

    default_tenant: str = DEFAULT_TENANT
    log_level: LogLevel = "INFO"


@dataclass(slots=True)
class EveSDSettings:
    """Resolved runtime settings consumed by eve-sd components."""

    application_directory: Path
    """The directory where the application stores its data and configuration."""
    sde_database_file: Path
    """The path to the SDE database file."""
    logging_directory: Path
    """The directory where the application stores its log files."""
    default_tenant: str = DEFAULT_TENANT
    """Default tenant for CLI commands that omit ``--tenant``."""
    log_level: LogLevel = "INFO"
    """Root logging level for standalone application logging."""
    sde_latest_release_manifest_url: str = LATEST_RELEASE_URL
    """The URL to fetch the latest SDE release manifest."""
    sde_service_root_url: str = SERVICE_ROOT_URL
    """The root URL for the SDE service."""
    sde_release_url: str = RELEASE_URL
    """The release URL for the default tenant."""


def get_settings(
    application_directory: Path | None = None,
) -> EveSDSettings:
    """Resolve and validate settings without modifying the filesystem.

    Args:
        application_directory: Optional explicit application directory. This
            takes precedence over dotenv and process environment values.

    Returns:
        Validated runtime settings.

    Raises:
        SettingsError: If the application directory or configuration cannot
            be read, parsed, or validated.
    """
    selected_directory = (
        application_directory
        if application_directory is not None
        else _get_application_directory()
    )
    resolved_directory = _resolve_application_directory(selected_directory)
    config = _load_application_config(resolved_directory / CONFIG_FILENAME)
    return _create_runtime_settings(resolved_directory, config)


def initialize_settings(settings: EveSDSettings) -> EveSDSettings:
    """Create application resources and return reloaded runtime settings.

    Args:
        settings: Settings previously resolved by :func:`get_settings`.

    Returns:
        Validated runtime settings reloaded after filesystem initialization.

    Raises:
        SettingsError: If required directories or configuration cannot be
            created or reloaded.
    """
    try:
        settings.application_directory.mkdir(parents=True, exist_ok=True)
    except OSError as error:
        raise SettingsError(
            f"Unable to create application directory "
            f"'{settings.application_directory}': {error}"
        ) from error

    config_path = settings.application_directory / CONFIG_FILENAME
    if not config_path.exists():
        default_content, _ = _load_default_config()
        try:
            initialize_config(config_path, default_content)
        except OSError as error:
            raise SettingsError(
                f"Unable to initialize configuration file '{config_path}': {error}"
            ) from error

    initialized_settings = get_settings(settings.application_directory)
    try:
        initialized_settings.logging_directory.mkdir(parents=True, exist_ok=True)
    except OSError as error:
        raise SettingsError(
            f"Unable to create logging directory "
            f"'{initialized_settings.logging_directory}': {error}"
        ) from error
    return initialized_settings


def reset_settings_config(
    application_directory: Path | None = None,
) -> Path | None:
    """Reset configuration to the packaged template, preserving a backup.

    Args:
        application_directory: Optional explicit application directory.

    Returns:
        The created backup path, or ``None`` when no config existed.

    Raises:
        SettingsError: If the application directory, packaged template, or
            reset operation cannot be prepared or completed.
    """
    selected_directory = (
        application_directory
        if application_directory is not None
        else _get_application_directory()
    )
    resolved_directory = _resolve_application_directory(selected_directory)
    default_content, _ = _load_default_config()
    try:
        resolved_directory.mkdir(parents=True, exist_ok=True)
        return reset_config(
            resolved_directory / CONFIG_FILENAME,
            default_content,
        )
    except OSError as error:
        raise SettingsError(
            f"Unable to reset configuration in '{resolved_directory}': {error}"
        ) from error


def _get_application_directory() -> Path:
    """Resolve the application directory from environment or dotenv files."""
    environment_value = os.environ.get(APPLICATION_DIRECTORY_ENV)
    if environment_value is not None:
        return Path(environment_value)

    dotenv_configuration: dict[str, str | None] = {}
    for dotenv_path in (Path(".env"), Path(".env.dev")):
        if dotenv_path.is_file():
            dotenv_configuration.update(
                dotenv_values(dotenv_path=dotenv_path, encoding="utf-8")
            )

    dotenv_value = dotenv_configuration.get(APPLICATION_DIRECTORY_ENV)
    if dotenv_value is not None:
        return Path(dotenv_value)
    return Path(get_app_dir(__app_name__))


def _resolve_application_directory(application_directory: Path) -> Path:
    """Resolve the selected directory and validate an existing path."""
    resolved_directory = application_directory.expanduser().resolve()
    if resolved_directory.exists() and not resolved_directory.is_dir():
        raise SettingsError(
            f"Application directory '{resolved_directory}' exists but is not a "
            "directory."
        )
    return resolved_directory


def _load_application_config(config_path: Path) -> ApplicationConfig:
    """Load existing TOML configuration or the validated packaged default."""
    if not config_path.exists():
        _, config = _load_default_config()
        return config

    try:
        return load_config(config_path, _validate_config)
    except tomllib.TOMLDecodeError as error:
        raise SettingsError(
            f"Unable to parse configuration file '{config_path}': {error}"
        ) from error
    except msgspec.ValidationError as error:
        raise SettingsError(
            f"Invalid configuration in '{config_path}': {error}"
        ) from error
    except OSError as error:
        raise SettingsError(
            f"Unable to read configuration file '{config_path}': {error}"
        ) from error


def _load_default_config() -> tuple[str, ApplicationConfig]:
    """Read and validate the packaged default configuration."""
    try:
        content = (
            files("pfmsoft.eve_sd")
            .joinpath(DEFAULT_CONFIG_RESOURCE)
            .read_text(encoding="utf-8")
        )
        return content, _validate_config(tomllib.loads(content))
    except (
        OSError,
        UnicodeError,
        tomllib.TOMLDecodeError,
        msgspec.ValidationError,
    ) as error:
        raise SettingsError(
            f"Unable to load default configuration '{DEFAULT_CONFIG_RESOURCE}': {error}"
        ) from error


def _validate_config(raw_config: dict[str, Any]) -> ApplicationConfig:
    """Validate parsed TOML data against the application schema."""
    config = msgspec.convert(raw_config, type=ApplicationConfig, strict=True)
    if not config.default_tenant.strip():
        raise msgspec.ValidationError("default_tenant must be a non-blank string")
    return config


def _create_runtime_settings(
    application_directory: Path, config: ApplicationConfig
) -> EveSDSettings:
    """Build runtime settings from a validated directory and config."""
    release_url = f"{SERVICE_ROOT_URL}{quote(config.default_tenant, safe='')}/"
    return EveSDSettings(
        application_directory=application_directory,
        sde_database_file=application_directory / "sde_db.sqlite",
        logging_directory=application_directory / "logs",
        default_tenant=config.default_tenant,
        log_level=config.log_level,
        sde_service_root_url=SERVICE_ROOT_URL,
        sde_release_url=release_url,
        sde_latest_release_manifest_url=f"{release_url}{LATEST}/",
    )
