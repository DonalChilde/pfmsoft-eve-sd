"""Parsing and validation for SDE manifests, service listings, and schemas.

Known upstream JSON shapes are declared as private msgspec wire structs and
converted to the public dataclasses in ``models``. Unknown fields in manifests
and service responses are tolerated to allow upstream additions; the complete
manifest object is retained for storage and round-tripping. Record schemas are
not fully validated as JSON Schema: only the key and optional publication
index declarations used by the database are checked.
"""

from collections.abc import Mapping
from datetime import UTC, datetime
from typing import Annotated, cast

import msgspec
from msgspec import Meta, Struct, field

from pfmsoft.eve_sd.codecs import METADATA_DECODER
from pfmsoft.eve_sd.errors import ManifestError, RemoteError, SchemaError
from pfmsoft.eve_sd.models import (
    DatasetManifest,
    KeyType,
    RecordSchema,
    ReleaseManifest,
    RemoteReleaseSummary,
    TenantSummary,
)

JsonObject = dict[str, object]
NonEmptyStr = Annotated[str, Meta(min_length=1)]


# Wire structs mirror upstream JSON; unknown fields are ignored so that
# upstream additions do not break parsing.
class _JsonlAssetWire(Struct, frozen=True):
    """Required upstream URLs for one dataset's JSONL and record schema."""

    url: NonEmptyStr
    record_schema_url: NonEmptyStr = field(name="recordSchemaUrl")


class _TableWire(Struct, frozen=True):
    """Manifest fields used to download one dataset."""

    version: NonEmptyStr
    jsonl: _JsonlAssetWire


class _ManifestWire(Struct, frozen=True, rename="camel"):
    """Required typed subset of a release manifest; extra fields are ignored."""

    release: NonEmptyStr
    build_number: Annotated[int, Meta(ge=0)]
    release_date: Annotated[datetime, Meta(tz=True)]
    tables: dict[NonEmptyStr, _TableWire]


class _TenantWire(Struct, frozen=True, rename="camel"):
    """Required service fields for one tenant listing entry."""

    name: NonEmptyStr
    tenant_url: NonEmptyStr


class _TenantListWire(Struct, frozen=True):
    """Typed service-root response envelope."""

    tenants: list[_TenantWire]


class _ReleaseWire(Struct, frozen=True, rename="camel"):
    """Required service fields for one retained release listing entry."""

    release: NonEmptyStr
    release_url: NonEmptyStr


class _ReleaseListWire(Struct, frozen=True):
    """Typed tenant-release response envelope."""

    releases: list[_ReleaseWire]


_TENANT_LIST_DECODER = msgspec.json.Decoder(_TenantListWire)
_RELEASE_LIST_DECODER = msgspec.json.Decoder(_ReleaseListWire)


def parse_release_manifest(
    content: bytes | str | Mapping[str, object],
) -> ReleaseManifest:
    """Parse the manifest fields required to identify and retrieve a release.

    Args:
        content: Encoded JSON or a decoded manifest object.

    Returns:
        Parsed release metadata, including the complete original object.

    Raises:
        ManifestError: If JSON is malformed or the required manifest fields
            are missing or invalid.
    """
    manifest = _decode_object(content, error_type=ManifestError, label="manifest")
    try:
        wire = msgspec.convert(manifest, _ManifestWire)
    except msgspec.ValidationError as error:
        raise ManifestError(f"Invalid manifest: {error}") from error
    return ReleaseManifest(
        release_id=wire.release,
        build_number=wire.build_number,
        release_date=wire.release_date.astimezone(UTC),
        tables={
            name: DatasetManifest(
                name=name,
                version=table.version,
                jsonl_url=table.jsonl.url,
                schema_url=table.jsonl.record_schema_url,
            )
            for name, table in wire.tables.items()
        },
        raw=manifest,
    )


def parse_tenant_list(content: bytes) -> list[TenantSummary]:
    """Parse the service root's tenant listing.

    Args:
        content: Raw response bytes from the service root endpoint.

    Returns:
        Validated tenant names and URLs.

    Raises:
        RemoteError: If JSON is malformed or a required field is missing or
            invalid.
    """
    wire = _decode_listing(content, _TENANT_LIST_DECODER, label="tenant list")
    return [
        TenantSummary(name=tenant.name, tenant_url=tenant.tenant_url)
        for tenant in wire.tenants
    ]


def parse_release_list(content: bytes) -> list[RemoteReleaseSummary]:
    """Parse a tenant's release listing.

    Args:
        content: Raw response bytes from a tenant release-list endpoint.

    Returns:
        Validated release IDs and their service URLs.

    Raises:
        RemoteError: If JSON is malformed or a required field is missing or
            invalid.
    """
    wire = _decode_listing(content, _RELEASE_LIST_DECODER, label="release list")
    return [
        RemoteReleaseSummary(
            release_id=release.release, release_url=release.release_url
        )
        for release in wire.releases
    ]


def parse_record_schema(
    content: bytes | str | Mapping[str, object],
) -> RecordSchema:
    """Read the key and publication declarations used by the database index.

    Args:
        content: Encoded JSON or a decoded record schema object.

    Returns:
        The schema's key field, supported key type, and publication declaration.

    Raises:
        SchemaError: If the object is malformed or its key or publication
            declarations cannot be represented by the database indexes.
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
        return METADATA_DECODER.decode(content)
    except msgspec.ValidationError as error:
        raise error_type(f"The {label} must be a JSON object.") from error
    except (msgspec.DecodeError, TypeError) as error:
        raise error_type(f"The {label} is not valid JSON.") from error


def _decode_listing[T](
    content: bytes, decoder: msgspec.json.Decoder[T], *, label: str
) -> T:
    """Decode and validate a service listing response."""
    try:
        return decoder.decode(content)
    except msgspec.ValidationError as error:
        raise RemoteError(f"Invalid {label} response: {error}") from error
    except msgspec.DecodeError as error:
        raise RemoteError(f"The {label} response is not valid JSON.") from error
