"""Typed values exchanged by the SDE client, database API, and CLI.

These are public dataclasses rather than msgspec wire structs. Their stable
Python-facing names and snake_case attributes are independent of upstream JSON
field names; manifest ``raw`` mappings preserve fields not modeled here.
"""

from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Literal

KeyType = Literal["integer", "string"]
"""Record-key types supported by the SQLite index."""
DownloadAssetType = Literal["jsonl", "schema"]
"""Asset kinds reported by download progress callbacks."""
FreshnessStatus = Literal["added", "removed", "changed", "unchanged"]
"""Local-to-remote dataset status; it describes data versions, not schemas."""
ModelFormat = Literal["typeddict", "dataclass", "msgspec"]
"""Supported generated model package formats."""


@dataclass(frozen=True, slots=True)
class ModelExerciseOptions:
    """Opt into complete dataset retrieval and verification after generation."""

    repeats: int = 1

    def __post_init__(self) -> None:
        """Reject repeat counts that cannot describe complete trials."""
        if type(self.repeats) is not int or self.repeats < 1:
            raise ValueError("Exercise repeats must be a positive integer.")


@dataclass(frozen=True, slots=True)
class ModelExerciseFailure:
    """One failed stage; absent selectors indicate a source-wide failure."""

    dataset: str | None
    format: ModelFormat | None
    trial: int | None
    stage: str
    message: str
    key: int | str | None = None


@dataclass(frozen=True, slots=True)
class ModelExerciseTrial:
    """A comparison whose timings/count describe only successful full reads."""

    dataset: str
    format: ModelFormat
    trial: int
    status: Literal["passed", "failed", "blocked"]
    record_count: int | None = None
    raw_seconds: float | None = None
    converted_seconds: float | None = None


@dataclass(frozen=True, slots=True)
class ModelExerciseSummary:
    """Median full-selection totals, excluding incomplete or failed trials."""

    format: ModelFormat
    complete_trials: int
    raw_median_seconds: float | None
    converted_median_seconds: float | None


@dataclass(frozen=True, slots=True)
class ModelExerciseReport:
    """Versioned results for a pinned database release and schema selection."""

    schema_version: int
    database: str
    tenant: str
    release_id: str
    build_number: int
    release_date: str
    datasets: tuple[str, ...]
    schema_hashes: dict[str, str]
    formats: tuple[ModelFormat, ...]
    repeats: int
    generation_seconds: float
    python: str
    platform: str
    sqlite: str
    msgspec_version: str
    method: str
    success: bool
    trials: tuple[ModelExerciseTrial, ...]
    failures: tuple[ModelExerciseFailure, ...]
    summaries: tuple[ModelExerciseSummary, ...]


@dataclass(frozen=True, slots=True)
class ModelGenerationResult:
    """Files generated from one retained release."""

    release_id: str
    output: Path
    formats: tuple[ModelFormat, ...]
    files: tuple[Path, ...]
    warnings: tuple[str, ...] = ()
    exercise_report: ModelExerciseReport | None = None
    exercise_report_path: Path | None = None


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
    """Completion details for one successfully downloaded release asset.

    ``completed`` is the one-based count of completed assets in the current
    operation, and ``total`` includes both JSONL and schema assets scheduled
    for that operation.
    """

    dataset: str
    asset_type: DownloadAssetType
    completed: int
    total: int


@dataclass(frozen=True, slots=True)
class ImportSummary:
    """Dataset membership and data-version changes for one imported release.

    ``added`` and ``removed`` are membership changes. ``changed`` means a
    dataset present in both snapshots has a different upstream version;
    ``reused`` means the version is the same. These are sorted dataset names,
    not record-level differences.
    """

    release_id: str
    added: tuple[str, ...]
    changed: tuple[str, ...]
    reused: tuple[str, ...]
    removed: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class DatasetFreshness:
    """Local-to-remote data-version status for one dataset.

    Missing local or remote versions indicate the dataset is absent from that
    snapshot. ``unchanged`` compares upstream data versions only and makes no
    claim that the JSON schemas are identical.
    """

    dataset: str
    status: FreshnessStatus
    local_version: str | None
    remote_version: str | None


@dataclass(frozen=True, slots=True)
class FreshnessReport:
    """Metadata comparison between local current and remote latest releases.

    ``is_empty`` distinguishes an uninitialized database from a matching
    snapshot; when true, both local release fields are ``None``. ``datasets``
    describes data membership and version changes only.
    """

    local_release_id: str | None
    local_build_number: int | None
    remote_release_id: str
    remote_build_number: int
    is_empty: bool
    datasets: tuple[DatasetFreshness, ...]


@dataclass(frozen=True, slots=True)
class ReleaseSummary:
    """Metadata for one locally retained release, ordered by release time."""

    release_id: str
    build_number: int
    release_date: datetime
    is_current: bool


@dataclass(frozen=True, slots=True)
class DatasetSummary:
    """Index metadata for one dataset in one release snapshot.

    ``record_count`` counts indexed records. ``key_field`` and ``key_type``
    describe the supported lookup key, while ``schema_hash`` identifies the
    full stored upstream schema. ``has_published`` indicates whether a
    boolean publication index is populated for this dataset.
    """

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
    """Result of previewing or applying release-range retention.

    Release ID tuples are newest-first. The two counts report dataset-content
    identities and schemas that are unreferenced by the retained range; on a
    dry run these are the items that would be garbage-collected.
    """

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
    """Parsed release metadata plus the complete original manifest object.

    ``release_date`` is normalized to UTC. ``tables`` contains only the JSONL
    data and schema URLs used by this client; ``raw`` preserves the full
    upstream object, including unrecognized or future fields.
    """

    release_id: str
    build_number: int
    release_date: datetime
    tables: dict[str, DatasetManifest]
    raw: dict[str, object]


@dataclass(frozen=True, slots=True)
class RecordSchema:
    """The subset of an upstream schema needed for database indexing.

    eve-sd does not validate records against general JSON Schema rules. It
    reads the declared key field and type plus an optional boolean
    ``published`` property; ``raw`` retains the full schema object.
    """

    key_field: str
    key_type: KeyType
    has_published: bool
    raw: dict[str, object]
