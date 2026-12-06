"""Select the active release and prune snapshots outside a retained range.

The range is inclusive and ordered by normalized UTC release date, with
release ID as a deterministic tie-breaker. Pruning removes release metadata
and only garbage-collects dataset content or schemas no retained release
references. The public database method defaults to a non-mutating preview.
"""

from __future__ import annotations

import sqlite3
from datetime import datetime
from typing import TYPE_CHECKING

from pfmsoft.eve_sd.errors import (
    DatabaseError,
    ReleaseImportError,
    ReleaseIntegrityError,
    ReleaseNotFoundError,
)
from pfmsoft.eve_sd.importer import verify_stored_release
from pfmsoft.eve_sd.models import RetainReleaseRangeResult
from pfmsoft.eve_sd.release_dates import parse_release_date

if TYPE_CHECKING:
    from pfmsoft.eve_sd.database import SdeDatabase

_RETAINED_RELEASES_TABLE = "eve_sd_internal_retained_releases"


def retain_release_range(
    database: SdeDatabase,
    *,
    current: str,
    oldest: str,
    dry_run: bool,
) -> RetainReleaseRangeResult:
    """Preview or apply an inclusive retained release range.

    ``current`` becomes active and ``oldest`` through ``current`` are retained.
    Releases outside that interval are selected for deletion. ``dry_run=True``
    rolls back the transaction after calculating the result; applying the
    operation commits the new current pointer and garbage collection.

    Args:
        database: Open database whose retained snapshots are managed.
        current: Retained release to activate and use as the upper boundary.
        oldest: Retained lower boundary, inclusive.
        dry_run: If true, calculate the result and roll back all changes.

    Returns:
        Release IDs retained or removed and counts of content and schemas to prune.

    Raises:
        ValueError: If a selector is empty, the dry-run flag is invalid, or the
            range is reversed.
        ReleaseNotFoundError: If either boundary is not retained.
        ReleaseIntegrityError: If target current release metadata is damaged.
        DatabaseError: If database metadata is invalid or the transaction fails.
    """
    if not isinstance(current, str) or not current:
        raise ValueError("current must be a non-empty string.")
    if not isinstance(oldest, str) or not oldest:
        raise ValueError("oldest must be a non-empty string.")
    if not isinstance(dry_run, bool):
        raise ValueError("dry_run must be a bool.")

    connection = database.connection
    try:
        connection.execute("BEGIN IMMEDIATE")
        connection.execute(
            f"""
            CREATE TEMP TABLE {_RETAINED_RELEASES_TABLE} (
                release_id TEXT PRIMARY KEY
            ) WITHOUT ROWID
            """
        )

        previous_current_release_id, releases = _read_release_order(connection)
        release_dates = dict(releases)
        current_date = _required_release_date(release_dates, current)
        oldest_date = _required_release_date(release_dates, oldest)
        current_order = (current_date, current)
        oldest_order = (oldest_date, oldest)
        if oldest_order > current_order:
            raise ValueError("oldest must not be newer than current.")

        retained_release_ids = tuple(
            release_id
            for release_id, release_date in releases
            if oldest_order <= (release_date, release_id) <= current_order
        )
        retained_ids = set(retained_release_ids)
        removed_release_ids = tuple(
            release_id for release_id, _ in releases if release_id not in retained_ids
        )
        try:
            verify_stored_release(connection, current)
        except ReleaseImportError as error:
            raise ReleaseIntegrityError(
                f"Release {current!r} failed its integrity check: {error}"
            ) from error

        connection.executemany(
            f"INSERT INTO {_RETAINED_RELEASES_TABLE} (release_id) VALUES (?)",
            ((release_id,) for release_id in retained_release_ids),
        )
        content_count = _orphan_content_count(connection)
        schema_count = _orphan_schema_count(connection)

        result = RetainReleaseRangeResult(
            dry_run=dry_run,
            previous_current_release_id=previous_current_release_id,
            current_release_id=current,
            oldest_release_id=oldest,
            retained_release_ids=retained_release_ids,
            removed_release_ids=removed_release_ids,
            dataset_content_count=content_count,
            schema_count=schema_count,
        )
        if dry_run:
            connection.rollback()
            return result

        connection.execute(
            """
            UPDATE database_settings
            SET current_release_id = ?
            WHERE singleton = 1
            """,
            (current,),
        )
        _delete_selected_releases(connection)
        _delete_orphaned_content(connection)
        _delete_orphaned_schemas(connection)
        connection.execute(f"DROP TABLE {_RETAINED_RELEASES_TABLE}")
        connection.commit()
        return result
    except DatabaseError:
        connection.rollback()
        raise
    except sqlite3.Error as error:
        connection.rollback()
        raise DatabaseError("Could not retain the requested release range.") from error
    except BaseException:
        connection.rollback()
        raise


def _read_release_order(
    connection: sqlite3.Connection,
) -> tuple[str | None, list[tuple[str, datetime]]]:
    """Read and validate the active release and all retained release dates."""
    settings = connection.execute(
        "SELECT current_release_id FROM database_settings WHERE singleton = 1"
    ).fetchone()
    if settings is None:
        raise DatabaseError("Database is missing its settings row.")
    current_release_id = settings[0]
    if current_release_id is not None and (
        not isinstance(current_release_id, str) or not current_release_id
    ):
        raise ReleaseIntegrityError("Current release ID is invalid.")

    rows = connection.execute(
        "SELECT release_id, release_date FROM releases"
    ).fetchall()
    releases: list[tuple[str, datetime]] = []
    for release_id, release_date in rows:
        if not isinstance(release_id, str) or not release_id:
            raise ReleaseIntegrityError("A retained release ID is invalid.")
        releases.append((release_id, parse_release_date(release_date, release_id)))

    release_ids = {release_id for release_id, _ in releases}
    if current_release_id is not None and current_release_id not in release_ids:
        raise ReleaseIntegrityError(
            f"Current release {current_release_id!r} is missing from the database."
        )
    releases.sort(key=lambda item: (item[1], item[0]), reverse=True)
    return current_release_id, releases


def _required_release_date(
    release_dates: dict[str, datetime],
    release_id: str,
) -> datetime:
    """Return one retained release date or raise a not-found error."""
    try:
        return release_dates[release_id]
    except KeyError as error:
        raise ReleaseNotFoundError(
            f"Release {release_id!r} is not retained in the database."
        ) from error


def _orphan_content_count(connection: sqlite3.Connection) -> int:
    """Count content not referenced by any release that will be retained."""
    row = connection.execute(
        f"""
        SELECT COUNT(*)
        FROM dataset_content AS dc
        WHERE NOT EXISTS (
            SELECT 1
            FROM release_datasets AS rd
            WHERE rd.content_id = dc.content_id
              AND rd.release_id IN (
                  SELECT release_id FROM {_RETAINED_RELEASES_TABLE}
              )
        )
        """
    ).fetchone()
    return int(row[0])


def _orphan_schema_count(connection: sqlite3.Connection) -> int:
    """Count schemas not referenced by any release that will be retained."""
    row = connection.execute(
        f"""
        SELECT COUNT(*)
        FROM schemas AS s
        WHERE NOT EXISTS (
            SELECT 1
            FROM release_datasets AS rd
            WHERE rd.schema_hash = s.schema_hash
              AND rd.release_id IN (
                  SELECT release_id FROM {_RETAINED_RELEASES_TABLE}
              )
        )
        """
    ).fetchone()
    return int(row[0])


def _delete_selected_releases(connection: sqlite3.Connection) -> None:
    """Delete release memberships and manifests outside the retained range."""
    connection.execute(
        f"""
        DELETE FROM release_datasets
        WHERE release_id NOT IN (
            SELECT release_id FROM {_RETAINED_RELEASES_TABLE}
        )
        """
    )
    connection.execute(
        f"""
        DELETE FROM releases
        WHERE release_id NOT IN (
            SELECT release_id FROM {_RETAINED_RELEASES_TABLE}
        )
        """
    )


def _delete_orphaned_content(connection: sqlite3.Connection) -> None:
    """Delete records and dataset metadata no retained release references."""
    for table in ("records_int", "records_str"):
        connection.execute(
            f"""
            DELETE FROM {table}
            WHERE content_id IN (
                SELECT dc.content_id
                FROM dataset_content AS dc
                WHERE NOT EXISTS (
                    SELECT 1
                    FROM release_datasets AS rd
                    WHERE rd.content_id = dc.content_id
                )
            )
            """
        )
    connection.execute(
        """
        DELETE FROM dataset_content
        WHERE NOT EXISTS (
            SELECT 1
            FROM release_datasets
            WHERE release_datasets.content_id = dataset_content.content_id
        )
        """
    )


def _delete_orphaned_schemas(connection: sqlite3.Connection) -> None:
    """Delete schema definitions no retained release references."""
    connection.execute(
        """
        DELETE FROM schemas
        WHERE NOT EXISTS (
            SELECT 1
            FROM release_datasets
            WHERE release_datasets.schema_hash = schemas.schema_hash
        )
        """
    )
