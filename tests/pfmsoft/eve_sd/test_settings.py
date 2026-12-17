"""Tests for application defaults and runtime settings."""

from pathlib import Path

from pfmsoft.eve_sd import __app_name__, __url__, __version__
from pfmsoft.eve_sd.settings import EVE_SD_HOST_IDENTITY, USER_AGENT, get_settings


def test_user_agent_uses_application_host_identity() -> None:
    """Build the project User-Agent from its settings-owned identity."""
    assert EVE_SD_HOST_IDENTITY == {
        "product_name": __app_name__,
        "version": __version__,
        "contact": __url__,
    }
    assert USER_AGENT == f"{__app_name__}/{__version__} ({__url__})"


def test_get_settings_resolves_managed_database_and_directories(
    tmp_path: Path,
) -> None:
    """Runtime settings place the managed database in the application directory."""
    application_directory = tmp_path / "nested" / "application"

    settings = get_settings(application_directory)

    assert settings.application_directory == application_directory.resolve()
    assert settings.sde_database_file == (
        application_directory.resolve() / "sde_db.sqlite"
    )
    assert settings.logging_directory == application_directory.resolve() / "logs"
    assert application_directory.is_dir()
    assert settings.logging_directory.is_dir()
