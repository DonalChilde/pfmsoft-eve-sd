"""Schema-guided localization of decoded record values."""

import logging
import re
from dataclasses import dataclass, field
from enum import StrEnum
from typing import Literal, TypeGuard, cast
from urllib.parse import unquote

logger = logging.getLogger(__name__)


class LocalizedLanguage(StrEnum):
    """A language supported by localized SDE fields."""

    DE = "de"
    EN = "en"
    ES = "es"
    FR = "fr"
    JA = "ja"
    KO = "ko"
    RU = "ru"
    ZH = "zh"


def normalize_localized_language(
    value: object,
) -> LocalizedLanguage:
    """Return a supported language selector.

    Raises:
        TypeError: If ``value`` is not a string or ``LocalizedLanguage``.
        ValueError: If ``value`` is not a supported language code.
    """
    if isinstance(value, LocalizedLanguage):
        return value
    if not isinstance(value, str):
        raise TypeError("localized must be a supported language code.")
    try:
        return LocalizedLanguage(value)
    except ValueError as error:
        choices = ", ".join(language.value for language in LocalizedLanguage)
        raise ValueError(
            f"Unsupported localized language {value!r}; expected one of {choices}."
        ) from error


class LocalizationError(ValueError):
    """A schema or localized value cannot be processed safely."""


def _is_json_object(value: object) -> TypeGuard[dict[str, object]]:
    if not isinstance(value, dict):
        return False
    return all(isinstance(key, str) for key in cast(dict[object, object], value))


def _is_json_array(value: object) -> TypeGuard[list[object]]:
    return isinstance(value, list)


@dataclass(slots=True)
class _SchemaNode:
    kind: Literal["identity", "localized", "object", "array"] = "identity"
    properties: dict[str, _SchemaNode] = field(init=False)
    required: frozenset[str] = frozenset()
    items: _SchemaNode | None = None
    additional: _SchemaNode | None = None
    # Set by _mark_localized once the whole (possibly recursive) graph exists.
    localized: bool = field(init=False, default=False)
    localized_properties: tuple[tuple[str, _SchemaNode, bool], ...] = field(
        init=False, default=()
    )

    def __post_init__(self) -> None:
        self.properties = {}


type _Path = tuple[str | int, ...]


@dataclass(slots=True)
class _RecordContext:
    """Identify a record in messages, formatting only when one is needed."""

    release_id: str
    dataset: str
    language: LocalizedLanguage
    record_key: int | str | None
    line_number: int | None

    def __str__(self) -> str:
        details = [
            f"release {self.release_id!r}",
            f"dataset {self.dataset!r}",
            f"language {self.language.value!r}",
        ]
        if self.record_key is not None:
            details.append(f"record {self.record_key!r}")
        if self.line_number is not None:
            details.append(f"line {self.line_number}")
        return ", ".join(details)


@dataclass(frozen=True, slots=True)
class LocalizationPlan:
    """Apply a compiled schema-guided language transformation to records."""

    language: LocalizedLanguage
    root: _SchemaNode

    def apply(
        self,
        record: dict[str, object],
        *,
        release_id: str,
        dataset: str,
        record_key: int | str | None = None,
        line_number: int | None = None,
    ) -> dict[str, object]:
        """Replace schema-identified localized values in one record, in place.

        Only branches whose schema can contain localized values are visited. Pass
        a freshly decoded record; it can be partly changed if an error is raised.

        Returns:
            The same record object.

        Raises:
            LocalizationError: If the record is not an object or a localized value
                is malformed.
        """
        result: object = record
        if self.root.localized:
            result = _apply_node(
                self.root,
                record,
                language=self.language,
                required=False,
                path=(),
                context=_RecordContext(
                    release_id, dataset, self.language, record_key, line_number
                ),
            )
        if result is not record or not isinstance(cast(object, record), dict):
            raise LocalizationError(
                f"Record for dataset {dataset!r} in release {release_id!r} "
                "is not an object."
            )
        return record


def prepare_localization(
    schema: dict[str, object],
    language: LocalizedLanguage,
) -> LocalizationPlan:
    """Compile the supported schema subset once for a record-read operation."""
    root = _SchemaNode()
    references: dict[str, _SchemaNode] = {}
    compiled = _compile_node(schema, schema, references)
    _copy_node(root, compiled)
    _mark_localized(root)
    return LocalizationPlan(language=language, root=root)


def _mark_localized(root: _SchemaNode) -> None:
    """Flag the nodes that can reach a localized value."""
    nodes: dict[int, _SchemaNode] = {}
    pending = [root]
    while pending:
        node = pending.pop()
        if id(node) not in nodes:
            nodes[id(node)] = node
            pending.extend(_children(node))

    # Repeat until stable because recursive schemas make the graph cyclic.
    changed = True
    while changed:
        changed = False
        for node in nodes.values():
            if not node.localized and (
                node.kind == "localized"
                or any(child.localized for child in _children(node))
            ):
                node.localized = changed = True

    for node in nodes.values():
        node.localized_properties = tuple(
            (name, child, name in node.required)
            for name, child in node.properties.items()
            if child.localized
        )


def _children(node: _SchemaNode) -> list[_SchemaNode]:
    children = list(node.properties.values())
    children.extend(
        child for child in (node.items, node.additional) if child is not None
    )
    return children


def _compile_node(
    schema: object,
    root: dict[str, object],
    references: dict[str, _SchemaNode],
) -> _SchemaNode:
    if not _is_json_object(schema):
        raise LocalizationError("A traversed record schema node is not an object.")

    unsupported_keywords = (
        "allOf",
        "anyOf",
        "oneOf",
        "not",
        "if",
        "then",
        "else",
        "patternProperties",
    )
    for keyword in unsupported_keywords:
        if keyword in schema and _contains_localized_reference(
            schema[keyword], root, frozenset()
        ):
            raise LocalizationError(
                f"Localized references under {keyword!r} are unsupported."
            )

    if "$ref" in schema:
        reference = schema["$ref"]
        if not isinstance(reference, str) or set(schema) != {"$ref"}:
            raise LocalizationError("Unsupported localized schema reference.")
        if reference == "#/$defs/Localized":
            _validate_localized_definition(root)
            return _SchemaNode(kind="localized")
        if reference in references:
            return references[reference]

        target = _resolve_reference(root, reference)
        node = _SchemaNode()
        references[reference] = node
        compiled = _compile_node(target, root, references)
        _copy_node(node, compiled)
        return node

    schema_type = schema.get("type")
    if _is_json_array(schema_type):
        if len(schema_type) == 2 and "null" in schema_type:
            # Null values pass through unchanged, so traverse as the other type.
            schema_type = next((item for item in schema_type if item != "null"), None)
        elif _contains_localized_reference(schema, root, frozenset()):
            raise LocalizationError(
                "Localized references under a type union are unsupported."
            )

    match schema_type:
        case "object":
            raw_properties = schema.get("properties", {})
            raw_required = schema.get("required", [])
            raw_additional = schema.get("additionalProperties", False)
            if not _is_json_object(raw_properties):
                raise LocalizationError("Object schema properties are not an object.")
            if not _is_json_array(raw_required) or any(
                not isinstance(name, str) for name in raw_required
            ):
                raise LocalizationError("Object schema required fields are invalid.")
            if not (
                _is_json_object(raw_additional) or isinstance(raw_additional, bool)
            ):
                raise LocalizationError(
                    "Object schema additionalProperties is invalid."
                )

            properties = {
                name: _compile_node(child, root, references)
                for name, child in raw_properties.items()
            }
            additional = (
                _compile_node(raw_additional, root, references)
                if _is_json_object(raw_additional)
                else None
            )
            required = frozenset(name for name in raw_required if isinstance(name, str))
            node = _SchemaNode(
                kind="object",
                required=required,
                additional=additional,
            )
            node.properties = properties
            return node
        case "array":
            raw_items = schema.get("items")
            if raw_items is None:
                return _SchemaNode(kind="array")
            return _SchemaNode(
                kind="array",
                items=_compile_node(raw_items, root, references),
            )
        case _:
            return _SchemaNode()


def _validate_localized_definition(root: dict[str, object]) -> None:
    target = _resolve_reference(root, "#/$defs/Localized")
    if not _is_json_object(target) or target.get("type") != "object":
        raise LocalizationError("The Localized definition is not an object schema.")
    properties = target.get("properties")
    if not _is_json_object(properties):
        raise LocalizationError("The Localized definition has no properties object.")
    languages = {language.value for language in LocalizedLanguage}
    if set(properties) != languages:
        raise LocalizationError("The Localized definition has unsupported languages.")
    for language, property_schema in properties.items():
        if (
            not _is_json_object(property_schema)
            or property_schema.get("type") != "string"
        ):
            raise LocalizationError(
                f"The Localized property {language!r} is not a string schema."
            )
    if (
        target.get("required") != ["en"]
        or target.get("additionalProperties") is not False
    ):
        raise LocalizationError("The Localized definition has an incompatible shape.")


def _resolve_reference(root: dict[str, object], reference: str) -> object:
    if not reference.startswith("#/"):
        raise LocalizationError(f"Unsupported schema reference {reference!r}.")
    try:
        tokens = unquote(reference[2:], errors="strict").split("/")
    except UnicodeDecodeError as error:
        raise LocalizationError(f"Invalid schema reference {reference!r}.") from error

    current: object = root
    for token in tokens:
        if re.search(r"~(?![01])", token):
            raise LocalizationError(f"Invalid schema reference {reference!r}.")
        key = token.replace("~1", "/").replace("~0", "~")
        if not _is_json_object(current) or key not in current:
            raise LocalizationError(f"Unresolved schema reference {reference!r}.")
        current = current[key]
    return current


def _contains_localized_reference(
    value: object,
    root: dict[str, object],
    active: frozenset[str],
) -> bool:
    if _is_json_array(value):
        return any(_contains_localized_reference(item, root, active) for item in value)
    if not _is_json_object(value):
        return False

    reference = value.get("$ref")
    if isinstance(reference, str):
        if reference == "#/$defs/Localized":
            return True
        if reference not in active:
            target = _resolve_reference(root, reference)
            if _contains_localized_reference(target, root, active | {reference}):
                return True
    return any(
        _contains_localized_reference(child, root, active)
        for key, child in value.items()
        if key != "$ref"
    )


def _copy_node(target: _SchemaNode, source: _SchemaNode) -> None:
    target.kind = source.kind
    target.properties = source.properties
    target.required = source.required
    target.items = source.items
    target.additional = source.additional


def _apply_node(
    node: _SchemaNode,
    value: object,
    *,
    language: LocalizedLanguage,
    required: bool,
    path: _Path,
    context: _RecordContext,
) -> object:
    """Localize a value whose node is flagged, mutating its containers.

    Containers are not checked for string keys because decoded JSON guarantees it.
    """
    match node.kind:
        case "localized":
            return _select_translation(
                value,
                language=language,
                required=required,
                path=path,
                context=context,
            )
        case "object" if isinstance(value, dict):
            members = cast(dict[str, object], value)
            additional = node.additional
            if additional is not None and additional.localized:
                # Any member can be localized, so every key must be checked.
                for key, child_value in members.items():
                    child = node.properties.get(key)
                    child_required = key in node.required
                    if child is None:
                        child, child_required = additional, True
                    if child.localized:
                        members[key] = _apply_node(
                            child,
                            child_value,
                            language=language,
                            required=child_required,
                            path=(*path, key),
                            context=context,
                        )
            else:
                for key, child, child_required in node.localized_properties:
                    if key in members:
                        members[key] = _apply_node(
                            child,
                            members[key],
                            language=language,
                            required=child_required,
                            path=(*path, key),
                            context=context,
                        )
        case "array" if node.items is not None and isinstance(value, list):
            elements = cast(list[object], value)
            for index, item in enumerate(elements):
                elements[index] = _apply_node(
                    node.items,
                    item,
                    language=language,
                    required=True,
                    path=(*path, index),
                    context=context,
                )
        case _:
            pass
    return value


def _select_translation(
    value: object,
    *,
    language: LocalizedLanguage,
    required: bool,
    path: _Path,
    context: _RecordContext,
) -> str | None:
    if not isinstance(value, dict):
        raise LocalizationError(
            f"Localized value at {_format_path(path)} in {context} is not an object."
        )
    translations = cast(dict[str, object], value)

    requested = translations.get(language.value, _MISSING)
    if requested is not _MISSING:
        if not isinstance(requested, str):
            raise LocalizationError(
                f"Localized value at {_format_path(path)} in {context} has a "
                f"non-string {language.value!r} translation."
            )
        return requested

    english = translations.get("en", _MISSING)
    if english is not _MISSING:
        if not isinstance(english, str):
            raise LocalizationError(
                f"Localized value at {_format_path(path)} in {context} has a "
                "non-string 'en' fallback."
            )
        return english

    result = "NotAvailable" if required else None
    logger.warning(
        "Localized value at %s in %s has no translation for requested language "
        "%r or fallback 'en'; returning %r.",
        _format_path(path),
        context,
        language.value,
        result,
    )
    return result


def _format_path(path: _Path) -> str:
    return "$" + "".join(
        f"[{part}]" if isinstance(part, int) else f".{part}" for part in path
    )


_MISSING = object()
