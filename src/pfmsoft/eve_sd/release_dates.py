"""Parsing for stored release timestamps."""

from datetime import UTC, datetime

from pfmsoft.eve_sd.errors import ReleaseIntegrityError


def parse_release_date(value: object, release_id: str) -> datetime:
    """Parse a timezone-aware stored release timestamp as UTC."""
    if not isinstance(value, str):
        raise ReleaseIntegrityError(
            f"Release {release_id!r} has an invalid stored date."
        )
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError as error:
        raise ReleaseIntegrityError(
            f"Release {release_id!r} has an invalid stored date."
        ) from error
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        raise ReleaseIntegrityError(
            f"Release {release_id!r} stored date has no timezone."
        )
    return parsed.astimezone(UTC)
