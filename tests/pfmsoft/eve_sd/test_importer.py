"""Tests for validating and importing complete downloaded releases."""

import json
from pathlib import Path

import msgspec
import pytest

from pfmsoft.eve_sd import SdeDatabase
from pfmsoft.eve_sd.errors import (
    IncompatibleSchemaError,
    ReleaseImportError,
    UpstreamInconsistencyError,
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
    "properties": {"name": {"type": "string"}},
}


def _write_release(
    root: Path,
    *,
    release_id: str,
    release_date: str,
    records: list[dict[str, object]],
    schema: dict[str, object] | None = None,
    version: str = "v1",
    dataset: str = "types",
) -> Path:
    """Create a small complete downloaded-release directory."""
    release_dir = root / release_id
    (release_dir / "data").mkdir(parents=True)
    (release_dir / "schemas").mkdir()
    manifest = {
        "release": release_id,
        "buildNumber": int(release_date[0:4]),
        "releaseDate": release_date,
        "tables": {
            dataset: {
                "version": version,
                "jsonl": {
                    "url": f"https://example.test/{release_id}/{dataset}.jsonl",
                    "recordSchemaUrl": (
                        f"https://example.test/{release_id}/{dataset}.schema.json"
                    ),
                },
            }
        },
    }
    (release_dir / f"{release_id}-manifest.json").write_text(
        json.dumps(manifest), encoding="utf-8"
    )
    (release_dir / "data" / f"{dataset}.jsonl").write_text(
        "".join(json.dumps(record) + "\n" for record in records),
        encoding="utf-8",
    )
    (release_dir / "schemas" / f"{dataset}.schema.json").write_text(
        json.dumps(schema if schema is not None else INTEGER_SCHEMA),
        encoding="utf-8",
    )
    return release_dir


def test_import_release_stores_records_schema_and_publication_index(
    tmp_path: Path,
) -> None:
    """Import stores the full records and the schema-directed publication index."""
    release = _write_release(
        tmp_path,
        release_id="20261201T110701Z",
        release_date="2026-12-01T11:07:01Z",
        records=[
            {"id": 2, "published": False, "name": "unpublished"},
            {"id": 1, "published": True, "name": "published"},
        ],
    )
    database_path = tmp_path / "sde.db"

    with SdeDatabase.create(database_path, tenant="tranquility") as database:
        result = database.import_release(release)

        assert result.release_id == "20261201T110701Z"
        assert result.added == ("types",)
        assert result.changed == ()
        assert result.reused == ()
        assert result.removed == ()
        assert database.connection.execute(
            "SELECT current_release_id FROM database_settings"
        ).fetchone() == ("20261201T110701Z",)
        assert database.connection.execute(
            "SELECT record_key, published, record_json "
            "FROM records_int ORDER BY record_key"
        ).fetchall() == [
            (
                1,
                1,
                msgspec.json.encode({"id": 1, "published": True, "name": "published"}),
            ),
            (
                2,
                0,
                msgspec.json.encode(
                    {"id": 2, "published": False, "name": "unpublished"}
                ),
            ),
        ]
        assert database.connection.execute(
            "SELECT COUNT(*) FROM schemas"
        ).fetchone() == (1,)


def test_schema_without_published_stores_null_publication_values(
    tmp_path: Path,
) -> None:
    """Records without a schema publication declaration are indexed as NULL."""
    release = _write_release(
        tmp_path,
        release_id="20261201T110701Z",
        release_date="2026-12-01T11:07:01Z",
        records=[{"name": "Alpha"}],
        schema=STRING_SCHEMA,
        dataset="names",
    )

    with SdeDatabase.create(tmp_path / "sde.db", tenant="tranquility") as database:
        database.import_release(release)

        assert database.connection.execute(
            "SELECT record_key, published FROM records_str"
        ).fetchall() == [("Alpha", None)]


@pytest.mark.parametrize(
    ("records", "schema"),
    [
        ([{"id": True, "published": True}], INTEGER_SCHEMA),
        ([{"id": 2**63, "published": True}], INTEGER_SCHEMA),
        ([{"id": 1}], INTEGER_SCHEMA),
        ([{"id": 1, "published": "yes"}], INTEGER_SCHEMA),
        ([{"id": 1, "published": True}, {"id": 1, "published": False}], INTEGER_SCHEMA),
        ([{"id": 1, "published": True}], {"x-sde-key": "id", "properties": {}}),
    ],
)
def test_invalid_release_is_rejected_without_publishing(
    tmp_path: Path,
    records: list[dict[str, object]],
    schema: dict[str, object],
) -> None:
    """Invalid record keys, publication values, and schemas do not publish."""
    release = _write_release(
        tmp_path,
        release_id="20261201T110701Z",
        release_date="2026-12-01T11:07:01Z",
        records=records,
        schema=schema,
    )

    with SdeDatabase.create(tmp_path / "sde.db", tenant="tranquility") as database:
        with pytest.raises(ReleaseImportError):
            database.import_release(release)

        assert database.connection.execute(
            "SELECT COUNT(*) FROM releases"
        ).fetchone() == (0,)
        assert database.connection.execute(
            "SELECT current_release_id FROM database_settings"
        ).fetchone() == (None,)


def test_import_reuses_identical_content_and_is_idempotent(tmp_path: Path) -> None:
    """Identical dataset versions share records and re-imports do not republish."""
    records = [{"id": 1, "published": True}]
    first = _write_release(
        tmp_path,
        release_id="20261201T110701Z",
        release_date="2026-12-01T11:07:01Z",
        records=records,
    )
    second = _write_release(
        tmp_path,
        release_id="20261202T110648Z",
        release_date="2026-12-02T11:06:48Z",
        records=records,
    )

    with SdeDatabase.create(tmp_path / "sde.db", tenant="tranquility") as database:
        database.import_release(first)
        result = database.import_release(second)

        assert result.added == ()
        assert result.changed == ()
        assert result.reused == ("types",)
        assert result.removed == ()
        assert database.connection.execute(
            "SELECT COUNT(*) FROM dataset_content"
        ).fetchone() == (1,)
        assert database.connection.execute(
            "SELECT COUNT(*) FROM records_int"
        ).fetchone() == (1,)

        repeated = database.import_release(second)
        assert repeated.reused == ("types",)
        assert database.connection.execute(
            "SELECT current_release_id FROM database_settings"
        ).fetchone() == ("20261202T110648Z",)


def test_same_dataset_version_with_different_content_is_rejected(
    tmp_path: Path,
) -> None:
    """Different content under a reused dataset version leaves current unchanged."""
    first = _write_release(
        tmp_path,
        release_id="20261201T110701Z",
        release_date="2026-12-01T11:07:01Z",
        records=[{"id": 1, "published": True}],
    )
    second = _write_release(
        tmp_path,
        release_id="20261202T110648Z",
        release_date="2026-12-02T11:06:48Z",
        records=[{"id": 2, "published": True}],
    )

    with SdeDatabase.create(tmp_path / "sde.db", tenant="tranquility") as database:
        database.import_release(first)

        with pytest.raises(UpstreamInconsistencyError):
            database.import_release(second)

        assert database.connection.execute(
            "SELECT current_release_id FROM database_settings"
        ).fetchone() == ("20261201T110701Z",)
        assert database.connection.execute(
            "SELECT COUNT(*) FROM releases"
        ).fetchone() == (1,)


def test_compatible_schema_change_reuses_dataset_content(tmp_path: Path) -> None:
    """A compatible schema-only change stores a new schema association."""
    records = [{"id": 1, "published": True}]
    updated_schema = {
        **INTEGER_SCHEMA,
        "properties": {
            **INTEGER_SCHEMA["properties"],
            "optionalName": {"type": "string"},
        },
    }
    first = _write_release(
        tmp_path,
        release_id="20261201T110701Z",
        release_date="2026-12-01T11:07:01Z",
        records=records,
    )
    second = _write_release(
        tmp_path,
        release_id="20261202T110648Z",
        release_date="2026-12-02T11:06:48Z",
        records=records,
        schema=updated_schema,
    )

    with SdeDatabase.create(tmp_path / "sde.db", tenant="tranquility") as database:
        database.import_release(first)
        database.import_release(second)

        assert database.connection.execute(
            "SELECT COUNT(*) FROM dataset_content"
        ).fetchone() == (1,)
        assert database.connection.execute(
            "SELECT COUNT(*) FROM records_int"
        ).fetchone() == (1,)
        assert database.connection.execute(
            "SELECT COUNT(*) FROM schemas"
        ).fetchone() == (2,)
        assert database.connection.execute(
            "SELECT COUNT(DISTINCT content_id) FROM release_datasets"
        ).fetchone() == (1,)


def test_incompatible_publication_schema_change_is_rejected(
    tmp_path: Path,
) -> None:
    """Changing whether published is indexed cannot reuse a data version."""
    first = _write_release(
        tmp_path,
        release_id="20261201T110701Z",
        release_date="2026-12-01T11:07:01Z",
        records=[{"id": 1, "published": True}],
    )
    second = _write_release(
        tmp_path,
        release_id="20261202T110648Z",
        release_date="2026-12-02T11:06:48Z",
        records=[{"id": 1, "published": True}],
        schema={
            "type": "object",
            "x-sde-key": "id",
            "properties": {"id": {"type": "integer"}},
        },
    )

    with SdeDatabase.create(tmp_path / "sde.db", tenant="tranquility") as database:
        database.import_release(first)

        with pytest.raises(IncompatibleSchemaError):
            database.import_release(second)

        assert database.connection.execute(
            "SELECT current_release_id FROM database_settings"
        ).fetchone() == ("20261201T110701Z",)


@pytest.mark.parametrize("failure", ["missing_data", "malformed_json", "wrong_dir"])
def test_incomplete_or_mismatched_release_is_rejected(
    tmp_path: Path, failure: str
) -> None:
    """Missing files, malformed JSONL, and directory mismatches are rejected."""
    release = _write_release(
        tmp_path,
        release_id="20261201T110701Z",
        release_date="2026-12-01T11:07:01Z",
        records=[{"id": 1, "published": True}],
    )
    if failure == "missing_data":
        (release / "data" / "types.jsonl").unlink()
    elif failure == "malformed_json":
        (release / "data" / "types.jsonl").write_text("{bad json\n")
    else:
        renamed = release.rename(tmp_path / "renamed-release")
        (renamed / "20261201T110701Z-manifest.json").rename(
            renamed / "renamed-release-manifest.json"
        )
        release = renamed

    with SdeDatabase.create(tmp_path / "sde.db", tenant="tranquility") as database:
        with pytest.raises(ReleaseImportError):
            database.import_release(release)

        assert database.connection.execute(
            "SELECT COUNT(*) FROM releases"
        ).fetchone() == (0,)


def test_older_release_cannot_replace_current(tmp_path: Path) -> None:
    """Importing a previously unseen older release is rejected."""
    newer = _write_release(
        tmp_path,
        release_id="20261202T110648Z",
        release_date="2026-12-02T11:06:48Z",
        records=[{"id": 1, "published": True}],
    )
    older = _write_release(
        tmp_path,
        release_id="20261201T110701Z",
        release_date="2026-12-01T11:07:01Z",
        records=[{"id": 1, "published": True}],
    )

    with SdeDatabase.create(tmp_path / "sde.db", tenant="tranquility") as database:
        database.import_release(newer)

        with pytest.raises(ReleaseImportError):
            database.import_release(older)

        assert database.connection.execute(
            "SELECT current_release_id FROM database_settings"
        ).fetchone() == ("20261202T110648Z",)


@pytest.mark.parametrize(
    ("line", "message"),
    [
        ("{bad\n", "Invalid JSON in dataset 'types' at line 1"),
        ("[1]\n", "Dataset 'types' line 1 must be a JSON object"),
    ],
)
def test_malformed_or_non_object_record_lines_are_rejected(
    tmp_path: Path, line: str, message: str
) -> None:
    """Record lines must decode as JSON objects."""
    release = _write_release(
        tmp_path,
        release_id="20261201T110701Z",
        release_date="2026-12-01T11:07:01Z",
        records=[],
    )
    (release / "data" / "types.jsonl").write_text(line, encoding="utf-8")

    with SdeDatabase.create(tmp_path / "sde.db", tenant="tranquility") as database:
        with pytest.raises(ReleaseImportError, match=message):
            database.import_release(release)
