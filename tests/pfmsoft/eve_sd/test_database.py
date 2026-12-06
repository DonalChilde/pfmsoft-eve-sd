"""Tests for the rewrite-era SQLite database format."""

import sqlite3
from pathlib import Path

import pytest

from pfmsoft.eve_sd.database import (
    DATABASE_VERSION,
    SdeDatabase,
    load_database_schema,
)
from pfmsoft.eve_sd.errors import (
    DatabaseFormatError,
    TenantMismatchError,
)


def test_load_database_schema_resource() -> None:
    """The database DDL is loaded from the installed package resource."""
    schema = load_database_schema()

    assert "CREATE TABLE releases" in schema
    assert "CREATE TABLE records_str" in schema


def test_create_and_open_database(tmp_path: Path) -> None:
    """A created database stores its tenant and expected schema version."""
    path = tmp_path / "sde.db"

    with SdeDatabase.create(path, tenant="tranquility") as database:
        assert database.tenant == "tranquility"

    with SdeDatabase.open(path) as database:
        assert database.tenant == "tranquility"
        assert database.connection.execute("PRAGMA user_version").fetchone() == (
            DATABASE_VERSION,
        )
        assert database.connection.execute("PRAGMA foreign_keys").fetchone() == (1,)


def test_create_makes_missing_parent_directories(tmp_path: Path) -> None:
    """Creating a database creates any missing parent directories."""
    path = tmp_path / "nested" / "database" / "sde.db"

    with SdeDatabase.create(path, tenant="tranquility") as database:
        assert database.path == path
    assert path.is_file()


def test_create_refuses_existing_path(tmp_path: Path) -> None:
    """Creation never replaces an existing path."""
    path = tmp_path / "existing.db"
    path.write_bytes(b"keep me")

    with pytest.raises(FileExistsError):
        SdeDatabase.create(path, tenant="tranquility")

    assert path.read_bytes() == b"keep me"


def test_open_rejects_tenant_mismatch(tmp_path: Path) -> None:
    """Opening for a different tenant fails explicitly."""
    path = tmp_path / "sde.db"
    database = SdeDatabase.create(path, tenant="tranquility")
    database.close()

    with pytest.raises(TenantMismatchError):
        SdeDatabase.open(path, tenant="singularity")


def test_open_rejects_unsupported_database_version(tmp_path: Path) -> None:
    """Opening an unknown database format raises a format error."""
    path = tmp_path / "unknown.db"
    with sqlite3.connect(path) as connection:
        connection.execute("PRAGMA user_version = 999")

    with pytest.raises(DatabaseFormatError):
        SdeDatabase.open(path)


def test_open_rejects_previous_rewrite_format(tmp_path: Path) -> None:
    """Databases created before the dataset hash removal must be rebuilt."""
    path = tmp_path / "previous.db"
    with sqlite3.connect(path) as connection:
        connection.execute("PRAGMA user_version = 1")

    with pytest.raises(DatabaseFormatError, match="Unsupported database format"):
        SdeDatabase.open(path)


def test_database_contains_rewrite_tables(tmp_path: Path) -> None:
    """The initial database format creates the core release tables."""
    path = tmp_path / "sde.db"

    with SdeDatabase.create(path, tenant="tranquility") as database:
        tables = {
            row[0]
            for row in database.connection.execute(
                "SELECT name FROM sqlite_master WHERE type = 'table'"
            )
        }

    assert {
        "database_settings",
        "dataset_content",
        "records_int",
        "records_str",
        "release_datasets",
        "releases",
        "schemas",
    } <= tables
