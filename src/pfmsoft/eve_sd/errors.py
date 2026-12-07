"""Domain exceptions raised by the rewrite-era eve-sd API.

All expected library errors derive from :class:`SdeError`. The subclasses
separate invalid upstream data, download/import failures, and database
integrity/selection failures so callers can handle a specific condition or
report all expected operation errors at the CLI boundary.
"""

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from pfmsoft.eve_sd.model_generation.models import (
        ModelExerciseReport,
        ModelGenerationResult,
    )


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


class IncompatibleSchemaError(ReleaseImportError):
    """A schema change conflicts with indexes for reused dataset content."""


class DatabaseError(SdeError):
    """A database operation failed."""


class DatabaseFormatError(DatabaseError):
    """A database does not use a supported eve-sd format."""


class ReleaseNotFoundError(DatabaseError):
    """A requested release is not retained in the database."""


class DatasetNotFoundError(DatabaseError):
    """A requested dataset is not present in the selected release."""


class InvalidRecordKeyError(DatabaseError):
    """A record key has the wrong type or is outside SQLite's integer range."""


class RollbackError(DatabaseError):
    """A requested release cannot be activated as the current snapshot."""


class ReleaseIntegrityError(DatabaseError):
    """A retained release or its referenced content is incomplete or corrupt."""


class TenantMismatchError(DatabaseError):
    """A database is bound to a different tenant."""


class FileStoreError(SdeError):
    """A directory-backed file-store operation failed."""


class FileStoreFormatError(FileStoreError):
    """A file store has an unsupported or malformed on-disk format."""


class FileStoreIntegrityError(FileStoreError):
    """A file-store release or asset is missing or fails integrity checks."""


class FileStoreNotFoundError(FileStoreError):
    """A requested release or dataset is not present in the file store."""


class FileStoreTenantMismatchError(FileStoreError):
    """A file store is bound to a different tenant."""


class ModelExerciseError(SdeError):
    """Generated files were preserved, but exercising found failures."""

    def __init__(
        self, *, result: ModelGenerationResult, report: ModelExerciseReport
    ) -> None:
        """Expose the completed diagnostic report and generation result."""
        self.result = result
        self.report = report
        super().__init__(
            f"Model exercising found {len(report.failures)} failure(s). "
            f"Generated files were preserved. Report: {result.exercise_report_path}"
        )
