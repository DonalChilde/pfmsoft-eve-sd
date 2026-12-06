"""Validate, stage, and atomically publish complete SDE release snapshots.

Release files are read from the download layout (manifest, ``data/*.jsonl``,
and ``schemas/*.schema.json``). Records are streamed into a temporary SQLite
database, where keys, publication flags, uniqueness, and content hashes are
checked before one transaction publishes the snapshot. Dataset records are
deduplicated by dataset name and upstream data version; schemas are stored
separately so compatible schema-only changes can share record content.

The importer validates only the schema declarations needed for indexing; it
does not attempt general JSON Schema validation of every record.
"""

from __future__ import annotations

import hashlib
import sqlite3
import tempfile
from collections.abc import Mapping
from contextlib import closing
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import TYPE_CHECKING, Protocol

import msgspec

from pfmsoft.eve_sd.codecs import RECORD_DECODER, RECORD_ENCODER
from pfmsoft.eve_sd.errors import (
    DatabaseError,
    IncompatibleSchemaError,
    ManifestError,
    ReleaseImportError,
    SchemaError,
    UpstreamInconsistencyError,
)
from pfmsoft.eve_sd.metadata import parse_record_schema, parse_release_manifest
from pfmsoft.eve_sd.models import (
    DatasetManifest,
    ImportSummary,
    KeyType,
    RecordSchema,
    ReleaseManifest,
)

if TYPE_CHECKING:
    from pfmsoft.eve_sd.database import SdeDatabase

_STAGING_SCHEMA = """
CREATE TABLE staged_int (
    dataset_name TEXT NOT NULL,
    record_key INTEGER NOT NULL,
    record_json BLOB NOT NULL,
    published INTEGER,
    PRIMARY KEY (dataset_name, record_key)
) STRICT, WITHOUT ROWID;

CREATE TABLE staged_str (
    dataset_name TEXT NOT NULL,
    record_key TEXT NOT NULL,
    record_json BLOB NOT NULL,
    published INTEGER,
    PRIMARY KEY (dataset_name, record_key)
) STRICT, WITHOUT ROWID;
"""

_SQLITE_INT_MIN = -(2**63)
_SQLITE_INT_MAX = 2**63 - 1


class _Digest(Protocol):
    """Minimal hashlib interface used by the canonical dataset-content hash."""

    def update(self, data: bytes, /) -> None:
        """Add a byte sequence to the digest."""


@dataclass(frozen=True, slots=True)
class _StagedDataset:
    """Validated dataset metadata and its staged record content."""

    manifest: DatasetManifest
    schema: RecordSchema
    schema_bytes: bytes
    schema_hash: str
    record_count: int
    content_hash: str


def import_release(database: SdeDatabase, directory: Path) -> ImportSummary:
    """Validate and publish a complete offline release directory.

    Unlike sync publication, this path requires every dataset JSONL file to be
    present. It never silently moves the active release backward and does not
    activate an already-retained release as a side effect.
    """
    return _import_release(
        database,
        directory,
        reuse_stored_content=False,
        activate_existing=False,
    )


def import_sync_release(database: SdeDatabase, directory: Path) -> ImportSummary:
    """Publish a sync download, reusing verified data omitted from staging.

    Sync may omit JSONL files whose dataset/version content is already stored.
    The omitted content is reused only after matching stored content and schema
    compatibility checks. If the release is already retained, it is verified
    and may be reactivated without downloading its data again.
    """
    return _import_release(
        database,
        directory,
        reuse_stored_content=True,
        activate_existing=True,
    )


def verify_stored_release(
    connection: sqlite3.Connection,
    release_id: str,
) -> ReleaseManifest:
    """Verify a retained release manifest, membership, schemas, and records.

    Hashes, manifest metadata, dataset membership, indexed key metadata,
    schemas, record counts, and canonical record-content hashes must agree.
    This integrity check is used before rollback or retention can select a
    release as current.
    """
    try:
        release_row = connection.execute(
            """
            SELECT build_number, release_date, manifest_json, manifest_hash
            FROM releases WHERE release_id = ?
            """,
            (release_id,),
        ).fetchone()
        memberships = connection.execute(
            """
            SELECT rd.dataset_name, dc.content_id, dc.data_version,
                   dc.key_field, dc.key_type, dc.record_count, dc.content_hash,
                   rd.schema_hash, schemas.schema_json
            FROM release_datasets AS rd
            JOIN dataset_content AS dc ON dc.content_id = rd.content_id
            LEFT JOIN schemas ON schemas.schema_hash = rd.schema_hash
            WHERE rd.release_id = ? ORDER BY rd.dataset_name
            """,
            (release_id,),
        ).fetchall()
    except sqlite3.Error as error:
        raise ReleaseImportError(
            f"Could not inspect retained release {release_id!r}."
        ) from error
    if release_row is None:
        raise ReleaseImportError(f"Release {release_id!r} is not retained.")

    build_number, release_date, manifest_bytes, manifest_hash = release_row
    if (
        not isinstance(build_number, int)
        or isinstance(build_number, bool)
        or not isinstance(release_date, str)
        or not isinstance(manifest_bytes, bytes)
        or not isinstance(manifest_hash, str)
        or hashlib.sha256(manifest_bytes).hexdigest() != manifest_hash
    ):
        raise ReleaseImportError(
            f"Release {release_id!r} manifest or metadata failed integrity checks."
        )
    try:
        manifest = parse_release_manifest(manifest_bytes)
    except ManifestError as error:
        raise ReleaseImportError(
            f"Release {release_id!r} has an invalid stored manifest."
        ) from error
    if (
        manifest.release_id != release_id
        or manifest.build_number != build_number
        or _format_release_date(manifest.release_date) != release_date
    ):
        raise ReleaseImportError(
            f"Release {release_id!r} metadata does not match its manifest."
        )

    if {row[0] for row in memberships} != set(manifest.tables):
        raise ReleaseImportError(
            f"Release {release_id!r} dataset membership does not match its manifest."
        )
    for (
        dataset_name,
        content_id,
        data_version,
        key_field,
        key_type,
        record_count,
        content_hash,
        schema_hash,
        schema_bytes,
    ) in memberships:
        table = manifest.tables[dataset_name]
        if data_version != table.version:
            raise ReleaseImportError(
                f"Release {release_id!r} dataset {dataset_name!r} version "
                "does not match its manifest."
            )
        if (
            not isinstance(schema_hash, str)
            or not isinstance(schema_bytes, bytes)
            or hashlib.sha256(schema_bytes).hexdigest() != schema_hash
        ):
            raise ReleaseImportError(
                f"Release {release_id!r} dataset {dataset_name!r} schema "
                "failed its integrity check."
            )
        try:
            schema = parse_record_schema(schema_bytes)
        except SchemaError as error:
            raise ReleaseImportError(
                f"Release {release_id!r} dataset {dataset_name!r} "
                "has an invalid stored schema."
            ) from error
        if schema.key_field != key_field or schema.key_type != key_type:
            raise ReleaseImportError(
                f"Release {release_id!r} dataset {dataset_name!r} schema does "
                "not match its indexed key metadata."
            )
        if (
            not isinstance(record_count, int)
            or isinstance(record_count, bool)
            or record_count < 0
            or not isinstance(content_hash, str)
        ):
            raise ReleaseImportError(
                f"Release {release_id!r} dataset {dataset_name!r} has invalid "
                "content metadata."
            )
        dataset = _StagedDataset(
            manifest=table,
            schema=schema,
            schema_bytes=schema_bytes,
            schema_hash=schema_hash,
            record_count=record_count,
            content_hash=content_hash,
        )
        _verify_content_integrity(connection, content_id, dataset)

    return manifest


def _import_release(
    database: SdeDatabase,
    directory: Path,
    *,
    reuse_stored_content: bool,
    activate_existing: bool,
) -> ImportSummary:
    """Stage input files, then atomically publish one complete snapshot.

    File parsing and record validation happen before opening the publication
    transaction. Only the final database writes are serialized under
    ``BEGIN IMMEDIATE``; staging files are temporary and removed on exit.
    """
    release_dir = directory.expanduser().resolve()
    if not release_dir.is_dir():
        raise ReleaseImportError(f"Release directory does not exist: {release_dir}")

    manifest_path = release_dir / f"{release_dir.name}-manifest.json"
    manifest_bytes = _read_required_file(manifest_path, "release manifest")
    try:
        manifest = parse_release_manifest(manifest_bytes)
    except ManifestError as error:
        raise ReleaseImportError(f"Invalid release manifest: {error}") from error
    _validate_path_component(manifest.release_id, "release ID")
    if manifest.release_id != release_dir.name:
        raise ReleaseImportError(
            f"Release directory {release_dir.name!r} does not match manifest "
            f"release ID {manifest.release_id!r}."
        )

    try:
        with tempfile.TemporaryDirectory(prefix="eve-sd-import-") as staging_dir:
            staging_path = Path(staging_dir) / "staging.sqlite"
            with closing(sqlite3.connect(staging_path)) as staging_connection:
                staging_connection.executescript(_STAGING_SCHEMA)
                staged_datasets = _stage_datasets(
                    staging_connection,
                    release_dir,
                    manifest,
                    reuse_connection=(
                        database.connection if reuse_stored_content else None
                    ),
                )
                return _publish_release(
                    database,
                    staging_connection,
                    manifest_bytes,
                    manifest,
                    staged_datasets,
                    activate_existing=activate_existing,
                )
    except ReleaseImportError:
        raise
    except OSError as error:
        raise ReleaseImportError(
            f"Could not read or stage release {manifest.release_id!r}: {error}"
        ) from error
    except sqlite3.Error as error:
        raise ReleaseImportError(
            f"Could not stage release {manifest.release_id!r}: {error}"
        ) from error


def _stage_datasets(
    connection: sqlite3.Connection,
    release_dir: Path,
    manifest: ReleaseManifest,
    *,
    reuse_connection: sqlite3.Connection | None,
) -> list[_StagedDataset]:
    """Validate schemas and stream records into a temporary SQLite database.

    A missing JSONL file is an error for a full import. During sync it signals
    that this release reuses a stored dataset/version, which is independently
    checked before publication.
    """
    staged: list[_StagedDataset] = []
    for dataset_name, table in manifest.tables.items():
        _validate_path_component(dataset_name, "dataset name")
        data_path = release_dir / "data" / f"{dataset_name}.jsonl"
        schema_path = release_dir / "schemas" / f"{dataset_name}.schema.json"
        schema_bytes = _read_required_file(schema_path, "dataset schema")

        try:
            schema = parse_record_schema(schema_bytes)
        except SchemaError as error:
            raise ReleaseImportError(
                f"Invalid schema for dataset {dataset_name!r}: {error}"
            ) from error
        if not data_path.is_file():
            if data_path.exists() or data_path.is_symlink():
                raise ReleaseImportError(
                    f"Dataset JSONL path is not a regular file: {data_path}"
                )
            if reuse_connection is None:
                raise ReleaseImportError(f"Missing dataset JSONL: {data_path}")
            staged.append(
                _stored_dataset(
                    reuse_connection,
                    table,
                    schema,
                    schema_bytes,
                )
            )
            continue
        _require_file(data_path, "dataset JSONL")
        record_count = _stage_records(
            connection,
            data_path,
            dataset_name=dataset_name,
            schema=schema,
        )
        content_hash = _content_hash(
            connection,
            table,
            schema,
            record_count,
        )
        staged.append(
            _StagedDataset(
                manifest=table,
                schema=schema,
                schema_bytes=schema_bytes,
                schema_hash=hashlib.sha256(schema_bytes).hexdigest(),
                record_count=record_count,
                content_hash=content_hash,
            )
        )
    connection.commit()
    return staged


def _stored_dataset(
    connection: sqlite3.Connection,
    table: DatasetManifest,
    schema: RecordSchema,
    schema_bytes: bytes,
) -> _StagedDataset:
    """Build staged metadata for a stored dataset/version omitted by sync.

    The caller later checks the returned identity against the manifest and
    recomputes the stored content hash before reusing its records.
    """
    row = connection.execute(
        """
        SELECT key_field, key_type, record_count, content_hash
        FROM dataset_content
        WHERE dataset_name = ? AND data_version = ?
        """,
        (table.name, table.version),
    ).fetchone()
    if row is None:
        raise ReleaseImportError(
            f"Missing dataset JSONL for new version {table.name!r} {table.version!r}."
        )
    return _StagedDataset(
        manifest=table,
        schema=schema,
        schema_bytes=schema_bytes,
        schema_hash=hashlib.sha256(schema_bytes).hexdigest(),
        record_count=row[2],
        content_hash=row[3],
    )


def _stage_records(
    connection: sqlite3.Connection,
    data_path: Path,
    *,
    dataset_name: str,
    schema: RecordSchema,
) -> int:
    """Stream JSONL records, validating keys, publication, and uniqueness.

    This is intentionally not full JSON Schema validation. Only the fields
    used by the database indexes are checked, and each accepted record is
    encoded through the shared storage codec before hashing or publication.
    """
    table_name = _record_table(schema.key_type)
    statement = (
        f"INSERT INTO {table_name} "
        "(dataset_name, record_key, record_json, published) VALUES (?, ?, ?, ?)"
    )
    record_count = 0
    try:
        with data_path.open("rb") as source:
            for line_number, line in enumerate(source, start=1):
                try:
                    record = RECORD_DECODER.decode(line)
                except msgspec.ValidationError as error:
                    raise ReleaseImportError(
                        f"Dataset {dataset_name!r} line {line_number} must be "
                        "a JSON object."
                    ) from error
                except msgspec.DecodeError as error:
                    raise ReleaseImportError(
                        f"Invalid JSON in dataset {dataset_name!r} at line "
                        f"{line_number}."
                    ) from error

                key = record.get(schema.key_field)
                validated_key = _validate_key(
                    key,
                    schema.key_type,
                    dataset_name=dataset_name,
                    line_number=line_number,
                    key_field=schema.key_field,
                )
                published = _published_value(
                    record,
                    schema,
                    dataset_name=dataset_name,
                    line_number=line_number,
                )
                try:
                    connection.execute(
                        statement,
                        (
                            dataset_name,
                            validated_key,
                            RECORD_ENCODER.encode(record),
                            published,
                        ),
                    )
                except sqlite3.IntegrityError as error:
                    raise ReleaseImportError(
                        f"Dataset {dataset_name!r} has duplicate key "
                        f"{validated_key!r} at line {line_number}."
                    ) from error
                record_count += 1
    except OSError as error:
        raise ReleaseImportError(
            f"Could not read dataset {dataset_name!r} at {data_path}: {error}"
        ) from error
    return record_count


def _validate_key(
    key: object,
    key_type: KeyType,
    *,
    dataset_name: str,
    line_number: int,
    key_field: str,
) -> int | str:
    """Validate one record's typed key and SQLite integer range."""
    label = f"Dataset {dataset_name!r} line {line_number} key {key_field!r}"
    if key_type == "integer":
        if not isinstance(key, int) or isinstance(key, bool):
            raise ReleaseImportError(f"{label} must be an integer.")
        if not _SQLITE_INT_MIN <= key <= _SQLITE_INT_MAX:
            raise ReleaseImportError(f"{label} is outside SQLite's integer range.")
        return key
    if not isinstance(key, str):
        raise ReleaseImportError(f"{label} must be a string.")
    return key


def _published_value(
    record: dict[str, object],
    schema: RecordSchema,
    *,
    dataset_name: str,
    line_number: int,
) -> int | None:
    """Validate and normalize a record's schema-declared publication value."""
    if not schema.has_published:
        return None
    value = record.get("published")
    if not isinstance(value, bool):
        raise ReleaseImportError(
            f"Dataset {dataset_name!r} line {line_number} must contain a "
            "boolean 'published' value."
        )
    return int(value)


def _record_table(key_type: KeyType) -> str:
    """Return a static staging table name for a supported key type."""
    match key_type:
        case "integer":
            return "staged_int"
        case "string":
            return "staged_str"


def _content_hash(
    connection: sqlite3.Connection,
    table: DatasetManifest,
    schema: RecordSchema,
    record_count: int,
) -> str:
    """Hash dataset metadata and records in stable typed-key order."""
    digest = _content_digest(table, schema, record_count)

    sql_table = _record_table(schema.key_type)
    cursor = connection.execute(
        f"SELECT record_key, record_json, published FROM {sql_table} "
        "WHERE dataset_name = ? ORDER BY record_key",
        (table.name,),
    )
    for key, record_json, published in cursor:
        _update_record_hash(digest, key, record_json, published, schema.key_type)
    return digest.hexdigest()


def _stored_content_hash(
    connection: sqlite3.Connection,
    content_id: int,
    dataset: _StagedDataset,
) -> tuple[int, str]:
    """Recompute a stored content digest for reuse integrity validation."""
    digest = _content_digest(dataset.manifest, dataset.schema, dataset.record_count)
    match dataset.schema.key_type:
        case "integer":
            table_name = "records_int"
        case "string":
            table_name = "records_str"
    rows = connection.execute(
        f"SELECT record_key, record_json, published FROM {table_name} "
        "WHERE content_id = ? ORDER BY record_key",
        (content_id,),
    )
    record_count = 0
    for key, record_json, published in rows:
        _update_record_hash(
            digest, key, record_json, published, dataset.schema.key_type
        )
        record_count += 1
    return record_count, digest.hexdigest()


def _content_digest(
    table: DatasetManifest,
    schema: RecordSchema,
    record_count: int,
) -> _Digest:
    """Create the common length-delimited digest prefix for dataset content."""
    digest = hashlib.sha256()
    for value in (
        table.name.encode(),
        table.version.encode(),
        schema.key_field.encode(),
        schema.key_type.encode(),
        record_count.to_bytes(8, "big"),
    ):
        _update_hash(digest, value)
    return digest


def _update_record_hash(
    digest: _Digest,
    key: int | str,
    record_json: bytes,
    published: int | None,
    key_type: KeyType,
) -> None:
    """Add one typed key, encoded record, and publication value to a digest."""
    if key_type == "integer":
        typed_key = b"i" + int(key).to_bytes(8, "big", signed=True)
    else:
        typed_key = b"s" + str(key).encode()
    _update_hash(digest, typed_key)
    _update_hash(digest, bytes(record_json))
    publication = b"n" if published is None else bytes((published,))
    _update_hash(digest, publication)


def _update_hash(digest: _Digest, value: bytes) -> None:
    """Add one unambiguously length-delimited value to a SHA-256 digest."""
    digest.update(len(value).to_bytes(8, "big"))
    digest.update(value)


def _publish_release(
    database: SdeDatabase,
    staging_connection: sqlite3.Connection,
    manifest_bytes: bytes,
    manifest: ReleaseManifest,
    staged_datasets: list[_StagedDataset],
    *,
    activate_existing: bool,
) -> ImportSummary:
    """Insert a validated snapshot and update current in one transaction.

    Identical dataset/version content is reused after its canonical hash and
    index compatibility are checked. A version cannot be associated with
    different content, and reused records cannot change the indexed key type
    or whether a ``published`` index exists.
    """
    connection = database.connection
    try:
        connection.execute("BEGIN IMMEDIATE")
        current_release_id = _current_release_id(connection)
        current_membership = _release_membership(connection, current_release_id)
        manifest_hash = hashlib.sha256(manifest_bytes).hexdigest()

        existing_release = connection.execute(
            "SELECT manifest_json, manifest_hash FROM releases WHERE release_id = ?",
            (manifest.release_id,),
        ).fetchone()
        if existing_release is not None:
            if activate_existing:
                _reject_older_release(connection, current_release_id, manifest)
            _verify_existing_release(
                connection,
                manifest_bytes,
                manifest_hash,
                staged_datasets,
                existing_release,
                manifest.release_id,
            )
            result = _build_import_summary(
                manifest.release_id,
                current_membership,
                manifest.tables,
            )
            if activate_existing and current_release_id != manifest.release_id:
                connection.execute(
                    "UPDATE database_settings SET current_release_id = ? "
                    "WHERE singleton = 1",
                    (manifest.release_id,),
                )
                connection.commit()
            else:
                connection.rollback()
            return result

        _reject_older_release(connection, current_release_id, manifest)
        content_ids: dict[str, int] = {}
        for dataset in staged_datasets:
            _verify_schema_content(connection, dataset)
            content_id = _existing_content_id(connection, dataset)
            if content_id is None:
                content_id = _insert_dataset_content(connection, dataset)
                _copy_staged_records(
                    connection,
                    staging_connection,
                    content_id,
                    dataset,
                )
            else:
                _verify_content_integrity(connection, content_id, dataset)
            content_ids[dataset.manifest.name] = content_id
            _store_schema(connection, dataset)

        connection.execute(
            """
            INSERT INTO releases
                (release_id, build_number, release_date, manifest_json, manifest_hash)
            VALUES (?, ?, ?, ?, ?)
            """,
            (
                manifest.release_id,
                manifest.build_number,
                _format_release_date(manifest.release_date),
                manifest_bytes,
                manifest_hash,
            ),
        )
        for dataset in staged_datasets:
            connection.execute(
                """
                INSERT INTO release_datasets
                    (release_id, dataset_name, content_id, schema_hash)
                VALUES (?, ?, ?, ?)
                """,
                (
                    manifest.release_id,
                    dataset.manifest.name,
                    content_ids[dataset.manifest.name],
                    dataset.schema_hash,
                ),
            )
        connection.execute(
            "UPDATE database_settings SET current_release_id = ? WHERE singleton = 1",
            (manifest.release_id,),
        )
        connection.commit()
        return _build_import_summary(
            manifest.release_id,
            current_membership,
            manifest.tables,
        )
    except sqlite3.Error as error:
        connection.rollback()
        raise DatabaseError(
            f"Could not publish release {manifest.release_id!r}: {error}"
        ) from error
    except BaseException:
        connection.rollback()
        raise


def _verify_existing_release(
    connection: sqlite3.Connection,
    manifest_bytes: bytes,
    manifest_hash: str,
    staged_datasets: list[_StagedDataset],
    existing_release: tuple[bytes, str],
    release_id: str,
) -> None:
    """Ensure a retained release exactly matches the staged snapshot."""
    if (
        bytes(existing_release[0]) != manifest_bytes
        or existing_release[1] != manifest_hash
    ):
        raise ReleaseImportError(
            f"Release {release_id!r} is already stored with different manifest "
            "metadata."
        )

    expected: dict[str, tuple[str, str, str, str, int, str]] = {}
    for dataset in staged_datasets:
        content_id = _existing_content_id(connection, dataset)
        if content_id is None:
            raise ReleaseImportError(
                f"Retained release {release_id!r} is missing content for "
                f"dataset {dataset.manifest.name!r}."
            )
        _verify_content_integrity(connection, content_id, dataset)
        _verify_schema_content(connection, dataset)
        expected[dataset.manifest.name] = (
            dataset.manifest.version,
            dataset.schema.key_field,
            dataset.schema.key_type,
            dataset.content_hash,
            dataset.record_count,
            dataset.schema_hash,
        )

    stored = {
        row[0]: (row[1], row[2], row[3], row[4], row[5], row[6])
        for row in connection.execute(
            """
            SELECT dc.dataset_name, dc.data_version, dc.key_field, dc.key_type,
                   dc.content_hash, dc.record_count, rd.schema_hash
            FROM release_datasets AS rd
            JOIN dataset_content AS dc ON dc.content_id = rd.content_id
            WHERE rd.release_id = ?
            """,
            (release_id,),
        )
    }
    if stored != expected:
        raise ReleaseImportError(
            f"Retained release {release_id!r} does not match its staged datasets."
        )


def _verify_schema_content(
    connection: sqlite3.Connection,
    dataset: _StagedDataset,
) -> None:
    """Check schema hash reuse and compatibility with indexed dataset content."""
    if hashlib.sha256(dataset.schema_bytes).hexdigest() != dataset.schema_hash:
        raise ReleaseImportError(
            f"Schema integrity check failed for dataset {dataset.manifest.name!r}."
        )
    stored_schema = connection.execute(
        "SELECT schema_json FROM schemas WHERE schema_hash = ?",
        (dataset.schema_hash,),
    ).fetchone()
    if stored_schema is not None and bytes(stored_schema[0]) != dataset.schema_bytes:
        raise ReleaseImportError(
            f"Schema hash collision for dataset {dataset.manifest.name!r}."
        )


def _existing_content_id(
    connection: sqlite3.Connection,
    dataset: _StagedDataset,
) -> int | None:
    """Validate and return content identity for a dataset/version if stored.

    The upstream version is the reuse key, not the content hash: if the same
    dataset/version arrives with different records, publication fails rather
    than storing two meanings for one upstream version. A compatible change
    to other schema details is allowed because schemas are versioned separately.
    """
    row = connection.execute(
        """
        SELECT content_id, key_field, key_type, record_count, content_hash
        FROM dataset_content
        WHERE dataset_name = ? AND data_version = ?
        """,
        (dataset.manifest.name, dataset.manifest.version),
    ).fetchone()
    if row is None:
        return None

    content_id, key_field, key_type, record_count, content_hash = row
    if key_field != dataset.schema.key_field or key_type != dataset.schema.key_type:
        raise IncompatibleSchemaError(
            f"Dataset {dataset.manifest.name!r} version "
            f"{dataset.manifest.version!r} changes its indexed key declaration; "
            "reinitialize the database from a complete download of the target "
            "release."
        )

    schema_rows = connection.execute(
        """
        SELECT DISTINCT schemas.schema_hash, schemas.schema_json
        FROM release_datasets
        JOIN schemas USING (schema_hash)
        WHERE release_datasets.content_id = ?
        """,
        (content_id,),
    )
    found_schema = False
    for stored_schema_hash, schema_bytes in schema_rows:
        found_schema = True
        if hashlib.sha256(bytes(schema_bytes)).hexdigest() != stored_schema_hash:
            raise ReleaseImportError(
                f"Stored schema for dataset {dataset.manifest.name!r} "
                "failed its integrity check."
            )
        try:
            existing_schema = parse_record_schema(bytes(schema_bytes))
        except SchemaError as error:
            raise ReleaseImportError(
                f"Stored schema for dataset {dataset.manifest.name!r} is invalid."
            ) from error
        if existing_schema.has_published != dataset.schema.has_published:
            raise IncompatibleSchemaError(
                f"Dataset {dataset.manifest.name!r} version "
                f"{dataset.manifest.version!r} changes its 'published' index; "
                "reinitialize the database from a complete download of the "
                "target release."
            )
    if not found_schema:
        raise ReleaseImportError(
            f"Stored content for dataset {dataset.manifest.name!r} has no schema."
        )
    if record_count != dataset.record_count or content_hash != dataset.content_hash:
        raise UpstreamInconsistencyError(
            f"Dataset {dataset.manifest.name!r} version "
            f"{dataset.manifest.version!r} has different content than the "
            "version already stored."
        )
    return int(content_id)


def _verify_content_integrity(
    connection: sqlite3.Connection,
    content_id: int,
    dataset: _StagedDataset,
) -> None:
    """Reject stored records whose count or digest no longer matches metadata."""
    count, content_hash = _stored_content_hash(connection, content_id, dataset)
    if count != dataset.record_count or content_hash != dataset.content_hash:
        raise ReleaseImportError(
            f"Stored content for dataset {dataset.manifest.name!r} version "
            f"{dataset.manifest.version!r} failed its integrity check."
        )


def _insert_dataset_content(
    connection: sqlite3.Connection,
    dataset: _StagedDataset,
) -> int:
    """Insert a new dataset content identity and return its row ID."""
    cursor = connection.execute(
        """
        INSERT INTO dataset_content
            (dataset_name, data_version, key_field, key_type, record_count, content_hash)
        VALUES (?, ?, ?, ?, ?, ?)
        """,
        (
            dataset.manifest.name,
            dataset.manifest.version,
            dataset.schema.key_field,
            dataset.schema.key_type,
            dataset.record_count,
            dataset.content_hash,
        ),
    )
    return int(cursor.lastrowid)


def _copy_staged_records(
    destination: sqlite3.Connection,
    staging: sqlite3.Connection,
    content_id: int,
    dataset: _StagedDataset,
) -> None:
    """Copy staged record rows to their typed destination table."""
    match dataset.schema.key_type:
        case "integer":
            staging_table = "staged_int"
            record_table = "records_int"
        case "string":
            staging_table = "staged_str"
            record_table = "records_str"

    cursor = staging.execute(
        f"SELECT record_key, record_json, published FROM {staging_table} "
        "WHERE dataset_name = ? ORDER BY record_key",
        (dataset.manifest.name,),
    )
    destination.executemany(
        f"""
        INSERT INTO {record_table} (content_id, record_key, record_json, published)
        VALUES (?, ?, ?, ?)
        """,
        ((content_id, key, record, published) for key, record, published in cursor),
    )


def _store_schema(
    connection: sqlite3.Connection,
    dataset: _StagedDataset,
) -> None:
    """Store a schema once by its verified content hash."""
    connection.execute(
        "INSERT OR IGNORE INTO schemas (schema_hash, schema_json) VALUES (?, ?)",
        (dataset.schema_hash, dataset.schema_bytes),
    )


def _current_release_id(connection: sqlite3.Connection) -> str | None:
    """Return the active release ID from the singleton settings row."""
    row = connection.execute(
        "SELECT current_release_id FROM database_settings WHERE singleton = 1"
    ).fetchone()
    if row is None:
        raise ReleaseImportError("Database is missing its settings row.")
    return row[0]


def _release_membership(
    connection: sqlite3.Connection,
    release_id: str | None,
) -> dict[str, str]:
    """Return dataset versions in a retained release."""
    if release_id is None:
        return {}
    return dict(
        connection.execute(
            """
            SELECT dc.dataset_name, dc.data_version
            FROM release_datasets AS rd
            JOIN dataset_content AS dc ON dc.content_id = rd.content_id
            WHERE rd.release_id = ?
            """,
            (release_id,),
        )
    )


def _reject_older_release(
    connection: sqlite3.Connection,
    current_release_id: str | None,
    incoming: ReleaseManifest,
) -> None:
    """Prevent import from silently moving the active release backward."""
    if current_release_id is None:
        return
    current = connection.execute(
        "SELECT release_date FROM releases WHERE release_id = ?",
        (current_release_id,),
    ).fetchone()
    if current is None:
        raise ReleaseImportError(
            f"Current release {current_release_id!r} is missing from the database."
        )
    current_date = _parse_stored_date(current[0])
    if (incoming.release_date, incoming.release_id) < (
        current_date,
        current_release_id,
    ):
        raise ReleaseImportError(
            f"Release {incoming.release_id!r} is older than current release "
            f"{current_release_id!r}; use an explicit rollback instead."
        )


def _build_import_summary(
    release_id: str,
    current: Mapping[str, str],
    incoming: Mapping[str, DatasetManifest],
) -> ImportSummary:
    """Classify datasets relative to the previously active snapshot.

    ``added`` and ``removed`` describe membership; ``changed`` and ``reused``
    compare upstream dataset versions for names present in both snapshots.
    """
    current_names = set(current)
    incoming_names = set(incoming)
    common = current_names & incoming_names
    added = tuple(sorted(incoming_names - current_names))
    removed = tuple(sorted(current_names - incoming_names))
    changed = tuple(
        sorted(name for name in common if current[name] != incoming[name].version)
    )
    reused = tuple(
        sorted(name for name in common if current[name] == incoming[name].version)
    )
    return ImportSummary(
        release_id=release_id,
        added=added,
        changed=changed,
        reused=reused,
        removed=removed,
    )


def _read_required_file(path: Path, label: str) -> bytes:
    """Read a required release file and attach context to file errors."""
    try:
        return path.read_bytes()
    except OSError as error:
        raise ReleaseImportError(f"Missing or unreadable {label}: {path}") from error


def _require_file(path: Path, label: str) -> None:
    """Require a regular release file without reading its contents."""
    if not path.is_file():
        raise ReleaseImportError(f"Missing {label}: {path}")


def _validate_path_component(value: str, label: str) -> None:
    """Reject dataset names that could escape their expected release directory."""
    if (
        not value
        or value in {".", ".."}
        or "\x00" in value
        or "/" in value
        or "\\" in value
    ):
        raise ReleaseImportError(f"Invalid {label}: {value!r}.")


def _format_release_date(value: datetime) -> str:
    """Serialize a release timestamp as normalized UTC ISO-8601."""
    return value.astimezone(UTC).isoformat().replace("+00:00", "Z")


def _parse_stored_date(value: str) -> datetime:
    """Parse a database release timestamp as normalized UTC."""
    return datetime.fromisoformat(value.replace("Z", "+00:00")).astimezone(UTC)
