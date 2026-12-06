"""Tests for release-aware database queries and rollback."""

import json
from pathlib import Path

import pytest

from pfmsoft.eve_sd import SdeDatabase
from pfmsoft.eve_sd.errors import (
    DatasetNotFoundError,
    InvalidRecordKeyError,
    ReleaseIntegrityError,
    ReleaseNotFoundError,
    RollbackError,
)

INTEGER_SCHEMA = {
    "type": "object",
    "x-sde-key": "id",
    "properties": {
        "id": {"type": "integer"},
        "published": {"type": "boolean"},
    },
}
STRING_SCHEMA = {
    "type": "object",
    "x-sde-key": "name",
    "properties": {
        "name": {"type": "string"},
        "description": {"type": "string"},
    },
}


def _write_release(
    root: Path,
    *,
    release_id: str,
    release_date: str,
    tables: dict[str, tuple[str, dict[str, object], list[dict[str, object]]]],
) -> Path:
    """Write a small complete release containing typed-key datasets."""
    release_dir = root / release_id
    data_dir = release_dir / "data"
    schemas_dir = release_dir / "schemas"
    data_dir.mkdir(parents=True)
    schemas_dir.mkdir()
    manifest_tables: dict[str, object] = {}
    for name, (version, schema, records) in tables.items():
        manifest_tables[name] = {
            "version": version,
            "jsonl": {
                "url": f"https://example.test/{release_id}/{name}.jsonl",
                "recordSchemaUrl": (
                    f"https://example.test/{release_id}/{name}.schema.json"
                ),
            },
        }
        (data_dir / f"{name}.jsonl").write_text(
            "".join(json.dumps(record) + "\n" for record in records),
            encoding="utf-8",
        )
        (schemas_dir / f"{name}.schema.json").write_text(
            json.dumps(schema), encoding="utf-8"
        )
    manifest = {
        "release": release_id,
        "buildNumber": int(release_date[:4]),
        "releaseDate": release_date,
        "tables": manifest_tables,
    }
    (release_dir / f"{release_id}-manifest.json").write_text(
        json.dumps(manifest), encoding="utf-8"
    )
    return release_dir


def _release_tables(
    *,
    types_version: str,
    types_records: list[dict[str, object]],
) -> dict[str, tuple[str, dict[str, object], list[dict[str, object]]]]:
    """Return shared dataset fixtures with a selectable type data version."""
    return {
        "types": (types_version, INTEGER_SCHEMA, types_records),
        "names": (
            "names-v1",
            STRING_SCHEMA,
            [
                {"name": "1", "description": "numeric-looking string key"},
                {"name": "Alpha", "description": "alphabetic key"},
            ],
        ),
    }


def test_release_aware_queries_preserve_key_types_and_provenance(
    tmp_path: Path,
) -> None:
    """Queries select current or historical snapshots with typed keys."""
    first = _write_release(
        tmp_path,
        release_id="20261201T110701Z",
        release_date="2026-12-01T11:07:01Z",
        tables=_release_tables(
            types_version="types-v1",
            types_records=[
                {"id": 2, "published": False, "name": "two"},
                {"id": 1, "published": True, "name": "one"},
            ],
        ),
    )
    second = _write_release(
        tmp_path,
        release_id="20261202T110648Z",
        release_date="2026-12-02T11:06:48Z",
        tables=_release_tables(
            types_version="types-v2",
            types_records=[{"id": 10, "published": True, "name": "ten"}],
        ),
    )

    with SdeDatabase.create(tmp_path / "sde.db", tenant="tranquility") as database:
        database.import_release(first)
        database.import_release(second)

        releases = database.list_releases()
        assert [item.release_id for item in releases] == [
            "20261202T110648Z",
            "20261201T110701Z",
        ]
        assert [item.is_current for item in releases] == [True, False]
        assert database.get_release().release_id == "20261202T110648Z"
        assert (
            database.get_release(release="20261201T110701Z").release_id
            == "20261201T110701Z"
        )
        assert [
            (item.name, item.version, item.release_id, item.has_published)
            for item in database.list_datasets()
        ] == [
            ("names", "names-v1", "20261202T110648Z", False),
            ("types", "types-v2", "20261202T110648Z", True),
        ]
        assert [
            (item.name, item.version)
            for item in database.list_datasets(release="20261201T110701Z")
        ] == [("names", "names-v1"), ("types", "types-v1")]
        assert database.get_schema("names") == STRING_SCHEMA
        assert database.count("types") == 1
        assert database.count("types", release="20261201T110701Z") == 2
        assert database.get_record("types", 10) == {
            "id": 10,
            "published": True,
            "name": "ten",
        }
        assert database.get_record("types", 99) is None
        assert database.get_record("names", "1") == {
            "name": "1",
            "description": "numeric-looking string key",
        }
        assert database.get_records("names") == [
            ("1", {"name": "1", "description": "numeric-looking string key"}),
            ("Alpha", {"name": "Alpha", "description": "alphabetic key"}),
        ]
        assert database.get_records("types") == [
            (10, {"id": 10, "published": True, "name": "ten"})
        ]
        assert database.get_records(
            "types",
            release="20261201T110701Z",
            limit=1,
            offset=1,
        ) == [(2, {"id": 2, "published": False, "name": "two"})]

        with pytest.raises(InvalidRecordKeyError):
            database.get_record("types", "10")
        with pytest.raises(DatasetNotFoundError):
            database.count("missing")
        with pytest.raises(ReleaseNotFoundError):
            database.get_schema("types", release="not-retained")
        with pytest.raises(ValueError):
            database.get_records("types", limit=0)
        with pytest.raises(ValueError):
            database.get_records("types", offset=-1)


def test_current_queries_report_no_release_for_empty_database(
    tmp_path: Path,
) -> None:
    """Current-snapshot APIs fail clearly until a release is imported."""
    with SdeDatabase.create(tmp_path / "sde.db", tenant="tranquility") as database:
        assert database.list_releases() == []
        with pytest.raises(ReleaseNotFoundError):
            database.get_release()
        with pytest.raises(ReleaseNotFoundError):
            database.list_datasets()
        with pytest.raises(ReleaseNotFoundError):
            database.count("types")


def test_release_list_orders_by_utc_date_then_release_id(tmp_path: Path) -> None:
    """Release listing handles timestamp precision and equal-date ties."""
    earlier = _write_release(
        tmp_path,
        release_id="release-early",
        release_date="2026-12-02T11:06:48Z",
        tables={},
    )
    later = _write_release(
        tmp_path,
        release_id="release-later",
        release_date="2026-12-02T11:06:48.500Z",
        tables={},
    )
    tied = _write_release(
        tmp_path,
        release_id="release-tie",
        release_date="2026-12-02T11:06:48.500Z",
        tables={},
    )

    with SdeDatabase.create(tmp_path / "sde.db", tenant="tranquility") as database:
        database.import_release(earlier)
        database.import_release(later)
        database.import_release(tied)

        assert [item.release_id for item in database.list_releases()] == [
            "release-tie",
            "release-later",
            "release-early",
        ]


def test_rollback_switches_to_intact_older_release_and_keeps_history(
    tmp_path: Path,
) -> None:
    """Rollback changes only the current pointer after validating the snapshot."""
    first = _write_release(
        tmp_path,
        release_id="20261201T110701Z",
        release_date="2026-12-01T11:07:01Z",
        tables=_release_tables(
            types_version="types-v1",
            types_records=[{"id": 1, "published": True, "name": "one"}],
        ),
    )
    second = _write_release(
        tmp_path,
        release_id="20261202T110648Z",
        release_date="2026-12-02T11:06:48Z",
        tables=_release_tables(
            types_version="types-v2",
            types_records=[{"id": 2, "published": True, "name": "two"}],
        ),
    )

    with SdeDatabase.create(tmp_path / "sde.db", tenant="tranquility") as database:
        database.import_release(first)
        database.import_release(second)

        result = database.rollback(release="20261201T110701Z")

        assert result.previous_release_id == "20261202T110648Z"
        assert result.current_release_id == "20261201T110701Z"
        assert database.get_release().release_id == "20261201T110701Z"
        assert [item.release_id for item in database.list_releases()] == [
            "20261202T110648Z",
            "20261201T110701Z",
        ]
        assert database.get_record("types", 1) == {
            "id": 1,
            "published": True,
            "name": "one",
        }
        no_op = database.rollback(release="20261201T110701Z")
        assert no_op.previous_release_id == "20261201T110701Z"
        assert no_op.current_release_id == "20261201T110701Z"


def test_rollback_rejects_unknown_newer_and_corrupt_targets_atomically(
    tmp_path: Path,
) -> None:
    """Invalid rollback targets never change the active release."""
    first = _write_release(
        tmp_path,
        release_id="20261201T110701Z",
        release_date="2026-12-01T11:07:01Z",
        tables=_release_tables(
            types_version="types-v1",
            types_records=[{"id": 1, "published": True, "name": "one"}],
        ),
    )
    second = _write_release(
        tmp_path,
        release_id="20261202T110648Z",
        release_date="2026-12-02T11:06:48Z",
        tables=_release_tables(
            types_version="types-v2",
            types_records=[{"id": 2, "published": True, "name": "two"}],
        ),
    )

    with SdeDatabase.create(tmp_path / "sde.db", tenant="tranquility") as database:
        database.import_release(first)
        database.import_release(second)

        with pytest.raises(ReleaseNotFoundError):
            database.rollback(release="unknown")
        assert database.get_release().release_id == "20261202T110648Z"

        database.rollback(release="20261201T110701Z")
        with pytest.raises(RollbackError, match="newer"):
            database.rollback(release="20261202T110648Z")
        assert database.get_release().release_id == "20261201T110701Z"


def test_rollback_rejects_corrupt_target_without_changing_current(
    tmp_path: Path,
) -> None:
    """Corrupt record content prevents activation of an older snapshot."""
    first = _write_release(
        tmp_path,
        release_id="20261201T110701Z",
        release_date="2026-12-01T11:07:01Z",
        tables=_release_tables(
            types_version="types-v1",
            types_records=[{"id": 1, "published": True, "name": "one"}],
        ),
    )
    second = _write_release(
        tmp_path,
        release_id="20261202T110648Z",
        release_date="2026-12-02T11:06:48Z",
        tables=_release_tables(
            types_version="types-v2",
            types_records=[{"id": 2, "published": True, "name": "two"}],
        ),
    )

    with SdeDatabase.create(tmp_path / "sde.db", tenant="tranquility") as database:
        database.import_release(first)
        database.import_release(second)
        content_id = database.connection.execute(
            """
            SELECT content_id FROM dataset_content
            WHERE dataset_name = 'types' AND data_version = 'types-v1'
            """
        ).fetchone()[0]
        database.connection.execute(
            "UPDATE records_int SET record_json = ? WHERE content_id = ?",
            (b'{"id":1,"published":false}', content_id),
        )
        database.connection.commit()

        with pytest.raises(ReleaseIntegrityError, match="integrity"):
            database.rollback(release="20261201T110701Z")
        assert database.get_release().release_id == "20261202T110648Z"


@pytest.mark.parametrize(
    ("content", "message"),
    [(b"{bad", "is invalid JSON"), (b"[1]", "is not an object")],
)
def test_corrupt_stored_record_raises_integrity_error(
    tmp_path: Path, content: bytes, message: str
) -> None:
    """Stored record bytes must decode as JSON objects."""
    release = _write_release(
        tmp_path,
        release_id="20261201T110701Z",
        release_date="2026-12-01T11:07:01Z",
        tables=_release_tables(
            types_version="types-v1",
            types_records=[{"id": 1, "published": True, "name": "one"}],
        ),
    )

    with SdeDatabase.create(tmp_path / "sde.db", tenant="tranquility") as database:
        database.import_release(release)
        database.connection.execute(
            "UPDATE records_int SET record_json = ?", (content,)
        )
        database.connection.commit()

        with pytest.raises(ReleaseIntegrityError, match=message):
            database.get_record("types", 1)
