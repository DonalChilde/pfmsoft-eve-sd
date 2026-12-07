"""Shared storage-source protocol for model generation and exercising."""

from collections.abc import Sequence
from pathlib import Path
from typing import TYPE_CHECKING, Protocol

from pfmsoft.eve_sd.models import DatasetSummary, ReleaseManifest

if TYPE_CHECKING:
    from pfmsoft.eve_sd.file_store.store import FileDatasetSummary


class ModelSource(Protocol):
    """Storage operations required by shared model-generation workflows."""

    path: Path
    tenant: str

    def get_release(self, release: str | None = None) -> ReleaseManifest:
        """Return metadata for the selected release."""
        ...

    def list_datasets(
        self, release: str | None = None
    ) -> Sequence[DatasetSummary | FileDatasetSummary]:
        """Return dataset metadata for the selected release."""
        ...

    def get_schema(
        self, dataset: str, *, release: str | None = None
    ) -> dict[str, object]:
        """Return the decoded schema for a dataset."""
        ...
