"""Tests for application settings and user configuration."""

from importlib.resources import files
from pathlib import Path

import pytest

from pfmsoft.eve_sd import __app_name__, __url__, __version__
from pfmsoft.eve_sd import settings as settings_module
from pfmsoft.eve_sd.settings import (
    ENV_PREFIX,
    EVE_SD_HOST_IDENTITY,
    USER_AGENT,
    SettingsError,
    get_settings,
    initialize_settings,
    reset_settings_config,
)


def test_user_agent_uses_application_host_identity() -> None:
    """Build the project User-Agent from its settings-owned identity."""
    assert EVE_SD_HOST_IDENTITY == {
        "product_name": __app_name__,
        "version": __version__,
        "contact": __url__,
    }
    assert USER_AGENT == f"{__app_name__}/{__version__} ({__url__})"


def test_get_settings_uses_packaged_defaults_without_creating_files(
    tmp_path: Path,
) -> None:
    """Inspect packaged defaults without mutating the selected directory."""
    application_directory = tmp_path / "application"

    settings = get_settings(application_directory)

    assert settings.application_directory == application_directory.resolve()
    assert settings.sde_database_file == (
        application_directory.resolve() / "sde_db.sqlite"
    )
    assert settings.logging_directory == application_directory.resolve() / "logs"
    assert settings.default_tenant == "tranquility"
    assert settings.log_level == "INFO"
    assert not application_directory.exists()


def test_initialize_settings_creates_commented_config_and_directories(
    tmp_path: Path,
) -> None:
    """Initialize files from the exact packaged UTF-8 resource text."""
    application_directory = tmp_path / "nested" / "application"
    inspected = get_settings(application_directory)

    initialized = initialize_settings(inspected)

    expected = (
        files("pfmsoft.eve_sd")
        .joinpath("default_config.toml")
        .read_text(encoding="utf-8")
    )
    assert initialized == inspected
    assert (application_directory / "config.toml").read_text(
        encoding="utf-8"
    ) == expected
    assert application_directory.is_dir()
    assert initialized.logging_directory.is_dir()


def test_initialize_settings_reloads_existing_config(tmp_path: Path) -> None:
    """Return authoritative values if config changes after inspection."""
    inspected = get_settings(tmp_path)
    config_content = (
        '# User setting.\ndefault_tenant = "singularity"\nlog_level = "DEBUG"\n'
    )
    (tmp_path / "config.toml").write_text(config_content, encoding="utf-8")

    initialized = initialize_settings(inspected)

    assert initialized.default_tenant == "singularity"
    assert initialized.log_level == "DEBUG"
    assert (tmp_path / "config.toml").read_text(encoding="utf-8") == config_content
    assert initialized.logging_directory.is_dir()


def test_get_settings_preserves_existing_config(tmp_path: Path) -> None:
    """Validation does not rewrite a user's TOML or comments."""
    config_content = (
        '# Keep this comment.\ndefault_tenant = "test"\nlog_level = "WARNING"\n'
    )
    config_path = tmp_path / "config.toml"
    config_path.write_text(config_content, encoding="utf-8")

    settings = get_settings(tmp_path)

    assert settings.default_tenant == "test"
    assert settings.log_level == "WARNING"
    assert config_path.read_text(encoding="utf-8") == config_content


def test_get_settings_derives_service_urls_for_configured_tenant(
    tmp_path: Path,
) -> None:
    """Resolve tenant-derived service URLs from the loaded configuration."""
    (tmp_path / "config.toml").write_text(
        'default_tenant = "test tenant"\nlog_level = "INFO"\n',
        encoding="utf-8",
    )

    settings = get_settings(tmp_path)

    assert settings.default_tenant == "test tenant"
    assert settings.sde_release_url == "https://sde.evetech.net/test%20tenant/"
    assert settings.sde_latest_release_manifest_url == (
        "https://sde.evetech.net/test%20tenant/latest/"
    )


def test_get_settings_loads_application_directory_from_dotenv(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Use only the application-directory value from dotenv."""
    application_directory = tmp_path / "from-dotenv"
    monkeypatch.chdir(tmp_path)
    monkeypatch.delenv(f"{ENV_PREFIX}APPLICATION_DIRECTORY", raising=False)
    (tmp_path / ".env").write_text(
        f'{ENV_PREFIX}APPLICATION_DIRECTORY = "{application_directory}"\n'
        f'{ENV_PREFIX}LOG_LEVEL = "DEBUG"\n',
        encoding="utf-8",
    )

    settings = get_settings()

    assert settings.application_directory == application_directory.resolve()
    assert settings.log_level == "INFO"


def test_environment_application_directory_overrides_dotenv(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Prefer the process environment over both dotenv files."""
    dotenv_directory = tmp_path / "dotenv"
    environment_directory = tmp_path / "environment"
    monkeypatch.chdir(tmp_path)
    (tmp_path / ".env").write_text(
        f'{ENV_PREFIX}APPLICATION_DIRECTORY = "{dotenv_directory}"\n',
        encoding="utf-8",
    )
    (tmp_path / ".env.dev").write_text(
        f'{ENV_PREFIX}APPLICATION_DIRECTORY = "{tmp_path / "dev"}"\n',
        encoding="utf-8",
    )
    monkeypatch.setenv(f"{ENV_PREFIX}APPLICATION_DIRECTORY", str(environment_directory))

    settings = get_settings()

    assert settings.application_directory == environment_directory.resolve()


def test_dotenv_dev_overrides_dotenv_application_directory(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Merge dotenv files in the established template order."""
    monkeypatch.chdir(tmp_path)
    (tmp_path / ".env").write_text(
        f'{ENV_PREFIX}APPLICATION_DIRECTORY = "{tmp_path / "env"}"\n',
        encoding="utf-8",
    )
    (tmp_path / ".env.dev").write_text(
        f'{ENV_PREFIX}APPLICATION_DIRECTORY = "{tmp_path / "dev"}"\n',
        encoding="utf-8",
    )

    assert get_settings().application_directory == (tmp_path / "dev").resolve()


def test_explicit_application_directory_overrides_environment(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Prefer the runtime directory over its environment equivalent."""
    environment_directory = tmp_path / "environment"
    explicit_directory = tmp_path / "explicit"
    monkeypatch.setenv(f"{ENV_PREFIX}APPLICATION_DIRECTORY", str(environment_directory))

    settings = get_settings(explicit_directory)

    assert settings.application_directory == explicit_directory.resolve()


@pytest.mark.parametrize(
    "content, error_text",
    [
        ('default_tenant = "test"\nlog_level = "TRACE"\n', "Invalid configuration"),
        ('default_tenant = "test"\nlog_leevl = "DEBUG"\n', "Invalid configuration"),
        ('default_tenant = 3\nlog_level = "INFO"\n', "Invalid configuration"),
        ('default_tenant = "   "\nlog_level = "INFO"\n', "Invalid configuration"),
        ('log_level = "INFO\n', "Unable to parse configuration"),
    ],
)
def test_get_settings_rejects_invalid_config(
    tmp_path: Path, content: str, error_text: str
) -> None:
    """Report invalid TOML without replacing the user's file."""
    config_path = tmp_path / "config.toml"
    config_path.write_text(content, encoding="utf-8")

    with pytest.raises(SettingsError, match=error_text):
        get_settings(tmp_path)

    assert config_path.read_text(encoding="utf-8") == content


def test_invalid_packaged_default_fails_without_creating_files(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Reject an invalid packaged resource before filesystem initialization."""
    resource = tmp_path / "resources"
    resource.mkdir()
    (resource / "default_config.toml").write_text(
        'default_tenant = "test"\nlog_level = "TRACE"\n',
        encoding="utf-8",
    )
    monkeypatch.setattr(settings_module, "files", lambda _package: resource)
    application_directory = tmp_path / "application"

    with pytest.raises(SettingsError, match="default configuration"):
        get_settings(application_directory)

    assert not application_directory.exists()


def test_missing_packaged_default_reports_error(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Report a missing package resource instead of fabricating defaults."""
    monkeypatch.setattr(settings_module, "files", lambda _package: tmp_path)

    with pytest.raises(SettingsError, match="default configuration"):
        get_settings(tmp_path / "application")


def test_reset_settings_config_backs_up_and_replaces_existing_file(
    tmp_path: Path,
) -> None:
    """Reset invalid config using the packaged text and preserve a backup."""
    (tmp_path / "config.toml").write_text("invalid = [", encoding="utf-8")

    backup = reset_settings_config(tmp_path)

    assert backup is not None
    assert backup.read_text(encoding="utf-8") == "invalid = ["
    assert (tmp_path / "config.toml").read_text(encoding="utf-8") == (
        files("pfmsoft.eve_sd")
        .joinpath("default_config.toml")
        .read_text(encoding="utf-8")
    )


def test_reset_settings_config_creates_missing_directory_and_file(
    tmp_path: Path,
) -> None:
    """Reset can recover from a selected directory that does not exist."""
    application_directory = tmp_path / "missing"

    backup = reset_settings_config(application_directory)

    assert backup is None
    assert (application_directory / "config.toml").is_file()
