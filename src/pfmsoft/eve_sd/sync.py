"""Incrementally synchronize the remote latest release into a local database.

Only JSONL for missing dataset/version pairs is downloaded; the release
manifest and schemas are fetched for every sync. A private staging directory
is used and always removed. The database is changed only after the complete
release is validated and ready for atomic publication.
"""

from __future__ import annotations

import sqlite3
from collections.abc import Callable
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import TYPE_CHECKING

from pfmsoft.eve_sd.errors import DatabaseError, TenantMismatchError
from pfmsoft.eve_sd.importer import import_sync_release
from pfmsoft.eve_sd.models import DownloadProgress, ImportSummary
from pfmsoft.eve_sd.settings import LATEST

if TYPE_CHECKING:
    from pfmsoft.eve_sd.client import SdeClient
    from pfmsoft.eve_sd.database import SdeDatabase


def sync_database(
    database: SdeDatabase,
    client: SdeClient,
    *,
    progress: Callable[[DownloadProgress], None] | None = None,
) -> ImportSummary:
    """Fetch latest and atomically publish it, downloading only missing data.

    The database and client must be bound to the same tenant. The optional
    callback reports each downloaded asset; callers such as the CLI may omit
    it when they need machine-readable output without progress messages.
    """
    if database.tenant != client.tenant:
        raise TenantMismatchError(
            f"Database tenant is {database.tenant!r}, not client tenant "
            f"{client.tenant!r}."
        )

    manifest_bytes, manifest = client._fetch_release_manifest(LATEST)
    try:
        stored_versions = set(
            database.connection.execute(
                "SELECT dataset_name, data_version FROM dataset_content"
            )
        )
    except sqlite3.Error as error:
        raise DatabaseError(
            "Could not inspect stored dataset versions before sync."
        ) from error
    data_names = {
        dataset_name
        for dataset_name, dataset in manifest.tables.items()
        if (dataset_name, dataset.version) not in stored_versions
    }

    with TemporaryDirectory(prefix="eve-sd-sync-") as path:
        release_dir = client._download_sync_release(
            Path(path),
            manifest_bytes,
            manifest,
            data_names=data_names,
            progress=progress,
        )
        return import_sync_release(database, release_dir)
