"""Domain exceptions for the rewrite-era eve-sd API."""


class SdeError(Exception):
    """Base exception for eve-sd operations."""


class ManifestError(SdeError):
    """A release manifest is malformed or incomplete."""


class SchemaError(SdeError):
    """A record schema does not declare supported index metadata."""


class DatabaseError(SdeError):
    """A database operation failed."""


class DatabaseFormatError(DatabaseError):
    """A database does not use a supported eve-sd format."""


class TenantMismatchError(DatabaseError):
    """A database is bound to a different tenant."""
