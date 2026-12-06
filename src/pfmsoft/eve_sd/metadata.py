"""Parsing and validation for SDE release manifests and record schemas."""

import json
from collections.abc import Mapping
from datetime import UTC, datetime
from typing import cast

from pfmsoft.eve_sd.errors import ManifestError, SchemaError
from pfmsoft.eve_sd.models import (
    DatasetManifest,
    KeyType,
    RecordSchema,
    ReleaseManifest,
)

JsonObject = dict[str, object]


def parse_release_manifest(
    content: bytes | str | Mapping[str, object],
) -> ReleaseManifest:
    """Parse the manifest fields required to identify and retrieve a release.

    Args:
        content: Encoded JSON or a decoded manifest object.

    Returns:
        Parsed release metadata, including the complete original object.

    Raises:
        ManifestError: If required metadata or dataset URLs are invalid.
    """
    manifest = _decode_object(content, error_type=ManifestError, label="manifest")
    release_id = _required_string(manifest, "release", ManifestError, "manifest")
    build_number = manifest.get("buildNumber")
    if not isinstance(build_number, int) or isinstance(build_number, bool):
        raise ManifestError("Manifest field 'buildNumber' must be an integer.")
    if build_number < 0:
        raise ManifestError("Manifest field 'buildNumber' must be non-negative.")

    release_date_value = _required_string(
        manifest, "releaseDate", ManifestError, "manifest"
    )
    try:
        parsed_date = datetime.fromisoformat(release_date_value.replace("Z", "+00:00"))
    except ValueError as error:
        raise ManifestError(
            f"Manifest field 'releaseDate' is not a valid ISO-8601 datetime: "
            f"{release_date_value!r}."
        ) from error
    if parsed_date.tzinfo is None or parsed_date.utcoffset() is None:
        raise ManifestError("Manifest field 'releaseDate' must include a timezone.")

    tables_value = manifest.get("tables")
    if not isinstance(tables_value, Mapping):
        raise ManifestError("Manifest field 'tables' must be an object.")

    tables: dict[str, DatasetManifest] = {}
    for name, table_value in tables_value.items():
        if not isinstance(name, str) or not name:
            raise ManifestError("Manifest dataset names must be non-empty strings.")
        if not isinstance(table_value, Mapping):
            raise ManifestError(f"Manifest dataset {name!r} must be an object.")
        version = _required_string(
            table_value, "version", ManifestError, f"dataset {name!r}"
        )
        jsonl_value = table_value.get("jsonl")
        if not isinstance(jsonl_value, Mapping):
            raise ManifestError(f"Manifest dataset {name!r} has no JSONL metadata.")
        jsonl_url = _required_string(
            jsonl_value, "url", ManifestError, f"dataset {name!r} JSONL metadata"
        )
        schema_url = _required_string(
            jsonl_value,
            "recordSchemaUrl",
            ManifestError,
            f"dataset {name!r} JSONL metadata",
        )
        tables[name] = DatasetManifest(
            name=name,
            version=version,
            jsonl_url=jsonl_url,
            schema_url=schema_url,
        )

    return ReleaseManifest(
        release_id=release_id,
        build_number=build_number,
        release_date=parsed_date.astimezone(UTC),
        tables=tables,
        raw=manifest,
    )


def parse_record_schema(
    content: bytes | str | Mapping[str, object],
) -> RecordSchema:
    """Read the key and publication declarations used by the database index.

    Args:
        content: Encoded JSON or a decoded record schema object.

    Returns:
        The schema's key field, supported key type, and publication declaration.

    Raises:
        SchemaError: If the schema omits or uses unsupported index metadata.
    """
    schema = _decode_object(content, error_type=SchemaError, label="record schema")
    key_field = schema.get("x-sde-key")
    if not isinstance(key_field, str) or not key_field:
        raise SchemaError("Record schema must declare a non-empty 'x-sde-key'.")

    properties = schema.get("properties")
    if not isinstance(properties, Mapping):
        raise SchemaError("Record schema must declare an object-valued 'properties'.")
    key_property = properties.get(key_field)
    if not isinstance(key_property, Mapping):
        raise SchemaError(
            f"Record schema key field {key_field!r} is missing from 'properties'."
        )
    key_type_value = key_property.get("type")
    if key_type_value not in ("integer", "string"):
        raise SchemaError(
            f"Record schema key field {key_field!r} must have type "
            "'integer' or 'string'."
        )

    has_published = "published" in properties
    published_property = properties.get("published")
    if has_published and (
        not isinstance(published_property, Mapping)
        or published_property.get("type") != "boolean"
    ):
        raise SchemaError(
            "Record schema property 'published' must have type 'boolean'."
        )

    return RecordSchema(
        key_field=key_field,
        key_type=cast(KeyType, key_type_value),
        has_published=has_published,
        raw=schema,
    )


def _decode_object(
    content: bytes | str | Mapping[str, object],
    *,
    error_type: type[ManifestError] | type[SchemaError],
    label: str,
) -> JsonObject:
    """Decode JSON input and require a top-level object."""
    if isinstance(content, Mapping):
        if not all(isinstance(key, str) for key in content):
            raise error_type(f"The {label} must use string object keys.")
        return dict(content)
    try:
        decoded = json.loads(content)
    except (UnicodeDecodeError, json.JSONDecodeError, TypeError) as error:
        raise error_type(f"The {label} is not valid JSON.") from error
    if not isinstance(decoded, dict):
        raise error_type(f"The {label} must be a JSON object.")
    return decoded


def _required_string(
    value: Mapping[str, object],
    key: str,
    error_type: type[ManifestError],
    label: str,
) -> str:
    """Return a required non-empty string from a metadata object."""
    field = value.get(key)
    if not isinstance(field, str) or not field:
        raise error_type(f"{label} field {key!r} must be a non-empty string.")
    return field
