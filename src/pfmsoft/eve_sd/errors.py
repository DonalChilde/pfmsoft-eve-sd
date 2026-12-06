"""Domain exceptions for the rewrite-era eve-sd API."""


class SdeError(Exception):
    """Base exception for eve-sd operations."""


class ManifestError(SdeError):
    """A release manifest is malformed or incomplete."""


class SchemaError(SdeError):
    """A record schema does not declare supported index metadata."""


class RemoteError(SdeError):
    """A remote service response is invalid or could not be retrieved."""


class DownloadError(RemoteError):
    """A release asset could not be downloaded."""


class ReleaseImportError(SdeError):
    """A downloaded release is incomplete or invalid for import."""


class UpstreamInconsistencyError(ReleaseImportError):
    """A dataset version conflicts with content already stored locally."""


class IncompatibleSchemaError(ReleaseImportError):
    """A schema change conflicts with indexes for reused dataset content."""


class DatabaseError(SdeError):
    """A database operation failed."""


class DatabaseFormatError(DatabaseError):
    """A database does not use a supported eve-sd format."""


class TenantMismatchError(DatabaseError):
    """A database is bound to a different tenant."""
