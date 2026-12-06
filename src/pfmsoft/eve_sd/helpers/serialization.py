"""Serialization helpers for reports and YAML output."""

import json
import sys

import msgspec


def encode_yaml(value: object, *, context: str) -> str:
    """Encode YAML, warning on stderr if values will change type.

    Args:
        value: YAML-compatible data to encode.
        context: Description of the output for the warning.

    Returns:
        YAML text.
    """
    pending = [value]
    visited: set[int] = set()
    lossy_types: set[str] = set()
    while pending:
        current = pending.pop()
        if isinstance(current, (bytes, bytearray, memoryview)):
            lossy_types.add(type(current).__name__)
        elif isinstance(current, (dict, list, tuple, set, frozenset)):
            if isinstance(current, (tuple, set, frozenset)):
                lossy_types.add(type(current).__name__)
            if id(current) in visited:
                continue
            visited.add(id(current))
            if isinstance(current, dict):
                pending.extend(current.keys())
                pending.extend(current.values())
            else:
                pending.extend(current)
    if lossy_types:
        print(
            f"Warning: YAML output for {context} changes the types of "
            f"{', '.join(sorted(lossy_types))}; binary values become strings "
            "and sets or tuples become lists.",
            file=sys.stderr,
        )
    return msgspec.yaml.encode(value).decode("utf-8")


def report_json(value: object, *, indent: int | None = None) -> str:
    """Encode a report as JSON with optional indentation."""
    encoded = msgspec.json.encode(value)
    if indent == 0:
        return json.dumps(msgspec.json.decode(encoded), indent=0, ensure_ascii=False)
    if indent is not None:
        encoded = msgspec.json.format(encoded, indent=indent)
    return encoded.decode("utf-8")
