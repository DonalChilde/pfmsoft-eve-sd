"""Typed values used by the rewrite-era eve-sd API."""

from dataclasses import dataclass
from datetime import datetime
from typing import Literal

KeyType = Literal["integer", "string"]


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
