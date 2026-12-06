"""Versioned SQLite storage foundation for the rewrite-era eve-sd API."""

from __future__ import annotations

import sqlite3
from collections.abc import Callable
from importlib.resources import files
from pathlib import Path
from types import TracebackType
from typing import TYPE_CHECKING, Self

from pfmsoft.eve_sd.errors import (
    DatabaseError,
    DatabaseFormatError,
    TenantMismatchError,
)
from pfmsoft.eve_sd.models import (
    DatasetSummary,
    DownloadProgress,
    FreshnessReport,
    ImportSummary,
    ReleaseManifest,
    ReleaseSummary,
    RetainReleaseRangeResult,
    RollbackResult,
)

if TYPE_CHECKING:
    from pfmsoft.eve_sd.client import SdeClient

DATABASE_VERSION = 1

_SCHEMA_RESOURCE = "database_schema.sql"


def load_database_schema() -> str:
    """Load the packaged SQLite schema script as text."""
    return (
        files("pfmsoft.eve_sd").joinpath(_SCHEMA_RESOURCE).read_text(encoding="utf-8")
    )


class SdeDatabase:
    """A connection to one tenant's rewrite-format SDE database."""

    def __init__(self, path: Path, tenant: str, connection: sqlite3.Connection) -> None:
        """Bind the database path, tenant, and open SQLite connection."""
        self.path = path
        self.tenant = tenant
        self.connection = connection

    @classmethod
    def create(cls, path: Path, *, tenant: str) -> Self:
        """Create a new empty database using the current format.

        Args:
            path: Destination database path. Missing parent directories are
                created as needed.
            tenant: Tenant this database will contain.

        Returns:
            An open database connection.

        Raises:
            FileExistsError: If the destination already exists.
            ValueError: If tenant is empty.
            DatabaseError: If database initialization fails.
        """
        if not tenant:
            raise ValueError("tenant must be a non-empty string.")
        database_path = path.expanduser()
        connection: sqlite3.Connection | None = None
        created_file = False
        try:
            database_path.parent.mkdir(parents=True, exist_ok=True)
            with database_path.open("xb"):
                created_file = True
            connection = sqlite3.connect(database_path)
            _enable_foreign_keys(connection)
            with connection:
                connection.executescript(
                    f"BEGIN IMMEDIATE;\n{load_database_schema()}\n"
                    f"PRAGMA user_version = {DATABASE_VERSION};"
                )
                connection.execute(
                    """
                    INSERT INTO database_settings
                        (singleton, tenant, current_release_id)
                    VALUES (1, ?, NULL)
                    """,
                    (tenant,),
                )
            return cls(database_path, tenant, connection)
        except FileExistsError:
            raise
        except (OSError, sqlite3.Error) as error:
            if connection is not None:
                connection.close()
            if created_file:
                try:
                    database_path.unlink()
                except FileNotFoundError:
                    pass
            raise DatabaseError(
                f"Could not create database at {database_path}: {error}"
            ) from error

    @classmethod
    def open(cls, path: Path, *, tenant: str | None = None) -> Self:
        """Open an existing rewrite-format database.

        Args:
            path: Existing database path.
            tenant: Optional tenant expected in the database.

        Returns:
            An open database connection.

        Raises:
            DatabaseError: If the file cannot be opened as an eve-sd database.
            DatabaseFormatError: If the format version is unsupported or invalid.
            TenantMismatchError: If the requested tenant does not match.
        """
        database_path = path.expanduser()
        if not database_path.is_file():
            raise DatabaseError(f"Database does not exist: {database_path}")
        connection: sqlite3.Connection | None = None
        try:
            connection = sqlite3.connect(
                f"{database_path.resolve().as_uri()}?mode=rw",
                uri=True,
            )
            _enable_foreign_keys(connection)
            version = connection.execute("PRAGMA user_version").fetchone()[0]
            if version != DATABASE_VERSION:
                raise DatabaseFormatError(
                    f"Unsupported database format version {version}; "
                    f"expected {DATABASE_VERSION}."
                )
            settings = connection.execute(
                "SELECT tenant FROM database_settings WHERE singleton = 1"
            ).fetchone()
            if settings is None or not isinstance(settings[0], str):
                raise DatabaseFormatError(
                    "Database is missing its tenant settings row."
                )
            stored_tenant = settings[0]
            if tenant is not None and tenant != stored_tenant:
                raise TenantMismatchError(
                    f"Database tenant is {stored_tenant!r}, not {tenant!r}."
                )
            return cls(database_path, stored_tenant, connection)
        except DatabaseError:
            if connection is not None:
                connection.close()
            raise
        except (OSError, sqlite3.Error, IndexError, TypeError) as error:
            if connection is not None:
                connection.close()
            raise DatabaseFormatError(
                f"Could not read eve-sd database at {database_path}: {error}"
            ) from error

    def close(self) -> None:
        """Close the database connection."""
        self.connection.close()

    def import_release(self, directory: Path) -> ImportSummary:
        """Validate and atomically import a complete downloaded release.

        Args:
            directory: Directory containing the release manifest, JSONL files,
                and record schemas.

        Returns:
            Release ID and dataset changes relative to the previous current
            snapshot.

        Raises:
            ReleaseImportError: If the release is incomplete, invalid, or older
                than the active snapshot.
            UpstreamInconsistencyError: If a dataset version conflicts with
                content already stored in the database.
            IncompatibleSchemaError: If a schema change conflicts with indexes
                for reused dataset content.
            DatabaseError: If publishing the validated release fails.
        """
        from pfmsoft.eve_sd.importer import import_release

        return import_release(self, directory)

    def sync(
        self,
        client: SdeClient,
        *,
        progress: Callable[[DownloadProgress], None] | None = None,
    ) -> ImportSummary:
        """Incrementally synchronize the latest release for this database.

        Args:
            client: HTTP client configured for the database tenant.
            progress: Optional callback invoked after a downloaded asset
                completes.

        Returns:
            Release ID and dataset changes relative to the previous current
            snapshot.

        Raises:
            TenantMismatchError: If the client is configured for another tenant.
            RemoteError: If the release manifest or an asset cannot be fetched.
            ReleaseImportError: If downloaded or stored release content is
                invalid or older than the active snapshot.
            DatabaseError: If atomic publication fails.
        """
        from pfmsoft.eve_sd.sync import sync_database

        return sync_database(self, client, progress=progress)

    def freshness(self, client: SdeClient) -> FreshnessReport:
        """Compare the local current release with remote latest without syncing.

        Args:
            client: HTTP client configured for the database tenant.

        Returns:
            Local and remote release metadata with per-dataset changes. An
            empty database is identified by ``is_empty`` and has no local
            release ID or build number.

        Raises:
            TenantMismatchError: If the client is configured for another tenant.
            RemoteError: If the remote latest manifest cannot be retrieved.
            ManifestError: If the remote manifest is invalid.
            DatabaseError: If local release metadata cannot be read or verified.
        """
        from pfmsoft.eve_sd.freshness import compare_freshness

        return compare_freshness(self, client)

    def list_releases(self) -> list[ReleaseSummary]:
        """List retained releases newest first."""
        from pfmsoft.eve_sd.queries import list_releases

        return list_releases(self)

    def get_release(self, release: str | None = None) -> ReleaseManifest:
        """Get the current or a selected retained release manifest."""
        from pfmsoft.eve_sd.queries import get_release

        return get_release(self, release)

    def list_datasets(
        self,
        release: str | None = None,
    ) -> list[DatasetSummary]:
        """List datasets and index metadata for the current or selected release."""
        from pfmsoft.eve_sd.queries import list_datasets

        return list_datasets(self, release)

    def get_schema(
        self,
        dataset: str,
        *,
        release: str | None = None,
    ) -> dict[str, object]:
        """Return the full stored schema for a dataset."""
        from pfmsoft.eve_sd.queries import get_schema

        return get_schema(self, dataset, release=release)

    def count(
        self,
        dataset: str,
        *,
        release: str | None = None,
    ) -> int:
        """Count records in a dataset from the current or selected release."""
        from pfmsoft.eve_sd.queries import count

        return count(self, dataset, release=release)

    def get_record(
        self,
        dataset: str,
        key: int | str,
        *,
        release: str | None = None,
    ) -> dict[str, object] | None:
        """Get one typed-key record, or ``None`` if that key is absent."""
        from pfmsoft.eve_sd.queries import get_record

        return get_record(self, dataset, key, release=release)

    def get_records(
        self,
        dataset: str,
        *,
        release: str | None = None,
        limit: int = 100,
        offset: int = 0,
    ) -> list[tuple[int | str, dict[str, object]]]:
        """Get an ordered page of records from a selected dataset snapshot."""
        from pfmsoft.eve_sd.queries import get_records

        return get_records(
            self,
            dataset,
            release=release,
            limit=limit,
            offset=offset,
        )

    def rollback(self, *, release: str) -> RollbackResult:
        """Atomically activate an intact earlier retained release."""
        from pfmsoft.eve_sd.rollback import rollback_database

        return rollback_database(self, release=release)

    def retain_release_range(
        self,
        *,
        current: str,
        oldest: str,
        dry_run: bool = True,
    ) -> RetainReleaseRangeResult:
        """Set the current release and retain the inclusive release range.

        Releases outside ``oldest`` through ``current`` and their unreferenced
        data are removed when ``dry_run`` is false.
        """
        from pfmsoft.eve_sd.history import retain_release_range

        return retain_release_range(
            self,
            current=current,
            oldest=oldest,
            dry_run=dry_run,
        )

    def __enter__(self) -> Self:
        """Return this open database as a context manager."""
        return self

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc_value: BaseException | None,
        traceback: TracebackType | None,
    ) -> None:
        """Close the database connection when leaving a context."""
        self.close()


def _enable_foreign_keys(connection: sqlite3.Connection) -> None:
    """Enable SQLite foreign-key enforcement for this connection."""
    connection.execute("PRAGMA foreign_keys = ON")
