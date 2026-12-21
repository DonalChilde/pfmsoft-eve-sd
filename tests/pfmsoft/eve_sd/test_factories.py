"""Tests for settings-driven public construction factories."""

from pathlib import Path

import pytest

from pfmsoft import eve_sd
from pfmsoft.eve_sd import (
    DatabaseError,
    SdeDatabase,
    TenantMismatchError,
    create_sde_client,
    init_sde_database,
    open_sde_database,
)
from pfmsoft.eve_sd.settings import EveSDSettings


def test_factory_functions_are_exported_by_package_root() -> None:
    """Expose the settings factories through the documented public API."""
    assert "create_sde_client" in eve_sd.__all__
    assert "open_sde_database" in eve_sd.__all__
    assert "init_sde_database" in eve_sd.__all__


def make_settings(tmp_path: Path, *, tenant: str = "tranquility") -> EveSDSettings:
    """Create a resolved-style settings snapshot for factory tests."""
    application_directory = tmp_path / "application"
    return EveSDSettings(
        application_directory=application_directory,
        sde_database_file=application_directory / "managed.sqlite",
        logging_directory=application_directory / "logs",
        default_tenant=tenant,
        sde_service_root_url="https://example.test/sde/",
        sde_release_url=f"https://example.test/sde/{tenant}/",
        sde_latest_release_manifest_url=f"https://example.test/sde/{tenant}/latest/",
    )


def test_create_sde_client_uses_resolved_tenant_and_service_root(
    tmp_path: Path,
) -> None:
    """Configure the client without making a network request."""
    settings = make_settings(tmp_path, tenant="test tenant")

    client = create_sde_client(settings)

    assert client.tenant == "test tenant"
    assert client.service_root_url == "https://example.test/sde/"
    client.close()


def test_init_and_open_database_factories_use_managed_settings(
    tmp_path: Path,
) -> None:
    """Initialize and reopen one configured database with tenant validation."""
    settings = make_settings(tmp_path)

    with init_sde_database(settings) as database:
        assert database.path == settings.sde_database_file
        assert database.tenant == settings.default_tenant
        assert database.path.is_file()

    with open_sde_database(settings) as database:
        assert database.path == settings.sde_database_file
        assert database.tenant == settings.default_tenant


def test_open_database_factory_rejects_missing_database(tmp_path: Path) -> None:
    """Opening does not create a missing managed database."""
    settings = make_settings(tmp_path)

    with pytest.raises(DatabaseError, match="Database does not exist"):
        open_sde_database(settings)

    assert not settings.sde_database_file.exists()


def test_init_database_factory_refuses_existing_database(tmp_path: Path) -> None:
    """Initialization preserves existing bytes and uses no-clobber semantics."""
    settings = make_settings(tmp_path)
    settings.sde_database_file.parent.mkdir(parents=True)
    settings.sde_database_file.write_bytes(b"keep me")

    with pytest.raises(FileExistsError):
        init_sde_database(settings)

    assert settings.sde_database_file.read_bytes() == b"keep me"


def test_open_database_factory_rejects_tenant_mismatch(tmp_path: Path) -> None:
    """The configured tenant is passed through to direct open validation."""
    settings = make_settings(tmp_path)
    with SdeDatabase.init(
        settings.sde_database_file,
        tenant="singularity",
    ):
        pass

    with pytest.raises(TenantMismatchError):
        open_sde_database(settings)
