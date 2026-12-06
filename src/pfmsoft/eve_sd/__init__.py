"""Public API for downloading and querying EVE Online static data."""

from importlib.metadata import version

from pfmsoft.eve_sd.database import SdeDatabase
from pfmsoft.eve_sd.errors import (
    DatabaseError,
    DatabaseFormatError,
    ManifestError,
    SchemaError,
    SdeError,
    TenantMismatchError,
)
from pfmsoft.eve_sd.metadata import parse_record_schema, parse_release_manifest
from pfmsoft.eve_sd.models import (
    DatasetManifest,
    KeyType,
    RecordSchema,
    ReleaseManifest,
)

__author__ = "Chad Lowe"
__author_email__ = "pfmsoft.dev@gmail.com"
__app_name__ = "pfmsoft-eve-sd"
__version__ = version(__app_name__)
__license__ = "MIT"
__url__ = "https://github.com/DonalChilde/pfmsoft-eve-sd"
__description__ = "A CLI and API for Eve Online Static Data downloading and use."

__all__ = [
    "DatabaseError",
    "DatabaseFormatError",
    "DatasetManifest",
    "KeyType",
    "ManifestError",
    "RecordSchema",
    "ReleaseManifest",
    "SchemaError",
    "SdeDatabase",
    "SdeError",
    "TenantMismatchError",
    "parse_record_schema",
    "parse_release_manifest",
]
