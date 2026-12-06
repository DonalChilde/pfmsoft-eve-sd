"""Atomically activate an earlier local release.

Rollback changes only the current-release pointer; it deliberately preserves
all retained releases and their data. A target must not be newer than current
and must pass manifest, schema, and membership checks before activation. Stored
record content is not revalidated.
"""

from __future__ import annotations

import sqlite3
from typing import TYPE_CHECKING

from pfmsoft.eve_sd.errors import (
    DatabaseError,
    ReleaseImportError,
    ReleaseIntegrityError,
    ReleaseNotFoundError,
    RollbackError,
)
from pfmsoft.eve_sd.importer import verify_stored_release
from pfmsoft.eve_sd.models import RollbackResult
from pfmsoft.eve_sd.release_dates import parse_release_date

if TYPE_CHECKING:
    from pfmsoft.eve_sd.database import SdeDatabase


def rollback_database(database: SdeDatabase, *, release: str) -> RollbackResult:
    """Verify and activate an earlier retained snapshot in one transaction.

    Selecting the already-current release is a verified no-op. Unknown,
    newer, or metadata-damaged releases leave the current pointer unchanged.

    Args:
        database: Open database whose active release will be changed.
        release: Retained release ID to verify and activate.

    Returns:
        The previous and new current release IDs.

    Raises:
        ValueError: If the release ID is empty.
        ReleaseNotFoundError: If the target is not retained.
        RollbackError: If there is no current release or the target is newer.
        ReleaseIntegrityError: If current or target metadata is damaged.
        DatabaseError: If database metadata is invalid or the update fails.
    """
    if not isinstance(release, str) or not release:
        raise ValueError("release must be a non-empty string.")

    connection = database.connection
    try:
        connection.execute("BEGIN IMMEDIATE")
        current_row = connection.execute(
            "SELECT current_release_id FROM database_settings WHERE singleton = 1"
        ).fetchone()
        if current_row is None:
            raise DatabaseError("Database is missing its settings row.")
        previous_release_id = current_row[0]
        if not isinstance(previous_release_id, str) or not previous_release_id:
            raise RollbackError(
                "The database has no current release to roll back from."
            )

        target_row = connection.execute(
            "SELECT release_date FROM releases WHERE release_id = ?",
            (release,),
        ).fetchone()
        if target_row is None:
            raise ReleaseNotFoundError(
                f"Release {release!r} is not retained in the database."
            )
        current_date_row = connection.execute(
            "SELECT release_date FROM releases WHERE release_id = ?",
            (previous_release_id,),
        ).fetchone()
        if current_date_row is None:
            raise ReleaseIntegrityError(
                f"Current release {previous_release_id!r} is missing."
            )
        target_date = parse_release_date(target_row[0], release)
        current_date = parse_release_date(
            current_date_row[0],
            previous_release_id,
        )
        if (target_date, release) > (current_date, previous_release_id):
            raise RollbackError(
                f"Release {release!r} is newer than current release "
                f"{previous_release_id!r}."
            )

        try:
            verify_stored_release(connection, release)
        except ReleaseImportError as error:
            raise ReleaseIntegrityError(
                f"Release {release!r} failed its integrity check: {error}"
            ) from error

        if release == previous_release_id:
            connection.rollback()
            return RollbackResult(
                previous_release_id=previous_release_id,
                current_release_id=previous_release_id,
            )

        connection.execute(
            "UPDATE database_settings SET current_release_id = ? WHERE singleton = 1",
            (release,),
        )
        connection.commit()
        return RollbackResult(
            previous_release_id=previous_release_id,
            current_release_id=release,
        )
    except DatabaseError:
        connection.rollback()
        raise
    except sqlite3.Error as error:
        connection.rollback()
        raise DatabaseError(f"Could not roll back to release {release!r}.") from error
    except BaseException:
        connection.rollback()
        raise
