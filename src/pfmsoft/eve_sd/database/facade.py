"""Versioned SQLite storage for tenant-bound SDE release snapshots.

Each database stores one tenant and keeps release manifests, per-release
dataset membership, content-addressed schemas, and deduplicated dataset
records separately. :class:`SdeDatabase` is the public connection facade;
operations that publish or prune snapshots use transactions so readers do not
observe partially applied releases.
"""

import os
import sqlite3
from collections.abc import Callable
from importlib.resources import files
from pathlib import Path
from tempfile import TemporaryDirectory
from types import TracebackType
from typing import Self, overload

from pfmsoft.eve_sd import model_generation
from pfmsoft.eve_sd.client import SdeClient
from pfmsoft.eve_sd.database import (
    freshness,
    history,
    importer,
    queries,
    rollback,
    sync,
)
from pfmsoft.eve_sd.errors import (
    DatabaseError,
    DatabaseFormatError,
    ReleaseIntegrityError,
    TenantMismatchError,
)
from pfmsoft.eve_sd.localization import (
    LocalizationError,
    LocalizationPlan,
    LocalizedLanguage,
    normalize_localized_language,
    prepare_localization,
)
from pfmsoft.eve_sd.model_generation import (
    ModelExerciseOptions,
    ModelFormat,
    ModelGenerationResult,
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
from pfmsoft.eve_sd.storage import local_release

DATABASE_VERSION = 2
"""SQLite ``user_version`` required by this database implementation."""

_SCHEMA_RESOURCE = "database_schema.sql"


def load_database_schema() -> str:
    """Load the packaged SQLite schema script as UTF-8 text.

    Returns:
        The SQL source used to initialize a new database.
    """
    return (
        files("pfmsoft.eve_sd.database")
        .joinpath(_SCHEMA_RESOURCE)
        .read_text(encoding="utf-8")
    )


class SdeDatabase:
    """An open connection to one tenant's rewrite-format SDE database.

    Use :meth:`init` for an empty database, :meth:`create` for a seeded one,
    or :meth:`open` for an existing
    one. The connection is not opened implicitly by other methods; callers
    should use the object as a context manager or call :meth:`close`.
    """

    def __init__(self, path: Path, tenant: str, connection: sqlite3.Connection) -> None:
        """Bind an already initialized connection to its path and tenant."""
        self.path = path
        self.tenant = tenant
        self.connection = connection

    @classmethod
    def init(cls, path: Path, *, tenant: str) -> Self:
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
    def create(
        cls,
        path: Path,
        *,
        tenant: str,
        source: Path | SdeClient,
        progress: Callable[[DownloadProgress], None] | None = None,
    ) -> Self:
        """Create and seed a database without exposing an incomplete destination.

        Args:
            path: Destination database path.
            tenant: Tenant associated with the database.
            source: Complete release directory or caller-owned tenant client.
            progress: Optional callback for online asset downloads.

        Returns:
            An open database connection to the published destination.
        """
        destination = path.expanduser().absolute()
        if destination.exists() or destination.is_symlink():
            raise FileExistsError(f"Database already exists: {destination}")
        destination.parent.mkdir(parents=True, exist_ok=True)
        with TemporaryDirectory(
            prefix=f".{destination.name}.", dir=destination.parent
        ) as tmp:
            staged = Path(tmp) / destination.name
            with cls.init(staged, tenant=tenant) as database:
                database.sync(source, progress=progress)
                try:
                    database.connection.execute("PRAGMA wal_checkpoint(TRUNCATE)")
                except sqlite3.Error as error:
                    raise DatabaseError(
                        "Could not checkpoint staged database."
                    ) from error
            os.link(staged, destination)
            try:
                return cls.open(destination, tenant=tenant)
            except DatabaseError, OSError:
                if os.path.samestat(staged.stat(), destination.stat()):
                    destination.unlink()
                raise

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

    def sync(
        self,
        source: Path | SdeClient,
        *,
        progress: Callable[[DownloadProgress], None] | None = None,
    ) -> ImportSummary:
        """Synchronize from a complete local release or a client's remote latest.

        If content selected for reuse is removed during sync, the operation
        fails without publishing the release. Retry to download the missing data.
        Local sources must contain all assets; their tenant cannot be verified.
        Existing dataset versions are reused without checking incoming records.

        Args:
            source: Complete downloaded release directory or tenant-bound client.
            progress: Optional callback invoked after a downloaded asset
                completes.

        Returns:
            Release ID and dataset changes relative to the previous current
            snapshot.

        Raises:
            TenantMismatchError: If the client is configured for another tenant.
            RemoteError: If the release manifest or an asset cannot be fetched.
            ManifestError: If the remote release manifest is malformed or incomplete.
            ReleaseImportError: If downloaded or stored release content is
                invalid or older than the active snapshot.
            DatabaseError: If atomic publication fails.
        """
        match source:
            case Path():
                local_release(source, complete=True)
                return importer.import_sync_release(self, source, complete=True)
            case SdeClient():
                return sync.sync_database(self, source, progress=progress)
            case _:
                raise TypeError("source must be a Path or SdeClient.")

    def freshness(self, source: Path | SdeClient) -> FreshnessReport:
        """Compare the local current release with a target without syncing.

        Args:
            source: Local release directory or client for the database tenant.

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
        return freshness.compare_freshness(self, source)

    def list_releases(self) -> list[ReleaseSummary]:
        """List retained releases newest first.

        The sort uses normalized release date, then release ID as a stable
        tie-breaker. The active release is marked in each summary.

        Returns:
            One summary per retained release.

        Raises:
            DatabaseError: If release metadata cannot be read.
            ReleaseIntegrityError: If the active release pointer is corrupt.
        """
        return queries.list_releases(self)

    def get_release(self, release: str | None = None) -> ReleaseManifest:
        """Get the current or a selected retained release manifest.

        ``None`` selects the database's current release. The returned
        ``raw`` mapping preserves fields unknown to this version of eve-sd.

        Args:
            release: Retained release ID, or ``None`` for current.

        Returns:
            Parsed manifest and its complete original JSON object.

        Raises:
            ValueError: If ``localized`` is not a supported language code.
            ReleaseNotFoundError: If no current release exists or the selected
                release is not retained.
            ReleaseIntegrityError: If stored manifest data is corrupt.
        """
        return queries.get_release(self, release)

    def list_datasets(
        self,
        release: str | None = None,
    ) -> list[DatasetSummary]:
        """List datasets and index metadata for a release snapshot.

        ``None`` selects the current release. The summaries include the
        record-key type, indexed record count, and schema hash; they do not
        materialize the records themselves.

        Args:
            release: Retained release ID, or ``None`` for current.

        Returns:
            Dataset summaries sorted by dataset name.

        Raises:
            ReleaseNotFoundError: If no current release exists or the selected
                release is not retained.
            ReleaseIntegrityError: If stored dataset or schema metadata is
                corrupt.
        """
        return queries.list_datasets(self, release)

    def get_schema(
        self,
        dataset: str,
        *,
        release: str | None = None,
    ) -> dict[str, object]:
        """Return the full stored JSON schema for a dataset.

        This returns the upstream schema object, not just the key and
        ``published`` declarations used by the local index.

        Args:
            dataset: Dataset name.
            release: Retained release ID, or ``None`` for current.

        Returns:
            The full decoded JSON Schema object.

        Raises:
            ReleaseNotFoundError: If no current release exists or the selected
                release is not retained.
            DatasetNotFoundError: If the dataset is absent from the snapshot.
            ReleaseIntegrityError: If stored schema bytes or metadata are
                corrupt.
        """
        return queries.get_schema(self, dataset, release=release)

    def generate_models(
        self,
        *,
        output: Path,
        formats: tuple[ModelFormat, ...],
        datasets: tuple[str, ...] | None = None,
        release: str | None = None,
        overwrite: bool = False,
        exercise: ModelExerciseOptions | None = None,
        localized: bool = False,
    ) -> ModelGenerationResult:
        """Generate model packages for the selected retained release.

        Args:
            output: Directory in which format-specific packages are written.
            formats: One or more explicitly selected model formats.
            datasets: Dataset names, or ``None`` for every dataset.
            release: Retained release ID, or ``None`` for current.
            overwrite: Whether to replace existing generated target files.
            exercise: Optional full-dataset timing and verification settings.
            localized: Generate ``_localized`` packages that match the records
                returned by localized reads, for any language.

        Returns:
            The resolved release, formats, generated paths, and optional exercise report.

        Raises:
            ValueError: If generation inputs are invalid or exercising cannot safely start.
            TypeError: If ``localized`` is not a bool.
            FileExistsError: If a target already exists and overwrite is false,
                or a generated package directory is a symbolic link.
            OSError: If the output cannot be written.
            DatabaseError: If the selected release or its schemas cannot be read.
            ModelExerciseError: If exercising fails; includes files and report.
            RuntimeError: If the exercise worker fails unexpectedly.
        """
        if exercise is not None and self.connection.in_transaction:
            raise ValueError("Cannot exercise models during an active transaction.")
        return model_generation.generate_models(
            self,
            output=output,
            formats=formats,
            datasets=datasets,
            release=release,
            overwrite=overwrite,
            exercise=exercise,
            localized=localized,
        )

    def count(
        self,
        dataset: str,
        *,
        release: str | None = None,
    ) -> int:
        """Count records in a dataset from the current or selected release.

        ``None`` selects the current release. SQLite counts the matching
        stored records without decoding them.

        Args:
            dataset: Dataset name.
            release: Retained release ID, or ``None`` for current.

        Returns:
            Number of records in the dataset.

        Raises:
            ReleaseNotFoundError: If no current release exists or the selected
                release is not retained.
            DatasetNotFoundError: If the dataset is absent from the snapshot.
            ReleaseIntegrityError: If stored dataset metadata is corrupt.
        """
        return queries.count(self, dataset, release=release)

    def _prepare_localization_plan(
        self,
        dataset: str,
        release_id: str,
        language: LocalizedLanguage,
    ) -> LocalizationPlan:
        try:
            schema = queries.get_schema(self, dataset, release=release_id)
            return prepare_localization(schema, language)
        except LocalizationError as error:
            raise ReleaseIntegrityError(
                f"Could not prepare localized reads for dataset {dataset!r} "
                f"in release {release_id!r}: {error}"
            ) from error

    @staticmethod
    def _apply_localization(
        plan: LocalizationPlan,
        record: dict[str, object],
        *,
        release_id: str,
        dataset: str,
        record_key: int | str,
    ) -> dict[str, object]:
        try:
            return plan.apply(
                record,
                release_id=release_id,
                dataset=dataset,
                record_key=record_key,
            )
        except LocalizationError as error:
            raise ReleaseIntegrityError(str(error)) from error

    @overload
    def get_record(
        self,
        dataset: str,
        key: int | str,
        *,
        release: str | None = None,
        localized: str | LocalizedLanguage | None = None,
        converter: None = None,
    ) -> dict[str, object] | None: ...

    @overload
    def get_record[T](
        self,
        dataset: str,
        key: int | str,
        *,
        release: str | None = None,
        localized: str | LocalizedLanguage | None = None,
        converter: Callable[[dict[str, object]], T],
    ) -> T | None: ...

    @overload
    def get_record[T](
        self,
        dataset: str,
        key: int | str,
        *,
        release: str | None = None,
        localized: str | LocalizedLanguage | None = None,
        converter: Callable[[dict[str, object]], T] | None,
    ) -> dict[str, object] | T | None: ...

    def get_record[T](
        self,
        dataset: str,
        key: int | str,
        *,
        release: str | None = None,
        localized: str | LocalizedLanguage | None = None,
        converter: Callable[[dict[str, object]], T] | None = None,
    ) -> dict[str, object] | T | None:
        """Get one record using the dataset's declared key type.

        ``None`` selects the current release. A missing key returns ``None``;
        a key whose Python type does not match the dataset schema or whose
        integer value is outside SQLite's signed 64-bit range raises
        :class:`InvalidRecordKeyError`.

        Args:
            dataset: Dataset name.
            key: Integer or string key matching the dataset's declared type.
            release: Retained release ID, or ``None`` for current.
            localized: Optional language code. Matching fields use that
                translation, then English; a missing value becomes ``None``
                for optional fields or ``"NotAvailable"`` for required fields.
            converter: Optional callable applied to a found decoded record,
                after localization when requested. Exceptions from the
                callable propagate to the caller.

        Returns:
            The decoded or converted record, or ``None`` when the key is absent.

        Raises:
            ReleaseNotFoundError: If no current release exists or the selected
                release is not retained.
            DatasetNotFoundError: If the dataset is absent from the snapshot.
            InvalidRecordKeyError: If ``key`` has the wrong type or is outside
                SQLite's signed 64-bit integer range.
            ReleaseIntegrityError: If stored record or metadata is corrupt.
        """
        if localized is None:
            record = queries.get_record(self, dataset, key, release=release)
            if record is None or converter is None:
                return record
            return converter(record)

        language = normalize_localized_language(localized)
        release_id = queries.resolve_release_id(self, release)
        record = queries.get_record(self, dataset, key, release=release_id)
        if record is None:
            return record
        plan = self._prepare_localization_plan(dataset, release_id, language)
        record = self._apply_localization(
            plan, record, release_id=release_id, dataset=dataset, record_key=key
        )
        if converter is None:
            return record
        return converter(record)

    @overload
    def get_records(
        self,
        dataset: str,
        *,
        release: str | None = None,
        localized: str | LocalizedLanguage | None = None,
        published: bool | None = None,
        converter: None = None,
    ) -> list[tuple[int | str, dict[str, object]]]: ...

    @overload
    def get_records[T](
        self,
        dataset: str,
        *,
        release: str | None = None,
        localized: str | LocalizedLanguage | None = None,
        published: bool | None = None,
        converter: Callable[[dict[str, object]], T],
    ) -> list[tuple[int | str, T]]: ...

    @overload
    def get_records[T](
        self,
        dataset: str,
        *,
        release: str | None = None,
        localized: str | LocalizedLanguage | None = None,
        published: bool | None = None,
        converter: Callable[[dict[str, object]], T] | None,
    ) -> list[tuple[int | str, dict[str, object]]] | list[tuple[int | str, T]]: ...

    def get_records[T](
        self,
        dataset: str,
        *,
        release: str | None = None,
        localized: str | LocalizedLanguage | None = None,
        published: bool | None = None,
        converter: Callable[[dict[str, object]], T] | None = None,
    ) -> list[tuple[int | str, dict[str, object]]] | list[tuple[int | str, T]]:
        """Get matching records in a dataset as ordered ``(key, record)`` pairs.

        ``None`` selects the current release. The complete result is loaded
        into memory; use :meth:`get_paged_records` to limit the result size.
        Keys are sorted using SQLite's ordering for the declared key type.
        Publication filtering requires the selected schema to declare
        ``published``.

        Args:
            dataset: Dataset name.
            release: Retained release ID, or ``None`` for current.
            localized: Optional language code. Matching fields use that
                translation, then English; a missing value becomes ``None``
                for optional fields or ``"NotAvailable"`` for required fields.
            published: ``True`` or ``False`` to filter by publication status,
                or ``None`` to include all records.
            converter: Optional callable applied to each decoded record, after
                localization when requested. Exceptions from the callable
                propagate to the caller.

        Returns:
            Matching ``(key, record)`` pairs in key order; records are converted
            when a converter is supplied.

        Raises:
            ValueError: If ``localized`` or ``published`` is invalid, or the
                selected dataset does not declare a publication attribute.
            ReleaseNotFoundError: If no current release exists or the selected
                release is not retained.
            DatasetNotFoundError: If the dataset is absent from the snapshot.
            ReleaseIntegrityError: If stored record or metadata is corrupt.
        """
        if localized is None:
            records = queries.get_records(
                self, dataset, release=release, published=published
            )
        else:
            language = normalize_localized_language(localized)
            release_id = queries.resolve_release_id(self, release)
            records = queries.get_records(
                self, dataset, release=release_id, published=published
            )
            plan = self._prepare_localization_plan(dataset, release_id, language)
            for key, record in records:
                self._apply_localization(
                    plan,
                    record,
                    release_id=release_id,
                    dataset=dataset,
                    record_key=key,
                )
        if converter is None:
            return records
        return [(key, converter(record)) for key, record in records]

    @overload
    def get_paged_records(
        self,
        dataset: str,
        *,
        release: str | None = None,
        localized: str | LocalizedLanguage | None = None,
        limit: int = 100,
        offset: int = 0,
        published: bool | None = None,
        converter: None = None,
    ) -> list[tuple[int | str, dict[str, object]]]: ...

    @overload
    def get_paged_records[T](
        self,
        dataset: str,
        *,
        release: str | None = None,
        localized: str | LocalizedLanguage | None = None,
        limit: int = 100,
        offset: int = 0,
        published: bool | None = None,
        converter: Callable[[dict[str, object]], T],
    ) -> list[tuple[int | str, T]]: ...

    @overload
    def get_paged_records[T](
        self,
        dataset: str,
        *,
        release: str | None = None,
        localized: str | LocalizedLanguage | None = None,
        limit: int = 100,
        offset: int = 0,
        published: bool | None = None,
        converter: Callable[[dict[str, object]], T] | None,
    ) -> list[tuple[int | str, dict[str, object]]] | list[tuple[int | str, T]]: ...

    def get_paged_records[T](
        self,
        dataset: str,
        *,
        release: str | None = None,
        localized: str | LocalizedLanguage | None = None,
        limit: int = 100,
        offset: int = 0,
        published: bool | None = None,
        converter: Callable[[dict[str, object]], T] | None = None,
    ) -> list[tuple[int | str, dict[str, object]]] | list[tuple[int | str, T]]:
        """Get an ordered page of ``(key, record)`` pairs.

        ``None`` selects the current release. Keys are sorted using SQLite's
        ordering for the schema-declared integer or string key. ``limit`` must
        be positive and ``offset`` non-negative; both must fit in SQLite's
        signed 64-bit integer range. Filtering is applied before pagination and
        requires the selected schema to declare ``published``.

        Args:
            dataset: Dataset name.
            release: Retained release ID, or ``None`` for current.
            localized: Optional language code. Matching fields use that
                translation, then English; a missing value becomes ``None``
                for optional fields or ``"NotAvailable"`` for required fields.
            limit: Maximum number of records to return.
            offset: Number of matching ordered records to skip.
            published: ``True`` or ``False`` to filter by publication status,
                or ``None`` to include all records.
            converter: Optional callable applied to each decoded record, after
                localization when requested. Exceptions from the callable
                propagate to the caller.

        Returns:
            A list of ``(key, record)`` pairs; records are converted when a
            converter is supplied.

        Raises:
            ValueError: If ``localized``, pagination, or ``published`` is
                invalid, or the selected dataset does not declare a
                publication attribute.
            ReleaseNotFoundError: If no current release exists or the selected
                release is not retained.
            DatasetNotFoundError: If the dataset is absent from the snapshot.
            ReleaseIntegrityError: If stored record or metadata is corrupt.
        """
        if localized is None:
            records = queries.get_paged_records(
                self,
                dataset,
                release=release,
                limit=limit,
                offset=offset,
                published=published,
            )
        else:
            language = normalize_localized_language(localized)
            release_id = queries.resolve_release_id(self, release)
            records = queries.get_paged_records(
                self,
                dataset,
                release=release_id,
                limit=limit,
                offset=offset,
                published=published,
            )
            plan = self._prepare_localization_plan(dataset, release_id, language)
            for key, record in records:
                self._apply_localization(
                    plan,
                    record,
                    release_id=release_id,
                    dataset=dataset,
                    record_key=key,
                )
        if converter is None:
            return records
        return [(key, converter(record)) for key, record in records]

    def rollback(self, *, release: str) -> RollbackResult:
        """Atomically activate an earlier retained release.

        Rollback changes the current-release pointer but preserves all
        retained history. The target's metadata is checked, but its records
        are not revalidated. It cannot be newer than the active release.

        Args:
            release: Earlier retained release ID to activate.

        Returns:
            Previous and newly active release IDs.

        Raises:
            ReleaseNotFoundError: If ``release`` is not retained.
            RollbackError: If no current release exists or the target is newer.
            ReleaseIntegrityError: If current or target metadata is corrupt.
        """
        return rollback.rollback_database(self, release=release)

    def retain_release_range(
        self,
        *,
        current: str,
        oldest: str,
        dry_run: bool = True,
    ) -> RetainReleaseRangeResult:
        """Set current and retain the inclusive range from ``oldest`` to ``current``.

        Release ordering uses UTC release date, then release ID. A dry run is
        the default and reports the releases and unreferenced content that
        would be removed without changing the database. Applying the operation
        also deletes only content and schemas no retained release references.
        Callers must ensure that no database queries overlap this operation,
        including queries from other processes; this is not enforced by eve-sd.

        Args:
            current: Release to make active and the newest retained boundary.
            oldest: Oldest release to retain, inclusive.
            dry_run: If true, return the proposed changes without committing.

        Returns:
            Release IDs and orphaned content/schema counts for the operation.

        Raises:
            TypeError: If dry_run is not a boolean.
            ValueError: If bounds are empty, invalid, or out of order.
            ReleaseNotFoundError: If either boundary is not retained.
            ReleaseIntegrityError: If target current release metadata is corrupt.
        """
        return history.retain_release_range(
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
