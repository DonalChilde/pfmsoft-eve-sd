"""Render schema-derived Python model packages."""

import json
from collections.abc import Iterator

from pfmsoft.eve_sd.model_generation.schema import (
    ModelEnum,
    ModelField,
    ModelSchema,
    ModelType,
)


def _literal(value: object) -> str:
    return ascii(value)


def _docstring_text(value: str) -> str:
    return value.encode("unicode_escape").decode("ascii").replace('"', r"\"")


def _module_docstring(
    description: str, *, format_name: str, release_id: str, build_number: int
) -> list[str]:
    return [
        f'"""{description}',
        "",
        f"Release: {_docstring_text(release_id)}",
        f"Build: {build_number}",
        f"Format: {format_name}",
        '"""',
        "",
    ]


def _module_constants(
    *, release_id: str, build_number: int, release_date: str
) -> list[str]:
    """Render release metadata shared by models and converters."""
    return [
        "",
        f"RELEASE_ID: str = {_literal(release_id)}",
        f"BUILD_NUMBER: int = {build_number}",
        f"RELEASE_DATE: str = {_literal(release_date)}",
        "",
    ]


def _types(model_type: ModelType) -> Iterator[ModelType]:
    yield model_type
    for child in model_type.args:
        yield from _types(child)


def _annotation(value: ModelType, format_name: str) -> str:
    match value.kind:
        case "string" | "localized":
            return "str"
        case "integer":
            return "int"
        case "number":
            return "int | float"
        case "boolean":
            return "bool"
        case "null":
            return "None"
        case "enum" if format_name == "typeddict":
            return "int"
        case "literal" if format_name == "typeddict":
            return "str" if isinstance(value.values[0], str) else "int"
        case "model" | "enum" | "literal":
            return value.name
        case "nullable":
            return f"{_annotation(value.args[0], format_name)} | None"
        case "array":
            return f"list[{_annotation(value.args[0], format_name)}]"
        case "mapping":
            return f"dict[str, {_annotation(value.args[0], format_name)}]"
        case _:
            raise ValueError(f"Unknown model type {value.kind!r}.")


def _field(field: ModelField, format_name: str) -> list[str]:
    annotation = _annotation(field.type, format_name)
    if format_name == "typeddict":
        if not field.required:
            annotation = f"NotRequired[{annotation}]"
        default = ""
    elif field.required:
        default = ""
    elif format_name == "dataclass":
        annotation += " | MISSING"
        default = " = MISSING"
    else:
        annotation += " | msgspec.UnsetType"
        default = " = msgspec.UNSET"
    return [f"    {field.name}: {annotation}{default}"]


def _field_enum_documentation(
    field: ModelField, enums: dict[str, ModelEnum]
) -> list[str]:
    path = field.name
    value = field.type
    while value.kind in ("nullable", "array", "mapping"):
        if value.kind == "array":
            path += "[]"
        elif value.kind == "mapping":
            path += "{}"
        value = value.args[0]
    if value.kind == "enum":
        entries = [f"{number}: {name}" for name, number in enums[value.name].members]
    elif value.kind == "literal":
        entries = [repr(item) for item in value.values]
    else:
        return []
    return [f"        {_docstring_text(path)}:"] + [
        f"            {_docstring_text(entry)}" for entry in entries
    ]


def render_models(
    schema: ModelSchema,
    format_name: str,
    *,
    release_id: str,
    build_number: int,
    release_date: str,
) -> str:
    """Render a deterministic models module for one format."""
    if format_name in ("dataclass", "msgspec"):
        primitive_names = {
            "string": {"str"},
            "localized": {"str"},
            "integer": {"int"},
            "number": {"int", "float"},
            "boolean": {"bool"},
            "array": {"list"},
            "mapping": {"dict", "str"},
        }
        for model in schema.models:
            names: set[str] = set()
            for field in model.fields:
                for node in _types(field.type):
                    names.update(primitive_names.get(node.kind, set()))
                    if node.kind in ("model", "enum", "literal"):
                        names.add(node.name)
                if not field.required:
                    names.update(
                        {"MISSING"} if format_name == "dataclass" else {"msgspec"}
                    )
            for field in model.fields:
                if field.name in names:
                    raise ValueError(
                        f"{model.name} field {field.name!r} collides with "
                        f"a generated {format_name} type or helper."
                    )
    lines = _module_docstring(
        f"Generated {'localized ' if schema.localized else ''}SDE record models.",
        format_name=format_name,
        release_id=release_id,
        build_number=build_number,
    )
    if format_name == "typeddict":
        lines += ["from typing import NotRequired, TypedDict"]
    elif format_name == "dataclass":
        lines += [
            "from dataclasses import dataclass",
            "from enum import IntEnum",
            "from typing import Literal",
        ]
    else:
        lines += [
            "from enum import IntEnum",
            "from typing import Literal",
            "",
            "import msgspec",
        ]
    lines += [""]
    lines += _module_constants(
        release_id=release_id, build_number=build_number, release_date=release_date
    )
    if format_name == "dataclass":
        lines += [
            "",
            'MISSING = sentinel("MISSING")',
            "",
        ]

    literals = {
        node.name: node
        for model in schema.models
        for field in model.fields
        for node in _types(field.type)
        if node.kind == "literal"
    }
    models = sorted(
        schema.models, key=lambda model: (model.name.casefold(), model.name)
    )
    enums = {enum.name: enum for enum in schema.enums}
    for shared, heading in ((True, "Common models"), (False, "Dataset models")):
        lines += ["", f"# {heading}", ""]
        for model in models:
            if model.shared != shared:
                continue
            lines += [""]
            if format_name == "typeddict":
                lines += [f"class {model.name}(TypedDict):"]
            elif format_name == "dataclass":
                lines += [
                    "@dataclass(frozen=True, slots=True, kw_only=True)",
                    f"class {model.name}:",
                ]
            else:
                lines += [
                    f"class {model.name}(",
                    "    msgspec.Struct, frozen=True, kw_only=True, forbid_unknown_fields=True",
                    "):",
                ]
            enum_documentation = (
                [
                    line
                    for field in model.fields
                    for line in _field_enum_documentation(field, enums)
                ]
                if format_name == "typeddict"
                else []
            )
            if enum_documentation:
                lines += ['    """Generated schema object.', "", "    Enum values:"]
                lines += enum_documentation
                lines += ['    """', ""]
            else:
                lines += ['    """Generated schema object."""', ""]
            for field in model.fields:
                lines.extend(_field(field, format_name))
            if not model.fields:
                lines += ["    pass"]
            lines += [""]

    if format_name != "typeddict":
        lines += ["", "# Enums and literal aliases", ""]
        for enum in schema.enums:
            lines += [
                "",
                f"class {enum.name}(IntEnum):",
                '    """Named upstream enum values."""',
                "",
            ]
            lines += [f"    {name} = {value}" for name, value in enum.members]
            lines += [""]
        for name, node in sorted(literals.items()):
            lines += ["", f"{name} = Literal["]
            lines += [f"    {_literal(value)}," for value in node.values]
            lines += ["]", ""]

    if schema.roots:
        lines += ["", "# Dataset key aliases", ""]
    for dataset, root_name in schema.roots.items():
        key_type = "int" if schema.key_types[dataset] == "integer" else "str"
        lines += ["", f"{root_name}Key = {key_type}"]
    return "\n".join(lines).rstrip() + "\n"


def _spec(value: ModelType) -> list[object]:
    if value.kind in ("model", "enum"):
        return [value.kind, value.name]
    if value.args:
        return [value.kind, _spec(value.args[0])]
    return [value.kind]


_CONVERTER_HELPERS = """
def _convert(value: object, spec: list[object], path: str) -> object:
    if value is None:
        return None
    kind = spec[0]
    if kind == "model":
        if not isinstance(value, dict):
            raise ValueError(f"{path}: expected an object")
        name = cast(str, spec[1])
        fields = _SPECS[name]
        allowed = {cast(str, field[0]) for field in fields}
        unknown = set(value) - allowed
        if unknown:
            raise ValueError(f"{path}: unknown fields {sorted(unknown, key=str)!r}")
        result: dict[str, object] = {}
        for entry in fields:
            field_name = cast(str, entry[0])
            if field_name not in value:
                if entry[1]:
                    raise ValueError(f"{path}: missing required field {field_name!r}")
                continue
            child = cast(list[object], entry[2])
            result[field_name] = _convert(value[field_name], child, f"{path}.{field_name}")
        return _build(name, result)
"""

_CONVERTER_ENUM_HELPER = """
    if kind == "enum":
        name = cast(str, spec[1])
        try:
            return getattr(models, name)(value)
        except (TypeError, ValueError) as error:
            raise ValueError(f"{path}: invalid enum value {value!r}") from error
"""

_CONVERTER_COLLECTION_HELPERS = """
    if kind == "array":
        if not isinstance(value, list):
            raise ValueError(f"{path}: expected an array")
        child = cast(list[object], spec[1])
        return [_convert(item, child, f"{path}[{index}]") for index, item in enumerate(value)]
    if kind == "mapping":
        if not isinstance(value, dict) or not all(isinstance(key, str) for key in value):
            raise ValueError(f"{path}: expected a string-keyed object")
        child = cast(list[object], spec[1])
        return {key: _convert(item, child, f"{path}.{key}") for key, item in value.items()}
    if kind == "nullable":
        return _convert(value, cast(list[object], spec[1]), path)
    if kind in {"string", "integer", "number", "boolean", "null", "literal"}:
        return value
    raise ValueError(f"{path}: unsupported generated type {kind!r}")
"""


_LOCALIZED_CHECK = """    if spec[0] == "localized":
        if not isinstance(value, str):
            raise ValueError(f"{path}: expected a localized string")
        return value
"""


def _converter_helpers(schema: ModelSchema) -> str:
    """Return the object converter, checking localized strings when present."""
    helpers = _CONVERTER_HELPERS.strip("\n")
    if not any(
        node.kind == "localized"
        for model in schema.models
        for field in model.fields
        for node in _types(field.type)
    ):
        return helpers
    # Check before the None shortcut: a localized string is never None unless
    # its spec is nullable.
    none_check = "    if value is None:\n"
    return helpers.replace(none_check, _LOCALIZED_CHECK + none_check, 1)


def render_converters(
    schema: ModelSchema,
    format_name: str,
    *,
    release_id: str,
    build_number: int,
    release_date: str,
) -> str:
    """Render dataset-named conversion functions for one format."""
    lines = _module_docstring(
        f"Generated {'localized ' if schema.localized else ''}SDE record converters.",
        format_name=format_name,
        release_id=release_id,
        build_number=build_number,
    )
    if format_name == "msgspec":
        lines += ["import msgspec", "", "from . import models", ""]
    elif format_name == "typeddict":
        lines += ["from typing import cast", "", "from . import models", ""]
    else:
        lines += [
            "import json",
            "from typing import cast",
            "",
            "from . import models",
            "",
        ]
    lines += _module_constants(
        release_id=release_id, build_number=build_number, release_date=release_date
    )
    if format_name == "dataclass":
        specs: dict[str, list[list[object]]] = {
            model.name: [
                [field.name, field.required, _spec(field.type)]
                for field in model.fields
            ]
            for model in schema.models
        }
        data = json.dumps(
            specs, ensure_ascii=True, separators=(",", ":"), sort_keys=True
        )
        lines += ["_SPECS: dict[str, list[list[object]]] = json.loads("]
        lines += [
            f"    {_literal(data[index : index + 48])}"
            for index in range(0, len(data), 48)
        ]
        lines += [")", "", ""]
        lines += ["def _build(name: str, values: dict[str, object]) -> object:"]
        lines += ["    return getattr(models, name)(**values)"]
        lines += ["", _converter_helpers(schema)]
        lines += [_CONVERTER_ENUM_HELPER.strip("\n")]
        lines += [_CONVERTER_COLLECTION_HELPERS.strip("\n"), ""]

    for dataset, root in schema.roots.items():
        lines += ["", f"def {dataset}(record: dict[str, object]) -> models.{root}:"]
        lines += [f'    """Convert a {dataset} record."""']
        if format_name == "msgspec":
            lines += [f"    return msgspec.convert(record, type=models.{root})"]
        elif format_name == "typeddict":
            lines += [f"    return cast(models.{root}, record)"]
        else:
            lines += [
                f'    return cast(models.{root}, _convert(record, ["model", "{root}"], "$"))'
            ]
        lines += [""]
    return "\n".join(lines).rstrip() + "\n"
