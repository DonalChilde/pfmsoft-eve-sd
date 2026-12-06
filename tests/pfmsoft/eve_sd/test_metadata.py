"""Tests for rewrite-era SDE metadata parsing."""

import json
from datetime import UTC, datetime
from pathlib import Path

import pytest

from pfmsoft.eve_sd.errors import ManifestError, SchemaError
from pfmsoft.eve_sd.metadata import parse_record_schema, parse_release_manifest

EXAMPLE_MANIFEST = (
    Path(__file__).resolve().parents[3]
    / "dev"
    / "prompts"
    / "example-data"
    / "release-metadata.json"
)


def test_parse_release_manifest_example() -> None:
    """The checked-in release manifest parses with all 104 datasets."""
    manifest = parse_release_manifest(EXAMPLE_MANIFEST.read_bytes())

    assert manifest.release_id == "20261202T110648Z"
    assert manifest.build_number == 3772124
    assert manifest.release_date == datetime(2026, 12, 2, 11, 6, 48, tzinfo=UTC)
    assert len(manifest.tables) == 104
    assert manifest.tables["_changes"].version
    assert manifest.tables["types"].jsonl_url.endswith("/types.jsonl")
    assert manifest.tables["types"].schema_url.endswith("/types.schema.json")


@pytest.mark.parametrize(
    "payload",
    [
        b"not-json",
        b"[]",
        b'{"release": "r1"}',
        b'{"release": "r1", "buildNumber": true}',
    ],
)
def test_parse_release_manifest_rejects_invalid_input(payload: bytes) -> None:
    """Invalid or incomplete release manifests raise a domain error."""
    with pytest.raises(ManifestError):
        parse_release_manifest(payload)


def test_parse_record_schema_extracts_integer_key_and_published() -> None:
    """The schema parser identifies integer keys and publication indexing."""
    schema = parse_record_schema(
        json.dumps(
            {
                "type": "object",
                "x-sde-key": "typeID",
                "properties": {
                    "typeID": {"type": "integer"},
                    "published": {"type": "boolean"},
                },
            }
        )
    )

    assert schema.key_field == "typeID"
    assert schema.key_type == "integer"
    assert schema.has_published is True


def test_parse_record_schema_accepts_string_key_without_published() -> None:
    """The schema parser supports string keys without publication indexing."""
    schema = parse_record_schema(
        {
            "type": "object",
            "x-sde-key": "name",
            "properties": {"name": {"type": "string"}},
        }
    )

    assert schema.key_field == "name"
    assert schema.key_type == "string"
    assert schema.has_published is False


@pytest.mark.parametrize(
    "schema",
    [
        {},
        {"x-sde-key": "missing", "properties": {}},
        {"x-sde-key": "id", "properties": {"id": {"type": "number"}}},
        {
            "x-sde-key": "id",
            "properties": {
                "id": {"type": "integer"},
                "published": {"type": "string"},
            },
        },
        {
            "x-sde-key": "id",
            "properties": {"id": {"type": "integer"}, "published": None},
        },
    ],
)
def test_parse_record_schema_rejects_unsupported_declarations(
    schema: dict[str, object],
) -> None:
    """Missing and unsupported schema declarations raise a domain error."""
    with pytest.raises(SchemaError):
        parse_record_schema(schema)
