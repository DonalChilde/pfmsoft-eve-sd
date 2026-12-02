"""Serialization helpers shared by report models."""

import json

import msgspec


def report_json(value: object, *, indent: int | None = None) -> str:
    """Encode a report as JSON with optional indentation."""
    encoded = msgspec.json.encode(value)
    if indent == 0:
        return json.dumps(msgspec.json.decode(encoded), indent=0, ensure_ascii=False)
    if indent is not None:
        encoded = msgspec.json.format(encoded, indent=indent)
    return encoded.decode("utf-8")
