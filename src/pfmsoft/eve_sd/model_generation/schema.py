"""Parse the supported upstream JSON Schema subset for model generation."""

import builtins
import json
import keyword
import re
from dataclasses import dataclass, field
from enum import IntEnum
from typing import cast
from urllib.parse import unquote

from pfmsoft.eve_sd.localization import (
    LocalizationError,
    LocalizedLanguage,
    prepare_localization,
)

type JsonObject = dict[str, object]
type EnumValue = int | str


@dataclass(frozen=True, slots=True)
class ModelType:
    """A field type used by the source renderers."""

    kind: str
    name: str = ""
    args: tuple[ModelType, ...] = ()
    values: tuple[EnumValue, ...] = ()


@dataclass(frozen=True, slots=True)
class ModelField:
    """A named property and its schema-derived type."""

    name: str
    type: ModelType
    required: bool


@dataclass(slots=True)
class Model:
    """One generated record or nested object."""

    name: str
    shared: bool = False
    fields: list[ModelField] = field(default_factory=list[ModelField])


@dataclass(frozen=True, slots=True)
class ModelEnum:
    """A named integer enumeration."""

    name: str
    members: tuple[tuple[str, int], ...]


@dataclass(frozen=True, slots=True)
class ModelSchema:
    """All types required for a selection of datasets."""

    models: tuple[Model, ...]
    enums: tuple[ModelEnum, ...]
    roots: dict[str, str]
    key_types: dict[str, str]
    localized: bool = False


_LOCALIZED_REFERENCE = "#/$defs/Localized"


_SUPPORTED = {
    "$schema",
    "$defs",
    "$ref",
    "x-sde-key",
    "x-enum-varnames",
    "type",
    "properties",
    "required",
    "additionalProperties",
    "items",
    "enum",
    "format",
    "description",
    "title",
    "anyOf",
    "oneOf",
}
_RESERVED = set(dir(builtins)) | {
    "TypedDict",
    "NotRequired",
    "Literal",
    "IntEnum",
    "dataclass",
    "msgspec",
    "MISSING",
    "annotations",
    "RELEASE_ID",
    "BUILD_NUMBER",
    "RELEASE_DATE",
}


def _type_name(name: str) -> str:
    """Capitalize a dataset or definition name for use in a generated type name."""
    stem = name.lstrip("_")
    return f"{stem[:1].upper()}{stem[1:]}"


def _identifier(name: str, dataset: str, path: str) -> None:
    if not name.isidentifier() or keyword.iskeyword(name) or name.startswith("__"):
        raise ValueError(f"{dataset} {path}: invalid Python identifier {name!r}.")


def _object(value: object, dataset: str, path: str) -> JsonObject:
    if not isinstance(value, dict):
        raise TypeError(f"{dataset} {path}: expected a schema object.")
    entries = cast(dict[object, object], value)
    if not all(isinstance(k, str) for k in entries):
        raise ValueError(f"{dataset} {path}: expected a schema object.")
    return cast(JsonObject, entries)


def _reference_tokens(reference: str, dataset: str, path: str) -> tuple[str, ...]:
    if reference == "#":
        return ()
    if not reference.startswith("#/") or re.search(r"%(?![0-9a-fA-F]{2})", reference):
        raise ValueError(f"{dataset} {path}: unsupported reference {reference!r}.")
    try:
        fragment = unquote(reference[2:], errors="strict")
    except UnicodeDecodeError as error:
        raise ValueError(
            f"{dataset} {path}: invalid reference {reference!r}."
        ) from error
    tokens = fragment.split("/")
    if any(re.search(r"~(?![01])", token) for token in tokens):
        raise ValueError(f"{dataset} {path}: invalid reference {reference!r}.")
    return tuple(token.replace("~1", "/").replace("~0", "~") for token in tokens)


def _pointer(root: JsonObject, reference: str, dataset: str, path: str) -> object:
    current: object = root
    for token in _reference_tokens(reference, dataset, path):
        if not isinstance(current, dict):
            raise TypeError(f"{dataset} {path}: unresolved reference {reference!r}.")
        entries = cast(dict[object, object], current)
        if token not in entries:
            raise ValueError(f"{dataset} {path}: unresolved reference {reference!r}.")
        current = entries[token]
    return current


def _signature(
    value: object, root: JsonObject, dataset: str, active: frozenset[str]
) -> object:
    """Resolve references conservatively before comparing shared definitions."""
    if isinstance(value, list):
        return [
            _signature(item, root, dataset, active)
            for item in cast(list[object], value)
        ]
    if not isinstance(value, dict):
        return value
    entries = _object(cast(dict[object, object], value), dataset, "#")
    if "$ref" in entries and isinstance(entries["$ref"], str):
        ref = entries["$ref"]
        if ref in active:
            return {"cycle": ref}
        target = _pointer(root, ref, dataset, ref)
        resolved = _signature(target, root, dataset, active | {ref})
        if len(entries) == 1:
            return resolved
        return {
            "resolved": resolved,
            "siblings": {
                key: _signature(child, root, dataset, active)
                for key, child in entries.items()
                if key != "$ref"
            },
        }
    result: dict[str, object] = {}
    for key, child in sorted(entries.items()):
        if key == "required" and isinstance(child, list):
            items = cast(list[object], child)
            if not all(isinstance(item, str) for item in items):
                raise ValueError(f"{dataset} #: invalid required properties.")
            result[key] = sorted(item for item in items if isinstance(item, str))
        else:
            result[key] = _signature(child, root, dataset, active)
    return result


class SchemaParser:
    """Build model definitions from the selected raw dataset schemas."""

    def __init__(
        self, schemas: dict[str, JsonObject], *, localized: bool = False
    ) -> None:
        """Initialize independent dataset schema contexts.

        Args:
            schemas: Raw schemas keyed by dataset name.
            localized: Whether to model records returned by localized retrieval.

        Raises:
            ValueError: If names collide or a schema cannot be localized.
        """
        self.schemas = schemas
        self.localized = localized
        self.models: dict[str, Model] = {}
        self.enums: dict[str, ModelEnum] = {}
        self._owners: dict[str, str] = {}
        self._definitions: dict[tuple[str, str], str] = {}
        self._shared_names: set[str] = set()
        self._roots: dict[str, str] = {}
        self._active_references: set[tuple[str, str]] = set()
        self._prepare_names()

    def _reserve(self, name: str, owner: str, dataset: str, path: str) -> None:
        _identifier(name, dataset, path)
        if name in _RESERVED:
            raise ValueError(f"{dataset} {path}: generated name {name!r} is reserved.")
        previous = self._owners.get(name)
        if previous is not None and previous != owner:
            raise ValueError(
                f"{dataset} {path}: generated name {name!r} collides with {previous}."
            )
        self._owners[name] = owner

    def _prepare_names(self) -> None:
        groups: dict[str, list[tuple[str, str]]] = {}
        for dataset, schema in sorted(self.schemas.items()):
            _identifier(dataset, dataset, "#")
            root_name = f"{_type_name(dataset)}Record"
            self._reserve(root_name, f"{dataset} root", dataset, "#")
            self._reserve(f"{root_name}Key", f"{dataset} key alias", dataset, "#")
            self._roots[dataset] = root_name
            definitions = _object(schema.get("$defs", {}), dataset, "#/$defs")
            for name, value in sorted(definitions.items()):
                _identifier(name, dataset, f"#/$defs/{name}")
                signature = json.dumps(
                    _signature(value, schema, dataset, frozenset()),
                    sort_keys=True,
                    ensure_ascii=True,
                )
                groups.setdefault(name, []).append((dataset, signature))

        for name, members in sorted(groups.items()):
            counts: dict[str, int] = {}
            for _, signature in members:
                counts[signature] = counts.get(signature, 0) + 1
            shared = [signature for signature, count in counts.items() if count > 1]
            for dataset, signature in members:
                is_shared = len(shared) == 1 and signature == shared[0]
                generated = (
                    _type_name(name)
                    if is_shared
                    else f"{_type_name(dataset)}_{_type_name(name)}"
                )
                owner = f"shared {name}" if is_shared else f"{dataset} $defs/{name}"
                self._reserve(generated, owner, dataset, f"#/$defs/{name}")
                self._definitions[(dataset, name)] = generated
                if is_shared:
                    self._shared_names.add(generated)

    def parse(self) -> ModelSchema:
        """Parse all selected schemas and return deterministic model definitions."""
        key_types: dict[str, str] = {}
        for dataset, schema in sorted(self.schemas.items()):
            if self.localized:
                # Reject exactly the schemas that localized retrieval rejects.
                try:
                    prepare_localization(schema, LocalizedLanguage.EN)
                except LocalizationError as error:
                    raise ValueError(f"{dataset}: {error}") from error
            key = schema.get("x-sde-key")
            properties = _object(schema.get("properties"), dataset, "#/properties")
            if not isinstance(key, str) or key not in properties:
                raise ValueError(f"{dataset} #: missing or invalid x-sde-key.")
            key_schema = _object(properties[key], dataset, f"#/properties/{key}")
            key_type = key_schema.get("type")
            if key_type not in ("integer", "string"):
                raise ValueError(f"{dataset} #/properties/{key}: unsupported key type.")
            key_types[dataset] = str(key_type)
            root_type = self._parse(
                schema, dataset, "#", (), forced_name=self._roots[dataset]
            )
            if root_type.kind != "model":
                raise ValueError(f"{dataset} #: root schema must be a record object.")
            definitions = _object(schema.get("$defs", {}), dataset, "#/$defs")
            for name, value in sorted(definitions.items()):
                if self.localized and name == "Localized":
                    continue
                self._parse(
                    _object(value, dataset, f"#/$defs/{name}"),
                    dataset,
                    f"#/$defs/{name}",
                    (name,),
                    forced_name=self._definitions[(dataset, name)],
                )
        return ModelSchema(
            models=tuple(self.models[name] for name in sorted(self.models)),
            enums=tuple(self.enums[name] for name in sorted(self.enums)),
            roots=dict(sorted(self._roots.items())),
            key_types=key_types,
            localized=self.localized,
        )

    def _parse(
        self,
        schema: JsonObject,
        dataset: str,
        path: str,
        parts: tuple[str, ...],
        *,
        forced_name: str | None = None,
    ) -> ModelType:
        unsupported = sorted(set(schema) - _SUPPORTED)
        if unsupported:
            raise ValueError(
                f"{dataset} {path}: unsupported keyword {unsupported[0]!r}."
            )
        if "$ref" in schema:
            if set(schema) != {"$ref"} or not isinstance(schema["$ref"], str):
                raise ValueError(
                    f"{dataset} {path}: unsupported reference declaration."
                )
            reference = schema["$ref"]
            if self.localized and reference == _LOCALIZED_REFERENCE:
                return ModelType("localized")
            target = _object(
                _pointer(self.schemas[dataset], reference, dataset, path), dataset, path
            )
            tokens = _reference_tokens(reference, dataset, path)
            name = self._roots[dataset] if reference == "#" else None
            if len(tokens) == 2 and tokens[0] == "$defs":
                name = self._definitions.get((dataset, tokens[1]))
                tokens = tokens[1:]
            active = (dataset, reference)
            if active in self._active_references:
                recursive_name = name or self._path_name(dataset, tokens)
                if recursive_name in self.models:
                    return ModelType("model", name=recursive_name)
                raise ValueError(f"{dataset} {path}: unsupported reference cycle.")
            self._active_references.add(active)
            try:
                return self._parse(target, dataset, reference, tokens, forced_name=name)
            finally:
                self._active_references.remove(active)

        alternatives = schema.get("anyOf", schema.get("oneOf"))
        if alternatives is not None:
            union_keyword = "anyOf" if "anyOf" in schema else "oneOf"
            if set(schema) - {union_keyword, "title", "description"}:
                raise ValueError(f"{dataset} {path}: unsupported union siblings.")
            if not isinstance(alternatives, list):
                raise ValueError(f"{dataset} {path}: unsupported union.")
            choices = cast(list[object], alternatives)
            if len(choices) != 2:
                raise ValueError(f"{dataset} {path}: unsupported union.")
            non_null = [item for item in choices if item != {"type": "null"}]
            if len(non_null) != 1:
                raise ValueError(f"{dataset} {path}: unsupported union.")
            inner = self._parse(
                _object(non_null[0], dataset, path),
                dataset,
                path,
                parts,
                forced_name=forced_name,
            )
            return ModelType("nullable", args=(inner,))

        kind = schema.get("type")
        if isinstance(kind, list):
            kinds = cast(list[object], kind)
            non_null = [item for item in kinds if item != "null"]
            if len(kinds) != 2 or len(non_null) != 1 or "null" not in kinds:
                raise ValueError(f"{dataset} {path}: unsupported type union.")
            inner_schema = dict(schema)
            inner_schema["type"] = non_null[0]
            return ModelType(
                "nullable",
                args=(
                    self._parse(
                        inner_schema, dataset, path, parts, forced_name=forced_name
                    ),
                ),
            )

        allowed = {"type", "title", "description"}
        if kind == "object":
            allowed |= {
                "$schema",
                "$defs",
                "x-sde-key",
                "properties",
                "required",
                "additionalProperties",
            }
        elif kind == "array":
            allowed.add("items")
        elif kind in ("integer", "number", "string"):
            allowed |= {"enum", "format", "x-enum-varnames"}
        invalid = sorted(set(schema) - allowed)
        if invalid:
            raise ValueError(f"{dataset} {path}: unsupported keyword {invalid[0]!r}.")
        format_name = schema.get("format")
        if "format" in schema and (
            (kind == "integer" and format_name not in ("int32", "int64"))
            or (kind == "number" and format_name != "double")
            or kind not in ("integer", "number")
        ):
            raise ValueError(f"{dataset} {path}: unsupported format {format_name!r}.")
        if "x-enum-varnames" in schema and "enum" not in schema:
            raise ValueError(f"{dataset} {path}: enum names require enum values.")

        raw_values = schema.get("enum")
        if "enum" in schema:
            if not isinstance(raw_values, list):
                raise ValueError(f"{dataset} {path}: unsupported enum values.")
            value_items = cast(list[object], raw_values)
            values = tuple(
                value
                for value in value_items
                if isinstance(value, (str, int)) and not isinstance(value, bool)
            )
            if (
                not values
                or len(values) != len(value_items)
                or len(set(values)) != len(values)
                or (kind == "integer" and any(not isinstance(v, int) for v in values))
                or (kind == "string" and any(not isinstance(v, str) for v in values))
                or kind not in ("integer", "string")
            ):
                raise ValueError(f"{dataset} {path}: unsupported enum values.")
            raw_names = schema.get("x-enum-varnames")
            if "x-enum-varnames" in schema:
                if not isinstance(raw_names, list):
                    raise ValueError(f"{dataset} {path}: invalid enum names.")
                name_items = cast(list[object], raw_names)
                names = tuple(name for name in name_items if isinstance(name, str))
                integers = tuple(value for value in values if isinstance(value, int))
                if (
                    len(names) != len(name_items)
                    or len(names) != len(values)
                    or len(integers) != len(values)
                    or len(set(names)) != len(names)
                ):
                    raise ValueError(f"{dataset} {path}: invalid enum names.")
                enum_name = self._path_name(dataset, parts)
                self._reserve(enum_name, f"{dataset} {path} enum", dataset, path)
                for name in names:
                    _identifier(name, dataset, path)
                members = tuple(zip(names, integers, strict=True))
                try:
                    IntEnum(enum_name, dict(members))
                except (TypeError, ValueError) as error:
                    raise ValueError(
                        f"{dataset} {path}: invalid enum members: {error}"
                    ) from error
                self.enums[enum_name] = ModelEnum(enum_name, members)
                return ModelType("enum", name=enum_name)
            literal_name = self._path_name(dataset, parts)
            self._reserve(literal_name, f"{dataset} {path} literal", dataset, path)
            return ModelType("literal", name=literal_name, values=values)

        if kind in ("string", "integer", "number", "boolean", "null"):
            return ModelType(str(kind))
        if kind == "array":
            child = _object(schema.get("items"), dataset, f"{path}/items")
            return ModelType(
                "array",
                args=(self._parse(child, dataset, f"{path}/items", (*parts, "Item")),),
            )
        if kind == "object":
            properties = _object(
                schema.get("properties", {}), dataset, f"{path}/properties"
            )
            additional = schema.get("additionalProperties", True)
            if isinstance(additional, dict):
                if properties or schema.get("required", []):
                    raise ValueError(
                        f"{dataset} {path}: mapping with named properties or required keys unsupported."
                    )
                return ModelType(
                    "mapping",
                    args=(
                        self._parse(
                            _object(
                                cast(dict[object, object], additional), dataset, path
                            ),
                            dataset,
                            f"{path}/additionalProperties",
                            (*parts, "Value"),
                        ),
                    ),
                )
            if not isinstance(additional, bool):
                raise ValueError(f"{dataset} {path}: invalid additionalProperties.")
            name = forced_name or self._path_name(dataset, parts)
            if forced_name is None:
                self._reserve(name, f"{dataset} {path}", dataset, path)
            self._parse_object(schema, dataset, path, name, parts)
            return ModelType("model", name=name)
        raise ValueError(f"{dataset} {path}: unsupported schema type {kind!r}.")

    @staticmethod
    def _path_name(dataset: str, parts: tuple[str, ...]) -> str:
        return "_".join(
            (_type_name(dataset), *(part[:1].upper() + part[1:] for part in parts))
        )

    def _parse_object(
        self,
        schema: JsonObject,
        dataset: str,
        path: str,
        name: str,
        parts: tuple[str, ...],
    ) -> None:
        if name in self.models:
            return
        unsupported = sorted(set(schema) - _SUPPORTED)
        if unsupported:
            raise ValueError(
                f"{dataset} {path}: unsupported keyword {unsupported[0]!r}."
            )
        properties = _object(
            schema.get("properties", {}), dataset, f"{path}/properties"
        )
        raw_required = schema.get("required", [])
        if not isinstance(raw_required, list):
            raise TypeError(f"{dataset} {path}: invalid required properties.")
        required_items = cast(list[object], raw_required)
        required = [item for item in required_items if isinstance(item, str)]
        if (
            len(required) != len(required_items)
            or len(set(required)) != len(required)
            or not set(required).issubset(properties)
        ):
            raise ValueError(f"{dataset} {path}: invalid required properties.")
        model = Model(name, shared=name in self._shared_names)
        self.models[name] = model
        for field_name, raw in sorted(properties.items()):
            _identifier(field_name, dataset, f"{path}/properties/{field_name}")
            child_path = f"{path}/properties/{field_name}"
            child = self._parse(
                _object(raw, dataset, child_path),
                dataset,
                child_path,
                (*parts, field_name),
            )
            if child.kind == "localized" and field_name not in required:
                # Retrieval returns None when an optional value has no translation.
                child = ModelType("nullable", args=(child,))
            model.fields.append(ModelField(field_name, child, field_name in required))
