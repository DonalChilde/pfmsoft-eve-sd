"""Compare local current data versions with the remote latest manifest.

Freshness is a metadata comparison, not a sync or integrity repair. It checks
dataset membership and upstream data versions only; it does not compare
schemas or record content. An empty local database is represented explicitly.
"""

from __future__ import annotations

import hashlib
import sqlite3
from typing import TYPE_CHECKING

from pfmsoft.eve_sd.errors import (
    DatabaseError,
    ManifestError,
    TenantMismatchError,
)
from pfmsoft.eve_sd.metadata import parse_release_manifest
from pfmsoft.eve_sd.models import (
    DatasetFreshness,
    FreshnessReport,
    ReleaseManifest,
)

if TYPE_CHECKING:
    from pfmsoft.eve_sd.client import SdeClient
    from pfmsoft.eve_sd.database import SdeDatabase


def compare_freshness(
    database: SdeDatabase,
    client: SdeClient,
) -> FreshnessReport:
    """Fetch remote latest and classify local-to-remote dataset changes.

    The client and database must use the same tenant. ``added`` and ``removed``
    indicate membership changes; ``changed`` and ``unchanged`` compare data
    versions. The remote schema is not compared, so ``unchanged`` does not
    guarantee schema equivalence.

    Args:
        database: Open database whose current release is inspected.
        client: Client configured for the same tenant.

    Returns:
        Local/remote release metadata and sorted per-dataset statuses.

    Raises:
        TenantMismatchError: If database and client tenants differ.
        RemoteError: If latest metadata cannot be fetched or parsed.
        DatabaseError: If stored current-release metadata is invalid.
    """
    if database.tenant != client.tenant:
        raise TenantMismatchError(
            f"Database tenant is {database.tenant!r}, not client tenant "
            f"{client.tenant!r}."
        )

    local_release_id, local_build_number, local_manifest = _load_current_manifest(
        database
    )
    remote_manifest = client.get_release()
    datasets = _compare_datasets(local_manifest, remote_manifest)
    return FreshnessReport(
        local_release_id=local_release_id,
        local_build_number=local_build_number,
        remote_release_id=remote_manifest.release_id,
        remote_build_number=remote_manifest.build_number,
        is_empty=local_release_id is None,
        datasets=datasets,
    )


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


def _compare_datasets(
    local: ReleaseManifest | None,
    remote: ReleaseManifest,
) -> tuple[DatasetFreshness, ...]:
    """Classify local-to-remote dataset membership and version changes."""
    local_tables = {} if local is None else local.tables
    names = sorted(local_tables.keys() | remote.tables.keys())
    changes: list[DatasetFreshness] = []
    for name in names:
        local_table = local_tables.get(name)
        remote_table = remote.tables.get(name)
        if local_table is None:
            status = "added"
        elif remote_table is None:
            status = "removed"
        elif local_table.version == remote_table.version:
            status = "unchanged"
        else:
            status = "changed"
        changes.append(
            DatasetFreshness(
                dataset=name,
                status=status,
                local_version=None if local_table is None else local_table.version,
                remote_version=None if remote_table is None else remote_table.version,
            )
        )
    return tuple(changes)
