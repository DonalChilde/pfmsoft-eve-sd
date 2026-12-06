"""Atomic selection of an intact earlier local release."""

from __future__ import annotations

import sqlite3
from datetime import UTC, datetime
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

if TYPE_CHECKING:
    from pfmsoft.eve_sd.database import SdeDatabase


def rollback_database(database: SdeDatabase, *, release: str) -> RollbackResult:
    """Verify an earlier retained snapshot and atomically activate it."""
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
        target_date = _parse_release_date(target_row[0], release)
        current_date = _parse_release_date(current_date_row[0], previous_release_id)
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


def _parse_release_date(value: object, release_id: str) -> datetime:
    """Parse a stored release timestamp as timezone-aware UTC."""
    if not isinstance(value, str):
        raise ReleaseIntegrityError(
            f"Release {release_id!r} has an invalid stored date."
        )
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError as error:
        raise ReleaseIntegrityError(
            f"Release {release_id!r} has an invalid stored date."
        ) from error
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        raise ReleaseIntegrityError(
            f"Release {release_id!r} stored date has no timezone."
        )
    return parsed.astimezone(UTC)
