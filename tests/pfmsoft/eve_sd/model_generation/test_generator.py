"""Tests for schema-driven model package generation."""

import ast
import importlib
import subprocess
import sys
import types
from collections.abc import Iterator
from copy import deepcopy
from pathlib import Path
from typing import Any, NotRequired, cast, get_args, get_type_hints

import msgspec
import pytest

from pfmsoft.eve_sd import ModelFormat, SdeDatabase
from pfmsoft.eve_sd.model_generation.render import render_converters, render_models
from pfmsoft.eve_sd.model_generation.schema import SchemaParser
from tests.pfmsoft.eve_sd.database.test_queries import _write_release  # pyright: ignore[reportPrivateUsage]
from tests.pfmsoft.eve_sd.test_localization import (
    LOCALIZED_RECORDS,
    LOCALIZED_SCHEMA,
    _write_localized_release,  # pyright: ignore[reportPrivateUsage]
)


def test_generation_package_owns_public_types() -> None:
    """Package-level imports retain the identity of the relocated public types."""
    root = importlib.import_module("pfmsoft.eve_sd")
    package = importlib.import_module("pfmsoft.eve_sd.model_generation")
    contracts = importlib.import_module("pfmsoft.eve_sd.model_generation.models")
    shared = importlib.import_module("pfmsoft.eve_sd.models")
    for name in (
        "ModelFormat",
        "ModelExerciseOptions",
        "ModelExerciseFailure",
        "ModelExerciseTrial",
        "ModelExerciseSummary",
        "ModelExerciseReport",
        "ModelGenerationResult",
    ):
        assert getattr(root, name) is getattr(package, name)
        assert getattr(root, name) is getattr(contracts, name)
        assert name not in vars(shared)


def test_schema_only_generation_keeps_exercising_unloaded(
    imported_database: SdeDatabase, tmp_path: Path
) -> None:
    """A fresh interpreter can generate models without importing exercise code."""
    code = (
        "import sys\n"
        "from pathlib import Path\n"
        "from pfmsoft.eve_sd import SdeDatabase\n"
        "with SdeDatabase.open(Path(sys.argv[1])) as database:\n"
        "    database.generate_models(output=Path(sys.argv[2]), formats=('msgspec',))\n"
        "assert 'pfmsoft.eve_sd.model_generation.exercise' not in sys.modules\n"
        "assert 'pfmsoft.eve_sd.model_generation._worker' not in sys.modules\n"
    )
    result = subprocess.run(
        [
            sys.executable,
            "-c",
            code,
            str(imported_database.path),
            str(tmp_path / "lazy"),
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0, result.stderr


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
        "category": {"type": "string", "enum": ["ship", "item"]},
        "severity": {"type": "integer", "enum": [1, 2]},
        "quality": {"type": ["string", "null"], "enum": ["good", "bad"]},
        "grades": {
            "type": "object",
            "additionalProperties": {"type": "string", "enum": ["A", "B"]},
        },
        "states": {
            "type": "array",
            "items": {
                "type": "integer",
                "enum": [0, 1],
                "x-enum-varnames": ["inactive", "active"],
            },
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
                        "category": "ship",
                        "severity": 2,
                        "quality": None,
                        "grades": {"x": "A"},
                        "states": [0, 1],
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
    database = SdeDatabase.init(tmp_path / "sde.db", tenant="test")
    database.sync(release)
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
    manifest = imported_database.get_release(result.release_id)
    assert result.release_id == "release-1"
    assert len(result.files) == 9
    monkeypatch.setattr(sys, "path", [str(output), *sys.path])

    for format_name in ("typeddict", "dataclass", "msgspec"):
        package = f"eve_sde_{format_name}"
        model_source = (output / package / "models.py").read_text(encoding="utf-8")
        docstring = ast.get_docstring(ast.parse(model_source))
        assert docstring is not None
        assert "Release: release-1" in docstring
        assert "Build: 2026" in docstring
        assert f"Format: {format_name}" in docstring
        converter_source = (output / package / "converters.py").read_text(
            encoding="utf-8"
        )
        converter_docstring = ast.get_docstring(ast.parse(converter_source))
        assert converter_docstring is not None
        assert converter_docstring.splitlines()[2:] == docstring.splitlines()[2:]
        assert "from __future__ import annotations" not in model_source
        assert "# Dataset:" not in model_source
        assert "# Schema SHA-256:" not in model_source
        assert model_source.count("class Localized") == 1
        models: Any = importlib.import_module(f"{package}.models")
        converters: Any = importlib.import_module(f"{package}.converters")
        for module in (models, converters):
            assert module.RELEASE_ID == manifest.release_id
            assert module.BUILD_NUMBER == manifest.build_number
            assert module.RELEASE_DATE == "2026-12-01T11:07:01Z"
        record: Any = imported_database.get_record(
            "types", 1, converter=converters.types
        )
        assert record is not None
        if format_name == "typeddict":
            assert "note" in models.GroupsRecord.__optional_keys__
            assert "note" not in models.GroupsRecord.__required_keys__
            assert record["name"]["en"] == "one"
            assert type(record["status"]) is int and record["status"] == 1
            assert record["category"] == "ship"
            assert record["grades"] == {"x": "A"}
            assert type(record["severity"]) is int and record["severity"] == 2
            assert all(type(value) is int for value in record["states"])
            hints = get_type_hints(models.TypesRecord, include_extras=True)
            assert hints["status"] is int
            assert hints["category"] == NotRequired[str]
            assert hints["severity"] == NotRequired[int]
            assert hints["quality"] == NotRequired[str | None]
            assert hints["grades"] == NotRequired[dict[str, str]]
            assert hints["states"] == NotRequired[list[int]]
            assert not hasattr(models, "Types_Status")
            assert "Literal[" not in model_source
            model_doc: str = models.TypesRecord.__doc__
            assert "Enum values:" in model_doc
            assert "category:" in model_doc and "'ship'" in model_doc
            assert "severity:" in model_doc and "2" in model_doc
            assert "status:" in model_doc and "1: active" in model_doc
            assert "states[]:" in model_doc and "0: inactive" in model_doc
            assert "quality:" in model_doc and "'good'" in model_doc
            assert "grades{}:" in model_doc and "'A'" in model_doc
            assert (
                converters.groups({"id": 2, "name": {"en": "group"}, "status": 99})[
                    "status"
                ]
                == 99
            )
            raw: dict[str, object] = {"extra": {"unknown": True}}
            assert converters.types(raw) is raw
            assert "_SPECS" not in converter_source
            assert record["note"] is None
            assert record["aliases"][0]["en"] == "alias"
            assert record["scores"] == {"23": 1, "24": 1.5}
            assert "note" not in converters.groups(
                {"id": 2, "name": {"en": "group"}, "status": 0}
            )
        else:
            assert record.name.en == "one"
            assert record.status is models.Types_Status.active
            assert record.states[0] is models.Types_States_Item.inactive
            assert record.category == "ship"
            assert record.quality is None
            assert record.note is None
            assert record.aliases[0].en == "alias"
            assert record.scores == {"23": 1, "24": 1.5}
            group: Any = converters.groups(
                {"id": 2, "name": {"en": "group"}, "status": 0}
            )
            if format_name == "dataclass":
                assert isinstance(models.MISSING, sentinel)
                assert group.note is models.MISSING
                assert group.name.de is models.MISSING
                assert models.MISSING in get_args(
                    get_type_hints(models.GroupsRecord)["note"]
                )
            else:
                assert group.note is not None
            with pytest.raises(ValueError):
                converters.groups({"id": 2, "name": {"en": "group"}, "status": 99})
            with pytest.raises((TypeError, ValueError)):
                converters.types(
                    {"id": 1, "name": {"en": "x", "extra": 1}, "status": 0}
                )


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
    models = output / "eve_sde_dataclass" / "models.py"
    models.chmod(0o640)
    original_mode = models.stat().st_mode & 0o777
    repeated = imported_database.generate_models(
        output=output, formats=("dataclass",), overwrite=True
    )
    assert {path: path.read_bytes() for path in repeated.files} == originals
    assert models.stat().st_mode & 0o777 == original_mode
    assert other.read_text(encoding="utf-8") == "keep"


@pytest.mark.parametrize("link_kind", ["symlink", "hardlink"])
def test_overwrite_does_not_modify_linked_file(
    imported_database: SdeDatabase, tmp_path: Path, link_kind: str
) -> None:
    """Overwriting a generated path does not modify another linked file."""
    output = tmp_path / "generated"
    package = output / "eve_sde_typeddict"
    package.mkdir(parents=True)
    original = tmp_path / "unrelated.txt"
    original.write_text("keep", encoding="utf-8")
    target = package / "models.py"
    if link_kind == "symlink":
        target.symlink_to(original)
    else:
        target.hardlink_to(original)

    imported_database.generate_models(
        output=output, formats=("typeddict",), overwrite=True
    )

    assert original.read_text(encoding="utf-8") == "keep"
    assert not target.is_symlink()
    assert not target.samefile(original)
    assert "class TypesRecord" in target.read_text(encoding="utf-8")


@pytest.mark.parametrize("overwrite", [False, True])
def test_generation_rejects_symlinked_package_directory(
    imported_database: SdeDatabase, tmp_path: Path, overwrite: bool
) -> None:
    """A package-directory link cannot redirect generation into another directory."""
    output = tmp_path / "generated"
    output.mkdir()
    other = tmp_path / "unrelated"
    other.mkdir()
    (other / "models.py").write_text("keep", encoding="utf-8")
    (output / "eve_sde_typeddict").symlink_to(other, target_is_directory=True)

    with pytest.raises(FileExistsError, match="symbolic link"):
        imported_database.generate_models(
            output=output, formats=("dataclass", "typeddict"), overwrite=overwrite
        )

    assert (other / "models.py").read_text(encoding="utf-8") == "keep"
    assert not (other / "__init__.py").exists()
    assert not (output / "eve_sde_dataclass").exists()


def test_generated_metadata_uses_selected_release(
    imported_database: SdeDatabase, tmp_path: Path
) -> None:
    """Historical generation uses its release date, not the current release's."""
    release = _write_release(
        tmp_path,
        release_id="release-2",
        release_date="2026-12-02T04:06:48.123456-07:00",
        tables={"types": ("v2", SCHEMA, [{"id": 2, "name": {"en": "x"}, "status": 0}])},
    )
    imported_database.sync(release)
    for release_id, expected_date in (
        ("release-1", "2026-12-01T11:07:01Z"),
        ("release-2", "2026-12-02T11:06:48.123456Z"),
    ):
        result = imported_database.generate_models(
            output=tmp_path / release_id / "generated",
            formats=("typeddict", "dataclass", "msgspec"),
            release=release_id,
        )
        for path in result.files:
            if path.name == "__init__.py":
                continue
            constants = {
                node.target.id: ast.literal_eval(node.value)
                for node in ast.parse(path.read_text(encoding="utf-8")).body
                if isinstance(node, ast.AnnAssign)
                and isinstance(node.target, ast.Name)
                and node.value is not None
                and node.target.id in {"RELEASE_ID", "BUILD_NUMBER", "RELEASE_DATE"}
            }
            assert constants == {
                "RELEASE_ID": release_id,
                "BUILD_NUMBER": 2026,
                "RELEASE_DATE": expected_date,
            }


@pytest.mark.parametrize("name", ["RELEASE_ID", "BUILD_NUMBER", "RELEASE_DATE"])
def test_metadata_names_cannot_be_shadowed(
    imported_database: SdeDatabase, tmp_path: Path, name: str
) -> None:
    """Dataset converters and shared models cannot replace release metadata."""
    schema = deepcopy(SCHEMA)
    assert isinstance(schema["$defs"], dict)
    schema["$defs"][name] = LOCALIZED
    with pytest.raises(ValueError, match=name):
        SchemaParser({"types": schema, "groups": schema}).parse()
    release = _write_release(
        tmp_path,
        release_id="release-2",
        release_date="2026-12-02T11:06:48Z",
        tables={name: ("v1", SCHEMA, [])},
    )
    imported_database.sync(release)
    output = tmp_path / "generated"
    with pytest.raises(ValueError, match=name):
        imported_database.generate_models(output=output, formats=("typeddict",))
    assert not output.exists()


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
    imported_database.sync(release)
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


@pytest.mark.parametrize("format_name", ["typeddict", "dataclass", "msgspec"])
def test_recursive_object_and_encoded_reference(
    format_name: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Recursive model annotations resolve without postponed string annotations."""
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
    model = next(model for model in parsed.models if model.name == "Types_Café")
    assert model.fields[0].type.name == model.name
    source = render_models(
        parsed,
        format_name,
        release_id="release",
        build_number=1,
        release_date="2026-12-01T11:07:01Z",
    )
    module = types.ModuleType(f"recursive_{format_name}")
    monkeypatch.setitem(sys.modules, module.__name__, module)
    exec(  # noqa: S102 - Generated source is the subject of this test.
        compile(source, module.__name__, "exec", dont_inherit=True), module.__dict__
    )
    model_class: Any = module.Types_Café
    child_type = get_type_hints(model_class, include_extras=True)["child"]
    assert model_class in get_args(child_type)
    if format_name == "msgspec":
        record: Any = msgspec.convert({"child": {"child": {}}}, type=model_class)
        assert isinstance(record.child.child, model_class)


@pytest.mark.parametrize("format_name", ["typeddict", "dataclass", "msgspec"])
def test_localized_models_match_localized_records(
    format_name: ModelFormat, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Localized packages coexist with default ones and use string annotations."""
    release = _write_localized_release(tmp_path)
    output = tmp_path / "generated"
    with SdeDatabase.init(tmp_path / "sde.db", tenant="test") as database:
        database.sync(release)
        raw_result = database.generate_models(output=output, formats=(format_name,))
        raw_files = {path: path.read_bytes() for path in raw_result.files}
        result = database.generate_models(
            output=output, formats=(format_name,), localized=True
        )
        package = f"eve_sde_{format_name}_localized"
        assert {path.parent.name for path in result.files} == {package}
        assert {path: path.read_bytes() for path in raw_files} == raw_files
        source = (output / package / "models.py").read_text(encoding="utf-8")
        assert "Types_Localized" not in source

        monkeypatch.setattr(sys, "path", [str(output), *sys.path])
        models: Any = importlib.import_module(f"{package}.models")
        converters: Any = importlib.import_module(f"{package}.converters")
        root = get_type_hints(models.TypesRecord, include_extras=True)
        nested = get_type_hints(models.Types_Container, include_extras=True)
        assert root["title"] is str
        optional = root["subtitle"]
        if format_name == "typeddict":
            (optional,) = get_args(optional)
        assert {str, types.NoneType} <= set(get_args(optional))
        assert list[str] in (nested["labels"], *get_args(nested["labels"]))
        assert dict[str, str] in (nested["aliases"], *get_args(nested["aliases"]))

        records = database.get_records(
            "types", localized="de", converter=converters.types
        )
        assert len(records) == 3
        if format_name != "typeddict":
            for invalid in (
                LOCALIZED_RECORDS[0],
                {"id": 1, "title": None},
                {"id": 1, "title": "x", "nested": {"labels": [None]}},
            ):
                with pytest.raises((ValueError, msgspec.ValidationError)):
                    converters.types(invalid)


def test_localized_generation_rejects_unsupported_requests(tmp_path: Path) -> None:
    """Generation fails where retrieval would, before writing any files."""
    schema: dict[str, object] = {
        **LOCALIZED_SCHEMA,
        "properties": {
            "id": {"type": "integer"},
            "title": {"anyOf": [{"$ref": "#/$defs/Localized"}, {"type": "null"}]},
        },
    }
    release = _write_localized_release(tmp_path, schema=schema)
    output = tmp_path / "generated"
    with SdeDatabase.init(tmp_path / "sde.db", tenant="test") as database:
        database.sync(release)
        with pytest.raises(ValueError, match=r"types.*anyOf"):
            database.generate_models(
                output=output, formats=("msgspec",), localized=True
            )
        with pytest.raises(TypeError, match="localized"):
            database.generate_models(
                output=output,
                formats=("msgspec",),
                localized="de",  # pyright: ignore[reportArgumentType]
            )
    assert not output.exists()


def test_submodel_names_start_with_uppercase() -> None:
    """Dataset prefixes and definition names are capitalized in generated types."""
    pair: dict[str, object] = {
        "type": "object",
        "properties": {"value": {"type": "integer"}},
    }
    schema = deepcopy(SCHEMA)
    definitions = schema["$defs"]
    properties = schema["properties"]
    assert isinstance(definitions, dict)
    assert isinstance(properties, dict)
    definitions["pair"] = pair
    properties["nested"] = {"type": "array", "items": pair}
    other = deepcopy(SCHEMA)
    assert isinstance(other["$defs"], dict)
    other["$defs"]["shared"] = pair
    third = deepcopy(other)

    parsed = SchemaParser(
        {"_dynamicTypes": schema, "groups": other, "marketGroups": third}
    ).parse()

    names = {item.name for item in (*parsed.models, *parsed.enums)}
    assert {
        "DynamicTypes_Pair",
        "DynamicTypes_Nested_Item",
        "DynamicTypes_Status",
        "Shared",
    } <= names
    assert all(name[0].isupper() for name in names)


def test_key_alias_collisions_are_rejected() -> None:
    """A shared model cannot shadow a dataset's generated key alias."""
    schema = deepcopy(SCHEMA)
    definitions = schema["$defs"]
    assert isinstance(definitions, dict)
    definitions["TypesRecordKey"] = LOCALIZED
    with pytest.raises(ValueError, match="collid"):
        SchemaParser({"types": schema, "groups": schema}).parse()


@pytest.mark.parametrize("format_name", ["typeddict", "dataclass", "msgspec"])
def test_common_and_dataset_models_are_separately_sorted(format_name: str) -> None:
    """Shared models precede dataset models in case-insensitive name order."""
    first = deepcopy(SCHEMA)
    second = deepcopy(SCHEMA)
    assert isinstance(first["$defs"], dict)
    assert isinstance(second["$defs"], dict)
    first_defs = cast(dict[str, object], first["$defs"])
    second_defs = cast(dict[str, object], second["$defs"])
    first_defs.update({"Alpha": LOCALIZED, "zCommon": LOCALIZED})
    second_defs.update({"Alpha": LOCALIZED, "zCommon": LOCALIZED})
    first_defs["Variant"] = LOCALIZED
    second_defs["Variant"] = {
        "type": "object",
        "properties": {"id": {"type": "integer"}},
    }
    parsed = SchemaParser({"types": first, "groups": second}).parse()
    source = render_models(
        parsed,
        format_name,
        release_id="release",
        build_number=1,
        release_date="2026-12-01T11:07:01Z",
    )
    reordered = SchemaParser({"groups": second, "types": first}).parse()
    assert source == render_models(
        reordered,
        format_name,
        release_id="release",
        build_number=1,
        release_date="2026-12-01T11:07:01Z",
    )
    common = source.split("# Common models\n", 1)[1]
    common, remaining = common.split("# Dataset models\n", 1)
    remaining = remaining.split("# Dataset key aliases\n", 1)[0]
    remaining = remaining.split("# Enums and literal aliases\n", 1)[0]
    common_names = [
        node.name for node in ast.parse(common).body if isinstance(node, ast.ClassDef)
    ]
    remaining_names = [
        node.name
        for node in ast.parse(remaining).body
        if isinstance(node, ast.ClassDef)
    ]
    assert common_names == ["Alpha", "Localized", "ZCommon"]
    assert {"GroupsRecord", "TypesRecord", "Groups_Variant", "Types_Variant"} <= set(
        remaining_names
    )
    assert remaining_names == sorted(
        remaining_names, key=lambda name: (name.casefold(), name)
    )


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
            parsed,
            format_name,
            release_id="release",
            build_number=1,
            release_date="2026-12-01T11:07:01Z",
        )


def test_literal_unicode_is_preserved_in_generated_source(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """String literals preserve non-BMP Unicode after generated source imports."""
    schema = deepcopy(SCHEMA)
    properties = schema["properties"]
    assert isinstance(properties, dict)
    values = ["café", "🚀", '"""', "back\\slash"]
    properties["note"] = {"type": "string", "enum": values}
    parsed = SchemaParser({"types": schema}).parse()
    source = render_models(
        parsed,
        "msgspec",
        release_id="release",
        build_number=1,
        release_date="2026-12-01T11:07:01Z",
    )
    module = types.ModuleType("literal_unicode")
    monkeypatch.setitem(sys.modules, module.__name__, module)
    exec(  # noqa: S102 - Generated source is the subject of this test.
        compile(source, module.__name__, "exec", dont_inherit=True), module.__dict__
    )
    assert get_args(module.Types_Note) == tuple(values)
    typed_source = render_models(
        parsed,
        "typeddict",
        release_id="release",
        build_number=1,
        release_date="2026-12-01T11:07:01Z",
    )
    typed_tree = ast.parse(typed_source)
    record = next(
        node
        for node in typed_tree.body
        if isinstance(node, ast.ClassDef) and node.name == "TypesRecord"
    )
    docstring = ast.get_docstring(record)
    assert docstring is not None
    for value in values:
        assert repr(value) in docstring


def test_release_id_is_safe_in_generated_docstring() -> None:
    """Release metadata remains valid Python even with quotes and Unicode."""
    release_id = 'release """ café \\path'
    parsed = SchemaParser({"types": SCHEMA}).parse()
    for render in (render_models, render_converters):
        source = render(
            parsed,
            "typeddict",
            release_id=release_id,
            build_number=42,
            release_date="2026-12-01T11:07:01Z",
        )
        docstring = ast.get_docstring(ast.parse(source))
        assert docstring is not None
        assert f"Release: {release_id}" in docstring
        assert "Build: 42" in docstring
        metadata = next(
            node
            for node in ast.parse(source).body
            if isinstance(node, ast.AnnAssign)
            and isinstance(node.target, ast.Name)
            and node.target.id == "RELEASE_ID"
        )
        assert metadata.value is not None
        assert ast.literal_eval(metadata.value) == release_id
