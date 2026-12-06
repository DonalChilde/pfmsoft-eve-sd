"""Public API for downloading and querying EVE Online static data."""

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
    DownloadError,
    IncompatibleSchemaError,
    ManifestError,
    ReleaseImportError,
    RemoteError,
    SchemaError,
    SdeError,
    TenantMismatchError,
    UpstreamInconsistencyError,
)
from pfmsoft.eve_sd.metadata import parse_record_schema, parse_release_manifest
from pfmsoft.eve_sd.models import (
    DatasetFreshness,
    DatasetManifest,
    DownloadProgress,
    FreshnessReport,
    FreshnessStatus,
    ImportSummary,
    KeyType,
    RecordSchema,
    ReleaseManifest,
    RemoteReleaseSummary,
    TenantSummary,
)

__all__ = [
    "DatabaseError",
    "DatabaseFormatError",
    "DatasetManifest",
    "DatasetFreshness",
    "DownloadError",
    "DownloadProgress",
    "FreshnessReport",
    "FreshnessStatus",
    "ImportSummary",
    "IncompatibleSchemaError",
    "KeyType",
    "ManifestError",
    "RemoteError",
    "RemoteReleaseSummary",
    "ReleaseImportError",
    "RecordSchema",
    "ReleaseManifest",
    "SdeClient",
    "SchemaError",
    "SdeDatabase",
    "SdeError",
    "TenantSummary",
    "TenantMismatchError",
    "UpstreamInconsistencyError",
    "parse_record_schema",
    "parse_release_manifest",
]
