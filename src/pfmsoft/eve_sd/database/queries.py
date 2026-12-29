"""Release-aware read operations for the local SDE database.

These functions implement :class:`SdeDatabase` query methods. An omitted
release selector resolves to the current snapshot; an explicit selector must
refer to a retained release. Dataset reads validate the stored schema and
index metadata before returning data, and record keys remain typed as declared
by that schema.
"""

import hashlib
import sqlite3
from datetime import UTC, datetime
from typing import TYPE_CHECKING

import msgspec

from pfmsoft.eve_sd.codecs import RECORD_DECODER
from pfmsoft.eve_sd.database.release_dates import parse_release_date
from pfmsoft.eve_sd.errors import (
    DatabaseError,
    DatasetNotFoundError,
    InvalidRecordKeyError,
    ManifestError,
    ReleaseIntegrityError,
    ReleaseNotFoundError,
    SchemaError,
)
from pfmsoft.eve_sd.metadata import parse_record_schema, parse_release_manifest
from pfmsoft.eve_sd.models import (
    DatasetSummary,
    KeyType,
    RecordSchema,
    ReleaseManifest,
    ReleaseSummary,
)

if TYPE_CHECKING:
    from pfmsoft.eve_sd.database import SdeDatabase

_SQLITE_INT_MIN = -(2**63)
_SQLITE_INT_MAX = 2**63 - 1


def list_releases(database: SdeDatabase) -> list[ReleaseSummary]:
    """Return locally retained releases ordered newest first."""
    connection = database.connection
    try:
        current_release_id = _current_release_id(connection)
        rows = connection.execute(
            """
            SELECT release_id, build_number, release_date
            FROM releases
            ORDER BY release_date DESC, release_id DESC
            """
        ).fetchall()
    except sqlite3.Error as error:
        raise DatabaseError("Could not list retained releases.") from error

    release_ids = {row[0] for row in rows}
    if current_release_id is not None and current_release_id not in release_ids:
        raise ReleaseIntegrityError(
            f"Current release {current_release_id!r} is missing from the database."
        )
    summaries = [
        ReleaseSummary(
            release_id=release_id,
            build_number=build_number,
            release_date=parse_release_date(release_date, release_id),
            is_current=release_id == current_release_id,
        )
        for release_id, build_number, release_date in rows
    ]
    return sorted(
        summaries,
        key=lambda summary: (summary.release_date, summary.release_id),
        reverse=True,
    )


def get_release(
    database: SdeDatabase,
    release: str | None,
) -> ReleaseManifest:
    """Return a parsed manifest for current or explicitly selected release."""
    connection = database.connection
    release_id = _resolve_release_id(connection, release)
    try:
        row = connection.execute(
            """
            SELECT build_number, release_date, manifest_json, manifest_hash
            FROM releases WHERE release_id = ?
            """,
            (release_id,),
        ).fetchone()
    except sqlite3.Error as error:
        raise DatabaseError(f"Could not read release {release_id!r}.") from error
    if row is None:
        raise ReleaseIntegrityError(
            f"Selected release {release_id!r} is missing from the database."
        )

    build_number, release_date, manifest_bytes, manifest_hash = row
    manifest_bytes = _required_bytes(manifest_bytes, "manifest", release_id)
    if not isinstance(manifest_hash, str) or (
        hashlib.sha256(manifest_bytes).hexdigest() != manifest_hash
    ):
        raise ReleaseIntegrityError(
            f"Release {release_id!r} manifest failed its integrity check."
        )
    try:
        manifest = parse_release_manifest(manifest_bytes)
    except ManifestError as error:
        raise ReleaseIntegrityError(
            f"Release {release_id!r} has an invalid stored manifest."
        ) from error
    if (
        manifest.release_id != release_id
        or manifest.build_number != build_number
        or _format_release_date(manifest.release_date) != release_date
    ):
        raise ReleaseIntegrityError(
            f"Release {release_id!r} metadata does not match its manifest."
        )
    return manifest


def list_datasets(
    database: SdeDatabase,
    release: str | None,
) -> list[DatasetSummary]:
    """Return dataset metadata for current or explicitly selected release."""
    connection = database.connection
    release_id = _resolve_release_id(connection, release)
    try:
        names = connection.execute(
            """
            SELECT dataset_name FROM release_datasets
            WHERE release_id = ? ORDER BY dataset_name
            """,
            (release_id,),
        ).fetchall()
    except sqlite3.Error as error:
        raise DatabaseError(
            f"Could not list datasets for release {release_id!r}."
        ) from error
    return [_load_dataset(connection, release_id, name)[0] for (name,) in names]


def get_schema(
    database: SdeDatabase,
    dataset: str,
    *,
    release: str | None,
) -> dict[str, object]:
    """Return one dataset's full schema object."""
    release_id = _resolve_release_id(database.connection, release)
    _, _, schema = _load_dataset(database.connection, release_id, dataset)
    return schema.raw


def resolve_release_id(database: SdeDatabase, release: str | None) -> str:
    """Resolve and return the release ID selected by a record-read operation."""
    return _resolve_release_id(database.connection, release)


def count(
    database: SdeDatabase,
    dataset: str,
    *,
    release: str | None,
) -> int:
    """Count records in one dataset from the selected snapshot."""
    connection = database.connection
    release_id = _resolve_release_id(connection, release)
    summary, content_id, _ = _load_dataset(connection, release_id, dataset)
    table_name = _record_table(summary.key_type)
    try:
        row = connection.execute(
            f"SELECT COUNT(*) FROM {table_name} WHERE content_id = ?",
            (content_id,),
        ).fetchone()
    except sqlite3.Error as error:
        raise DatabaseError(
            f"Could not count records for dataset {dataset!r}."
        ) from error
    if row is None:
        raise DatabaseError(f"Could not count records for dataset {dataset!r}.")
    return int(row[0])


def get_record(
    database: SdeDatabase,
    dataset: str,
    key: int | str,
    *,
    release: str | None,
) -> dict[str, object] | None:
    """Return one record matching its schema-declared typed key."""
    connection = database.connection
    release_id = _resolve_release_id(connection, release)
    summary, content_id, _ = _load_dataset(connection, release_id, dataset)
    _validate_query_key(key, summary.key_type)
    table_name = _record_table(summary.key_type)
    try:
        row = connection.execute(
            f"SELECT record_json FROM {table_name} "
            "WHERE content_id = ? AND record_key = ?",
            (content_id, key),
        ).fetchone()
    except sqlite3.Error as error:
        raise DatabaseError(
            f"Could not read record {key!r} from dataset {dataset!r}."
        ) from error
    if row is None:
        return None
    return _decode_record(row[0], dataset, key)


def get_records(
    database: SdeDatabase,
    dataset: str,
    *,
    release: str | None,
    published: bool | None = None,
) -> list[tuple[int | str, dict[str, object]]]:
    """Return all matching records ordered by their typed keys."""
    return _read_records(
        database, dataset, release=release, published=published, limit=None, offset=0
    )


def get_paged_records(
    database: SdeDatabase,
    dataset: str,
    *,
    release: str | None,
    limit: int,
    offset: int,
    published: bool | None = None,
) -> list[tuple[int | str, dict[str, object]]]:
    """Return an ordered page of matching typed-key records."""
    if (
        not isinstance(limit, int)
        or isinstance(limit, bool)
        or not 1 <= limit <= _SQLITE_INT_MAX
    ):
        raise ValueError("limit must be a positive integer within SQLite's range.")
    if (
        not isinstance(offset, int)
        or isinstance(offset, bool)
        or not 0 <= offset <= _SQLITE_INT_MAX
    ):
        raise ValueError("offset must be a non-negative integer within SQLite's range.")

    return _read_records(
        database,
        dataset,
        release=release,
        published=published,
        limit=limit,
        offset=offset,
    )


def _read_records(
    database: SdeDatabase,
    dataset: str,
    *,
    release: str | None,
    published: bool | None,
    limit: int | None,
    offset: int,
) -> list[tuple[int | str, dict[str, object]]]:
    """Read and decode an ordered page or the entire dataset."""
    if published is not None and not isinstance(published, bool):
        raise ValueError("published must be a bool or None.")

    connection = database.connection
    release_id = _resolve_release_id(connection, release)
    summary, content_id, _ = _load_dataset(connection, release_id, dataset)
    if published is not None and not summary.has_published:
        raise ValueError(
            f"Dataset {dataset!r} in release {release_id!r} "
            "does not declare a 'published' attribute."
        )

    table_name = _record_table(summary.key_type)
    sql = f"SELECT record_key, record_json FROM {table_name} WHERE content_id = ?"
    parameters: tuple[int, ...] = (content_id,)
    if published is not None:
        sql += " AND published = ?"
        parameters += (int(published),)
    sql += " ORDER BY record_key"
    if limit is not None:
        sql += " LIMIT ? OFFSET ?"
        parameters += (limit, offset)
    try:
        rows = connection.execute(sql, parameters).fetchall()
    except sqlite3.Error as error:
        raise DatabaseError(
            f"Could not read records for dataset {dataset!r}."
        ) from error
    return [
        (key, _decode_record(record_json, dataset, key)) for key, record_json in rows
    ]


def _load_dataset(
    connection: sqlite3.Connection,
    release_id: str,
    dataset: str,
) -> tuple[DatasetSummary, int, RecordSchema]:
    """Load and validate one release/dataset association and schema."""
    try:
        row = connection.execute(
            """
            SELECT dc.content_id, dc.data_version, dc.key_field, dc.key_type,
                   dc.record_count, rd.schema_hash, schemas.schema_json
            FROM release_datasets AS rd
            JOIN dataset_content AS dc ON dc.content_id = rd.content_id
            JOIN schemas ON schemas.schema_hash = rd.schema_hash
            WHERE rd.release_id = ? AND rd.dataset_name = ?
            """,
            (release_id, dataset),
        ).fetchone()
    except sqlite3.Error as error:
        raise DatabaseError(
            f"Could not read dataset {dataset!r} from release {release_id!r}."
        ) from error
    if row is None:
        raise DatasetNotFoundError(
            f"Dataset {dataset!r} is not present in release {release_id!r}."
        )

    (
        content_id,
        version,
        key_field,
        key_type,
        record_count,
        schema_hash,
        schema_bytes,
    ) = row
    match key_type:
        case "integer":
            indexed_key_type: KeyType = "integer"
        case "string":
            indexed_key_type = "string"
        case _:
            raise ReleaseIntegrityError(
                f"Dataset {dataset!r} has an unsupported stored key type."
            )
    if (
        not isinstance(version, str)
        or not isinstance(key_field, str)
        or not isinstance(content_id, int)
        or isinstance(content_id, bool)
    ):
        raise ReleaseIntegrityError(
            f"Dataset {dataset!r} has invalid stored index metadata."
        )
    schema_bytes = _required_bytes(schema_bytes, "schema", release_id)
    if not isinstance(schema_hash, str) or (
        hashlib.sha256(schema_bytes).hexdigest() != schema_hash
    ):
        raise ReleaseIntegrityError(
            f"Dataset {dataset!r} schema failed its integrity check."
        )
    try:
        schema = parse_record_schema(schema_bytes)
    except SchemaError as error:
        raise ReleaseIntegrityError(
            f"Dataset {dataset!r} has an invalid stored schema."
        ) from error
    if schema.key_field != key_field or schema.key_type != indexed_key_type:
        raise ReleaseIntegrityError(
            f"Dataset {dataset!r} schema does not match its indexed key metadata."
        )
    if (
        not isinstance(record_count, int)
        or isinstance(record_count, bool)
        or record_count < 0
    ):
        raise ReleaseIntegrityError(
            f"Dataset {dataset!r} has an invalid stored record count."
        )
    return (
        DatasetSummary(
            release_id=release_id,
            name=dataset,
            version=version,
            key_field=key_field,
            key_type=indexed_key_type,
            record_count=record_count,
            schema_hash=schema_hash,
            has_published=schema.has_published,
        ),
        content_id,
        schema,
    )


def _resolve_release_id(
    connection: sqlite3.Connection,
    release: str | None,
) -> str:
    """Resolve a release selector and require a retained snapshot."""
    if release is None:
        release_id = _current_release_id(connection)
        if release_id is None:
            raise ReleaseNotFoundError("The database has no current release.")
    else:
        if not isinstance(release, str) or not release:
            raise ValueError("release must be a non-empty string.")
        release_id = release
    try:
        row = connection.execute(
            "SELECT 1 FROM releases WHERE release_id = ?", (release_id,)
        ).fetchone()
    except sqlite3.Error as error:
        raise DatabaseError(f"Could not find release {release_id!r}.") from error
    if row is None:
        if release is None:
            raise ReleaseIntegrityError(
                f"Current release {release_id!r} is missing from the database."
            )
        raise ReleaseNotFoundError(
            f"Release {release_id!r} is not retained in the database."
        )
    return release_id


def _current_release_id(connection: sqlite3.Connection) -> str | None:
    """Read the active release selector from the settings row."""
    try:
        row = connection.execute(
            "SELECT current_release_id FROM database_settings WHERE singleton = 1"
        ).fetchone()
    except sqlite3.Error as error:
        raise DatabaseError("Could not read the current database release.") from error
    if row is None:
        raise DatabaseError("Database is missing its settings row.")
    release_id = row[0]
    if release_id is not None and (not isinstance(release_id, str) or not release_id):
        raise ReleaseIntegrityError("Current release ID is invalid.")
    return release_id


def _record_table(key_type: KeyType) -> str:
    """Map the declared key type to one of the static record tables."""
    match key_type:
        case "integer":
            return "records_int"
        case "string":
            return "records_str"


def _validate_query_key(key: int | str, key_type: KeyType) -> None:
    """Require a query key to match its declared type and SQLite's range."""
    if key_type == "integer":
        if not isinstance(key, int) or isinstance(key, bool):
            raise InvalidRecordKeyError("The dataset requires an integer record key.")
        if not _SQLITE_INT_MIN <= key <= _SQLITE_INT_MAX:
            raise InvalidRecordKeyError("The record key is outside SQLite's range.")
    elif not isinstance(key, str):
        raise InvalidRecordKeyError("The dataset requires a string record key.")


def _decode_record(
    content: bytes,
    dataset: str,
    key: int | str,
) -> dict[str, object]:
    """Decode and validate one stored JSON object."""
    if not isinstance(content, bytes):
        raise ReleaseIntegrityError(
            f"Stored record {key!r} in dataset {dataset!r} has invalid bytes."
        )
    try:
        return RECORD_DECODER.decode(content)
    except msgspec.ValidationError as error:
        raise ReleaseIntegrityError(
            f"Stored record {key!r} in dataset {dataset!r} is not an object."
        ) from error
    except msgspec.DecodeError as error:
        raise ReleaseIntegrityError(
            f"Stored record {key!r} in dataset {dataset!r} is invalid JSON."
        ) from error


def _required_bytes(value: object, label: str, release_id: str) -> bytes:
    """Require a stored resource to be a BLOB."""
    if not isinstance(value, bytes):
        raise ReleaseIntegrityError(
            f"Release {release_id!r} has invalid stored {label} bytes."
        )
    return value


def _format_release_date(value: datetime) -> str:
    """Format a release timestamp as normalized UTC ISO-8601."""
    return value.astimezone(UTC).isoformat().replace("+00:00", "Z")
