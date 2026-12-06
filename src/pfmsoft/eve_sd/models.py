"""Typed values used by the rewrite-era eve-sd API."""

from dataclasses import dataclass
from datetime import datetime
from typing import Literal

KeyType = Literal["integer", "string"]
DownloadAssetType = Literal["jsonl", "schema"]
FreshnessStatus = Literal["added", "removed", "changed", "unchanged"]


@dataclass(frozen=True, slots=True)
class TenantSummary:
    """A remote SDE tenant and its service URL."""

    name: str
    tenant_url: str


@dataclass(frozen=True, slots=True)
class RemoteReleaseSummary:
    """A release available from the remote SDE service."""

    release_id: str
    release_url: str


@dataclass(frozen=True, slots=True)
class DownloadProgress:
    """Completion details for one downloaded release asset."""

    dataset: str
    asset_type: DownloadAssetType
    completed: int
    total: int


@dataclass(frozen=True, slots=True)
class ImportSummary:
    """Dataset changes made when importing a release snapshot."""

    release_id: str
    added: tuple[str, ...]
    changed: tuple[str, ...]
    reused: tuple[str, ...]
    removed: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class DatasetFreshness:
    """Local-to-remote change status for one dataset."""

    dataset: str
    status: FreshnessStatus
    local_version: str | None
    remote_version: str | None


@dataclass(frozen=True, slots=True)
class FreshnessReport:
    """Comparison of the local current release and remote latest."""

    local_release_id: str | None
    local_build_number: int | None
    remote_release_id: str
    remote_build_number: int
    is_empty: bool
    datasets: tuple[DatasetFreshness, ...]


@dataclass(frozen=True, slots=True)
class ReleaseSummary:
    """Metadata for one locally retained release."""

    release_id: str
    build_number: int
    release_date: datetime
    is_current: bool


@dataclass(frozen=True, slots=True)
class DatasetSummary:
    """Indexed dataset metadata associated with a release."""

    release_id: str
    name: str
    version: str
    key_field: str
    key_type: KeyType
    record_count: int
    schema_hash: str
    has_published: bool


@dataclass(frozen=True, slots=True)
class RollbackResult:
    """Release IDs before and after a successful rollback operation."""

    previous_release_id: str
    current_release_id: str


@dataclass(frozen=True, slots=True)
class RetainReleaseRangeResult:
    """Release range retained and orphaned data selected or removed."""

    dry_run: bool
    previous_current_release_id: str | None
    current_release_id: str
    oldest_release_id: str
    retained_release_ids: tuple[str, ...]
    removed_release_ids: tuple[str, ...]
    dataset_content_count: int
    schema_count: int


@dataclass(frozen=True, slots=True)
class DatasetManifest:
    """Manifest metadata needed to retrieve one dataset and its schema."""

    name: str
    version: str
    jsonl_url: str
    schema_url: str


@dataclass(frozen=True, slots=True)
class ReleaseManifest:
    """Parsed release metadata with its complete original JSON object."""

    release_id: str
    build_number: int
    release_date: datetime
    tables: dict[str, DatasetManifest]
    raw: dict[str, object]


@dataclass(frozen=True, slots=True)
class RecordSchema:
    """Schema fields used to index and query a dataset's records."""

    key_field: str
    key_type: KeyType
    has_published: bool
    raw: dict[str, object]
