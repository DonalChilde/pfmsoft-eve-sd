"""Tests for retained release history purging."""

import json
from collections.abc import Mapping
from pathlib import Path

import pytest

from pfmsoft.eve_sd import SdeDatabase
from pfmsoft.eve_sd.errors import (
    ReleaseIntegrityError,
    ReleaseNotFoundError,
)

SCHEMA_V1 = {
    "type": "object",
    "x-sde-key": "id",
    "properties": {
        "id": {"type": "integer"},
        "published": {"type": "boolean"},
    },
}
SCHEMA_V2 = {
    **SCHEMA_V1,
    "properties": {
        **SCHEMA_V1["properties"],
        "optionalName": {"type": "string"},
    },
}
RECORDS = [{"id": 1, "published": True}]


def _write_release(
    root: Path,
    *,
    release_id: str,
    release_date: str,
    version: str,
    schema: Mapping[str, object],
) -> Path:
    """Create one small release directory."""
    release_dir = root / release_id
    (release_dir / "data").mkdir(parents=True)
    (release_dir / "schemas").mkdir()
    manifest = {
        "release": release_id,
        "buildNumber": int(release_date[:4]),
        "releaseDate": release_date,
        "tables": {
            "types": {
                "version": version,
                "jsonl": {
                    "url": f"https://example.test/{release_id}/types.jsonl",
                    "recordSchemaUrl": (
                        f"https://example.test/{release_id}/types.schema.json"
                    ),
                },
            }
        },
    }
    (release_dir / f"{release_id}-manifest.json").write_text(
        json.dumps(manifest), encoding="utf-8"
    )
    (release_dir / "data" / "types.jsonl").write_text(
        "".join(json.dumps(record) + "\n" for record in RECORDS),
        encoding="utf-8",
    )
    (release_dir / "schemas" / "types.schema.json").write_text(
        json.dumps(schema), encoding="utf-8"
    )
    return release_dir


def _three_releases(root: Path) -> tuple[Path, Path, Path]:
    """Create three releases with shared content and schema variations."""
    first = _write_release(
        root,
        release_id="20261201T110701Z",
        release_date="2026-12-01T11:07:01Z",
        version="types-v1",
        schema=SCHEMA_V1,
    )
    second = _write_release(
        root,
        release_id="20261202T110648Z",
        release_date="2026-12-02T11:06:48Z",
        version="types-v1",
        schema=SCHEMA_V2,
    )
    third = _write_release(
        root,
        release_id="20261203T110648Z",
        release_date="2026-12-03T11:06:48Z",
        version="types-v3",
        schema=SCHEMA_V2,
    )
    return first, second, third


@pytest.mark.parametrize(
    (
        "current_id",
        "oldest_id",
        "retained_ids",
        "removed_ids",
        "content_count",
        "schema_count",
    ),
    [
        (
            "20261203T110648Z",
            "20261202T110648Z",
            ("20261203T110648Z", "20261202T110648Z"),
            ("20261201T110701Z",),
            0,
            1,
        ),
        (
            "20261202T110648Z",
            "20261201T110701Z",
            ("20261202T110648Z", "20261201T110701Z"),
            ("20261203T110648Z",),
            1,
            0,
        ),
        (
            "20261202T110648Z",
            "20261202T110648Z",
            ("20261202T110648Z",),
            ("20261203T110648Z", "20261201T110701Z"),
            1,
            1,
        ),
    ],
)
def test_retain_release_range_previews_then_prunes_outside_range(
    tmp_path: Path,
    current_id: str,
    oldest_id: str,
    retained_ids: tuple[str, ...],
    removed_ids: tuple[str, ...],
    content_count: int,
    schema_count: int,
) -> None:
    """Preview is read-only; apply retains the inclusive range and shared data."""
    first, second, third = _three_releases(tmp_path)

    with SdeDatabase.init(tmp_path / "sde.db", tenant="tranquility") as database:
        for release in (first, second, third):
            database.sync(release)

        preview = database.retain_release_range(
            current=current_id,
            oldest=oldest_id,
        )

        assert preview.dry_run is True
        assert preview.previous_current_release_id == "20261203T110648Z"
        assert preview.current_release_id == current_id
        assert preview.oldest_release_id == oldest_id
        assert preview.retained_release_ids == retained_ids
        assert preview.removed_release_ids == removed_ids
        assert preview.dataset_content_count == content_count
        assert preview.schema_count == schema_count
        assert [item.release_id for item in database.list_releases()] == [
            "20261203T110648Z",
            "20261202T110648Z",
            "20261201T110701Z",
        ]

        result = database.retain_release_range(
            current=current_id,
            oldest=oldest_id,
            dry_run=False,
        )

        assert result.dry_run is False
        assert result.retained_release_ids == retained_ids
        assert result.removed_release_ids == removed_ids
        assert result.dataset_content_count == content_count
        assert result.schema_count == schema_count
        assert (
            tuple(item.release_id for item in database.list_releases()) == retained_ids
        )
        assert database.get_release().release_id == current_id
        assert database.connection.execute(
            """
            SELECT COUNT(*) FROM dataset_content AS dc
            WHERE NOT EXISTS (
                SELECT 1 FROM release_datasets AS rd
                WHERE rd.content_id = dc.content_id
            )
            """
        ).fetchone() == (0,)
        assert database.connection.execute(
            """
            SELECT COUNT(*) FROM schemas AS s
            WHERE NOT EXISTS (
                SELECT 1 FROM release_datasets AS rd
                WHERE rd.schema_hash = s.schema_hash
            )
            """
        ).fetchone() == (0,)


def test_retain_release_range_rejects_missing_or_reversed_bounds(
    tmp_path: Path,
) -> None:
    """Invalid retention boundaries leave current release and history unchanged."""
    first, second, third = _three_releases(tmp_path)

    with SdeDatabase.init(tmp_path / "sde.db", tenant="tranquility") as database:
        for release in (first, second, third):
            database.sync(release)

        with pytest.raises(ReleaseNotFoundError):
            database.retain_release_range(
                current="unknown",
                oldest="20261201T110701Z",
                dry_run=False,
            )
        with pytest.raises(ReleaseNotFoundError):
            database.retain_release_range(
                current="20261202T110648Z",
                oldest="unknown",
                dry_run=False,
            )
        with pytest.raises(ValueError, match="newer"):
            database.retain_release_range(
                current="20261202T110648Z",
                oldest="20261203T110648Z",
                dry_run=False,
            )

        assert database.get_release().release_id == "20261203T110648Z"
        assert [item.release_id for item in database.list_releases()] == [
            "20261203T110648Z",
            "20261202T110648Z",
            "20261201T110701Z",
        ]


def test_retain_release_range_rejects_corrupt_current_target(
    tmp_path: Path,
) -> None:
    """A corrupt current target is not activated or used to prune history."""
    first, second, third = _three_releases(tmp_path)

    with SdeDatabase.init(tmp_path / "sde.db", tenant="tranquility") as database:
        for release in (first, second, third):
            database.sync(release)
        database.connection.execute(
            "UPDATE releases SET manifest_json = ? WHERE release_id = ?",
            (b"{}", "20261202T110648Z"),
        )
        database.connection.commit()

        with pytest.raises(ReleaseIntegrityError, match="integrity"):
            database.retain_release_range(
                current="20261202T110648Z",
                oldest="20261201T110701Z",
                dry_run=False,
            )

        assert database.get_release().release_id == "20261203T110648Z"
        assert [item.release_id for item in database.list_releases()] == [
            "20261203T110648Z",
            "20261202T110648Z",
            "20261201T110701Z",
        ]
