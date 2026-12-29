"""Public API for downloading and querying EVE Online static data.

The package exports the HTTP client, SQLite database facade, file store, typed
result models, manifest and record-schema parsers, and domain exceptions.
Release import and query operations are methods on :class:`SdeDatabase` and
:class:`SdeFileStore`; downloads and remote discovery are methods on
:class:`SdeClient`.
"""

from importlib.metadata import version

__author__ = "Chad Lowe"
__author_email__ = "pfmsoft.dev@gmail.com"
__app_name__ = "pfmsoft-eve-sd"
__version__ = version(__app_name__)
__license__ = "MIT"
__url__ = "https://github.com/DonalChilde/pfmsoft-eve-sd"
__description__ = "A CLI and API for Eve Online Static Data downloading and use."

from pfmsoft.eve_sd.client import SdeClient
from pfmsoft.eve_sd.database import SdeDatabase
from pfmsoft.eve_sd.errors import (
    DatabaseError,
    DatabaseFormatError,
    DatasetNotFoundError,
    DownloadError,
    IncompatibleSchemaError,
    InvalidRecordKeyError,
    ManifestError,
    ModelExerciseError,
    ReleaseImportError,
    ReleaseIntegrityError,
    ReleaseNotFoundError,
    RemoteError,
    RollbackError,
    SchemaError,
    SdeError,
    TenantMismatchError,
)
from pfmsoft.eve_sd.factories import (
    create_sde_client,
    init_sde_database,
    open_sde_database,
)
from pfmsoft.eve_sd.file_store import SdeFileStore
from pfmsoft.eve_sd.localization import LocalizedLanguage
from pfmsoft.eve_sd.metadata import parse_record_schema, parse_release_manifest
from pfmsoft.eve_sd.model_generation import (
    FileStoreExerciseSource,
    ModelExerciseFailure,
    ModelExerciseOptions,
    ModelExerciseReport,
    ModelExerciseSource,
    ModelExerciseSummary,
    ModelExerciseTrial,
    ModelFormat,
    ModelGenerationResult,
    SQLiteExerciseSource,
)
from pfmsoft.eve_sd.models import (
    DatasetFreshness,
    DatasetManifest,
    DatasetSummary,
    DownloadProgress,
    FreshnessReport,
    FreshnessStatus,
    ImportSummary,
    KeyType,
    RecordSchema,
    ReleaseManifest,
    ReleaseSummary,
    RemoteReleaseSummary,
    RetainReleaseRangeResult,
    RollbackResult,
    TenantSummary,
)

__all__ = [
    "DatabaseError",
    "DatabaseFormatError",
    "DatasetFreshness",
    "DatasetManifest",
    "DatasetNotFoundError",
    "DatasetSummary",
    "DownloadError",
    "DownloadProgress",
    "FileStoreExerciseSource",
    "FreshnessReport",
    "FreshnessStatus",
    "ImportSummary",
    "IncompatibleSchemaError",
    "InvalidRecordKeyError",
    "KeyType",
    "LocalizedLanguage",
    "ManifestError",
    "ModelExerciseError",
    "ModelExerciseFailure",
    "ModelExerciseOptions",
    "ModelExerciseReport",
    "ModelExerciseSource",
    "ModelExerciseSummary",
    "ModelExerciseTrial",
    "ModelFormat",
    "ModelGenerationResult",
    "RecordSchema",
    "ReleaseImportError",
    "ReleaseIntegrityError",
    "ReleaseManifest",
    "ReleaseNotFoundError",
    "ReleaseSummary",
    "RemoteError",
    "RemoteReleaseSummary",
    "RetainReleaseRangeResult",
    "RollbackError",
    "RollbackResult",
    "SQLiteExerciseSource",
    "SchemaError",
    "SdeClient",
    "SdeDatabase",
    "SdeError",
    "SdeFileStore",
    "TenantMismatchError",
    "TenantSummary",
    "create_sde_client",
    "init_sde_database",
    "open_sde_database",
    "parse_record_schema",
    "parse_release_manifest",
]
