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

    def __post_init__(self) -> None:
        self.properties = {}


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
        """Transform only schema-identified localized values in one record."""
        context = _context(
            release_id=release_id,
            dataset=dataset,
            language=self.language,
            record_key=record_key,
            line_number=line_number,
        )
        result = _apply_node(
            self.root,
            record,
            language=self.language,
            required=False,
            path="$",
            context=context,
        )
        if not _is_json_object(result):
            raise LocalizationError(
                f"Record for dataset {dataset!r} in release {release_id!r} "
                "is not an object."
            )
        return result


def prepare_localization(
    schema: dict[str, object],
    language: LocalizedLanguage,
) -> LocalizationPlan:
    """Compile the supported schema subset once for a record-read operation."""
    root = _SchemaNode()
    references: dict[str, _SchemaNode] = {}
    compiled = _compile_node(schema, schema, references)
    _copy_node(root, compiled)
    return LocalizationPlan(language=language, root=root)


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
    path: str,
    context: str,
) -> object:
    match node.kind:
        case "localized":
            return _select_translation(
                value,
                language=language,
                required=required,
                path=path,
                context=context,
            )
        case "object":
            if not _is_json_object(value):
                return value
            result: dict[str, object] = {}
            for key, child_value in value.items():
                child = node.properties.get(key)
                child_required = key in node.required
                if child is None:
                    child = node.additional
                    child_required = child is not None
                result[key] = (
                    child_value
                    if child is None
                    else _apply_node(
                        child,
                        child_value,
                        language=language,
                        required=child_required,
                        path=f"{path}.{key}",
                        context=context,
                    )
                )
            return result
        case "array":
            if not _is_json_array(value) or node.items is None:
                return value
            return [
                _apply_node(
                    node.items,
                    item,
                    language=language,
                    required=True,
                    path=f"{path}[{index}]",
                    context=context,
                )
                for index, item in enumerate(value)
            ]
        case _:
            return value


def _select_translation(
    value: object,
    *,
    language: LocalizedLanguage,
    required: bool,
    path: str,
    context: str,
) -> str | None:
    if not _is_json_object(value):
        raise LocalizationError(
            f"Localized value at {path} in {context} is not an object."
        )

    requested = value.get(language.value, _MISSING)
    if requested is not _MISSING:
        if not isinstance(requested, str):
            raise LocalizationError(
                f"Localized value at {path} in {context} has a non-string "
                f"{language.value!r} translation."
            )
        return requested

    english = value.get("en", _MISSING)
    if english is not _MISSING:
        if not isinstance(english, str):
            raise LocalizationError(
                f"Localized value at {path} in {context} has a non-string "
                "'en' fallback."
            )
        return english

    result = "NotAvailable" if required else None
    logger.warning(
        "Localized value at %s in %s has no translation for requested language "
        "%r or fallback 'en'; returning %r.",
        path,
        context,
        language.value,
        result,
    )
    return result


def _context(
    *,
    release_id: str,
    dataset: str,
    language: LocalizedLanguage,
    record_key: int | str | None,
    line_number: int | None,
) -> str:
    details = [
        f"release {release_id!r}",
        f"dataset {dataset!r}",
        f"language {language.value!r}",
    ]
    if record_key is not None:
        details.append(f"record {record_key!r}")
    if line_number is not None:
        details.append(f"line {line_number}")
    return ", ".join(details)


_MISSING = object()
