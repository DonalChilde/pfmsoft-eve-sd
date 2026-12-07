"""Compare local current data versions with a target release manifest.

Freshness is a metadata comparison, not a sync or integrity repair. It checks
dataset membership and upstream data versions only; it does not compare
schemas or record content. An empty local database is represented explicitly.
"""

import hashlib
import sqlite3
from pathlib import Path
from typing import TYPE_CHECKING

from pfmsoft.eve_sd.client import SdeClient
from pfmsoft.eve_sd.errors import (
    DatabaseError,
    ManifestError,
    TenantMismatchError,
)
from pfmsoft.eve_sd.freshness import compare_manifests
from pfmsoft.eve_sd.metadata import parse_release_manifest
from pfmsoft.eve_sd.models import (
    FreshnessReport,
    ReleaseManifest,
)
from pfmsoft.eve_sd.storage import local_release

if TYPE_CHECKING:
    from pfmsoft.eve_sd.database import SdeDatabase


def compare_freshness(
    database: SdeDatabase,
    source: Path | SdeClient,
) -> FreshnessReport:
    """Classify local-to-target dataset membership and version changes.

    Args:
        database: Open database whose current release is inspected.
        source: Local release directory or client configured for the same tenant.

    Returns:
        Local/target release metadata and sorted per-dataset statuses.

    Raises:
        TenantMismatchError: If database and client tenants differ.
        RemoteError: If latest metadata cannot be fetched or parsed.
        DatabaseError: If stored current-release metadata is invalid.
    """
    match source:
        case Path():
            _, target = local_release(source, complete=False)
        case SdeClient():
            if database.tenant != source.tenant:
                raise TenantMismatchError(
                    f"Database tenant is {database.tenant!r}, not client tenant "
                    f"{source.tenant!r}."
                )
            target = source.get_release()
        case _:
            raise TypeError("source must be a Path or SdeClient.")

    _, _, local_manifest = _load_current_manifest(database)
    return compare_manifests(local_manifest, target)


def _load_current_manifest(
    database: SdeDatabase,
) -> tuple[str | None, int | None, ReleaseManifest | None]:
    """Load and verify the current release manifest if one is active."""
    connection = database.connection
    try:
        settings = connection.execute(
            "SELECT current_release_id FROM database_settings WHERE singleton = 1"
        ).fetchone()
        if settings is None:
            raise DatabaseError("Database is missing its settings row.")
        release_id = settings[0]
        if release_id is None:
            return None, None, None
        if not isinstance(release_id, str) or not release_id:
            raise DatabaseError("Current release ID is invalid.")

        row = connection.execute(
            """
            SELECT build_number, manifest_json, manifest_hash
            FROM releases WHERE release_id = ?
            """,
            (release_id,),
        ).fetchone()
    except sqlite3.Error as error:
        raise DatabaseError("Could not read the current database release.") from error

    if row is None:
        raise DatabaseError(f"Current release {release_id!r} is missing.")
    build_number, manifest_bytes, manifest_hash = row
    if (
        not isinstance(build_number, int)
        or isinstance(build_number, bool)
        or not isinstance(manifest_bytes, bytes)
        or not isinstance(manifest_hash, str)
    ):
        raise DatabaseError(
            f"Current release {release_id!r} has invalid stored metadata."
        )
    if hashlib.sha256(manifest_bytes).hexdigest() != manifest_hash:
        raise DatabaseError(
            f"Current release {release_id!r} manifest failed its integrity check."
        )
    try:
        manifest = parse_release_manifest(manifest_bytes)
    except ManifestError as error:
        raise DatabaseError(
            f"Current release {release_id!r} has an invalid manifest."
        ) from error
    if manifest.release_id != release_id or manifest.build_number != build_number:
        raise DatabaseError(
            f"Current release {release_id!r} metadata does not match its manifest."
        )
    return release_id, build_number, manifest
