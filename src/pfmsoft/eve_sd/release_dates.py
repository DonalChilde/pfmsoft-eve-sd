"""Parse stored release timestamps using a strict timezone-aware UTC contract.

Release date ordering is used for rollback and history retention, so naive
timestamps are treated as corrupted data rather than interpreted in the
machine's local timezone.
"""

from datetime import UTC, datetime

from pfmsoft.eve_sd.errors import ReleaseIntegrityError


def parse_release_date(value: object, release_id: str) -> datetime:
    """Parse a stored ISO-8601 timestamp and normalize it to UTC.

    Args:
        value: Stored timestamp, expected to be a timezone-aware string.
        release_id: Release identifier for contextual integrity errors.

    Returns:
        The timestamp converted to UTC.

    Raises:
        ReleaseIntegrityError: If the value is malformed or has no timezone.
    """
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
