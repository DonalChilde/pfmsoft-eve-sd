"""Tests for schema-driven model package generation."""

import importlib
import sys
from collections.abc import Iterator
from copy import deepcopy
from pathlib import Path
from typing import Any, get_args

import pytest

from pfmsoft.eve_sd import SdeDatabase
from pfmsoft.eve_sd.model_render import render_models
from pfmsoft.eve_sd.model_schema import SchemaParser
from tests.pfmsoft.eve_sd.test_database_queries import _write_release  # pyright: ignore[reportPrivateUsage]

LOCALIZED: dict[str, object] = {
    "type": "object",
    "properties": {"en": {"type": "string"}, "de": {"type": "string"}},
    "required": ["en"],
    "additionalProperties": False,
}
SCHEMA: dict[str, object] = {
    "type": "object",
    "x-sde-key": "id",
    "properties": {
        "id": {"type": "integer"},
        "name": {"$ref": "#/$defs/Localized"},
        "status": {
            "type": "integer",
            "enum": [0, 1],
            "x-enum-varnames": ["inactive", "active"],
        },
        "note": {"type": ["string", "null"]},
        "aliases": {"type": "array", "items": {"$ref": "#/$defs/Localized"}},
        "scores": {"type": "object", "additionalProperties": {"type": "number"}},
    },
    "required": ["id", "name", "status"],
    "additionalProperties": False,
    "$defs": {"Localized": LOCALIZED},
}


@pytest.fixture
def imported_database(tmp_path: Path) -> Iterator[SdeDatabase]:
    """Create a database with two datasets that share a nested schema."""
    release = _write_release(
        tmp_path,
        release_id="release-1",
        release_date="2026-12-01T11:07:01Z",
        tables={
            "types": (
                "v1",
                SCHEMA,
                [
                    {
                        "id": 1,
                        "name": {"en": "one"},
                        "status": 1,
                        "note": None,
                        "aliases": [{"en": "alias"}],
                        "scores": {"23": 1, "24": 1.5},
                    }
                ],
            ),
            "groups": (
                "v1",
                SCHEMA,
                [{"id": 2, "name": {"en": "group"}, "status": 0}],
            ),
        },
    )
    database = SdeDatabase.create(tmp_path / "sde.db", tenant="test")
    database.import_release(release)
    yield database
    database.close()


def test_generate_packages_and_convert_records(
    imported_database: SdeDatabase, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """All formats share models and convert records via dataset-named functions."""
    output = tmp_path / "generated"
    result = imported_database.generate_models(
        output=output, formats=("typeddict", "dataclass", "msgspec")
    )
    assert result.release_id == "release-1"
    assert len(result.files) == 9
    monkeypatch.setattr(sys, "path", [str(output), *sys.path])

    for format_name in ("typeddict", "dataclass", "msgspec"):
        package = f"eve_sde_{format_name}"
        model_source = (output / package / "models.py").read_text(encoding="utf-8")
        assert model_source.count("class Localized") == 1
        models: Any = importlib.import_module(f"{package}.models")
        converters: Any = importlib.import_module(f"{package}.converters")
        record: Any = imported_database.get_record(
            "types", 1, converter=converters.types
        )
        assert record is not None
        if format_name == "typeddict":
            assert record["name"]["en"] == "one"
            assert record["status"] is models.types_Status.active
            assert record["note"] is None
            assert record["aliases"][0]["en"] == "alias"
            assert record["scores"] == {"23": 1, "24": 1.5}
            assert "note" not in converters.groups(
                {"id": 2, "name": {"en": "group"}, "status": 0}
            )
        else:
            assert record.name.en == "one"
            assert record.status is models.types_Status.active
            assert record.note is None
            assert record.aliases[0].en == "alias"
            assert record.scores == {"23": 1, "24": 1.5}
            assert (
                converters.groups({"id": 2, "name": {"en": "group"}, "status": 0}).note
                is not None
            )
        with pytest.raises((TypeError, ValueError)):
            converters.types({"id": 1, "name": {"en": "x", "extra": 1}, "status": 0})


def test_generation_preflight_and_overwrite(
    imported_database: SdeDatabase, tmp_path: Path
) -> None:
    """Invalid generation and overwrite refusal do not change existing files."""
    output = tmp_path / "generated"
    result = imported_database.generate_models(output=output, formats=("dataclass",))
    originals = {path: path.read_bytes() for path in result.files}
    with pytest.raises(FileExistsError):
        imported_database.generate_models(output=output, formats=("dataclass",))
    with pytest.raises(ValueError, match="missing"):
        imported_database.generate_models(
            output=output, formats=("dataclass",), datasets=("missing",), overwrite=True
        )
    assert {path: path.read_bytes() for path in result.files} == originals
    other = output / "eve_sde_dataclass" / "user-file.txt"
    other.write_text("keep", encoding="utf-8")
    repeated = imported_database.generate_models(
        output=output, formats=("dataclass",), overwrite=True
    )
    assert {path: path.read_bytes() for path in repeated.files} == originals
    assert other.read_text(encoding="utf-8") == "keep"


def test_unsupported_schema_rejected_before_writing(
    imported_database: SdeDatabase, tmp_path: Path
) -> None:
    """Unsupported schema keywords fail with dataset and schema location."""
    schema = dict(SCHEMA)
    schema["patternProperties"] = {"^x": {"type": "string"}}
    release = _write_release(
        tmp_path,
        release_id="release-2",
        release_date="2026-12-02T11:06:48Z",
        tables={"types": ("v2", schema, [{"id": 2, "name": {"en": "x"}, "status": 0}])},
    )
    imported_database.import_release(release)
    output = tmp_path / "generated"
    with pytest.raises(ValueError, match=r"types.*patternProperties"):
        imported_database.generate_models(output=output, formats=("msgspec",))
    assert not output.exists()
    historical = imported_database.generate_models(
        output=output, formats=("msgspec",), release="release-1"
    )
    assert historical.release_id == "release-1"


@pytest.mark.parametrize(
    ("field", "message"),
    [
        ({"type": "string", "format": "hostname"}, "format"),
        ({"type": "integer", "enum": ["wrong"]}, "enum"),
        ({"$ref": "#/$defs/Missing"}, "unresolved reference"),
        (
            {"anyOf": [{"type": "string"}, {"type": "null"}], "type": "integer"},
            "union",
        ),
        ({"type": "string", "items": {"type": "integer"}}, "items"),
        ({"$ref": "#/$defs/Invalid~2name"}, "invalid reference"),
        (
            {
                "type": "object",
                "required": ["key"],
                "additionalProperties": {"type": "string"},
            },
            "mapping",
        ),
    ],
)
def test_unsupported_field_declarations_fail(
    field: dict[str, object], message: str
) -> None:
    """Unsupported or contradictory field declarations are not silently weakened."""
    schema = deepcopy(SCHEMA)
    properties = schema["properties"]
    assert isinstance(properties, dict)
    properties["name"] = field
    with pytest.raises(ValueError, match=message):
        SchemaParser({"types": schema}).parse()


def test_direct_reference_cycle_is_reported() -> None:
    """References that never resolve to a model fail without recursion overflow."""
    schema = deepcopy(SCHEMA)
    definitions = schema["$defs"]
    assert isinstance(definitions, dict)
    definitions["Loop"] = {"$ref": "#/$defs/Loop"}
    with pytest.raises(ValueError, match="cycle"):
        SchemaParser({"types": schema}).parse()


def test_recursive_object_and_encoded_reference() -> None:
    """Local URI-fragment references support Unicode and recursive models."""
    schema = deepcopy(SCHEMA)
    definitions = schema["$defs"]
    properties = schema["properties"]
    assert isinstance(definitions, dict)
    assert isinstance(properties, dict)
    definitions["Café"] = {
        "type": "object",
        "properties": {"child": {"$ref": "#/$defs/Caf%C3%A9"}},
        "additionalProperties": False,
    }
    properties["name"] = {"$ref": "#/$defs/Caf%C3%A9"}
    parsed = SchemaParser({"types": schema}).parse()
    model = next(model for model in parsed.models if model.name == "types_Café")
    assert model.fields[0].type.name == model.name


def test_key_alias_collisions_are_rejected() -> None:
    """A shared model cannot shadow a dataset's generated key alias."""
    schema = deepcopy(SCHEMA)
    definitions = schema["$defs"]
    assert isinstance(definitions, dict)
    definitions["TypesRecordKey"] = LOCALIZED
    with pytest.raises(ValueError, match="collid"):
        SchemaParser({"types": schema, "groups": schema}).parse()


@pytest.mark.parametrize(
    ("format_name", "field_name"), [("msgspec", "msgspec"), ("dataclass", "int")]
)
def test_generated_class_fields_cannot_shadow_runtime_names(
    format_name: str, field_name: str
) -> None:
    """Fields cannot break defaults or type-hint evaluation in generated classes."""
    schema = deepcopy(SCHEMA)
    properties = schema["properties"]
    assert isinstance(properties, dict)
    properties[field_name] = {"type": "string"}
    parsed = SchemaParser({"types": schema}).parse()
    with pytest.raises(ValueError, match=field_name):
        render_models(
            parsed, format_name, release_id="release", build_number=1, hashes={}
        )


def test_literal_unicode_is_preserved_in_generated_source() -> None:
    """String literals preserve non-BMP Unicode after generated source imports."""
    schema = deepcopy(SCHEMA)
    properties = schema["properties"]
    assert isinstance(properties, dict)
    properties["note"] = {"type": "string", "enum": ["café", "🚀"]}
    parsed = SchemaParser({"types": schema}).parse()
    source = render_models(
        parsed, "typeddict", release_id="release", build_number=1, hashes={}
    )
    namespace: dict[str, object] = {}
    exec(compile(source, "models.py", "exec"), namespace)
    assert get_args(namespace["types_Note"]) == ("café", "🚀")
