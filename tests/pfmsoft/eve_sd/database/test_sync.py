"""Tests for incremental synchronization with the remote SDE service."""

import json
import os
import sqlite3
from pathlib import Path

import pytest
from httpx2 import Client, MockTransport, Request, Response

from pfmsoft.eve_sd import SdeClient, SdeDatabase, SdeFileStore
from pfmsoft.eve_sd.database import facade, importer
from pfmsoft.eve_sd.errors import ReleaseImportError, TenantMismatchError
from pfmsoft.eve_sd.models import DatasetManifest, RecordSchema
from tests.pfmsoft.eve_sd.database.test_queries import _write_release  # pyright: ignore[reportPrivateUsage]

SCHEMA = {
    "type": "object",
    "x-sde-key": "id",
    "properties": {
        "id": {"type": "integer"},
        "published": {"type": "boolean"},
    },
}


def test_offline_sync_reuses_stored_records_and_checks_complete_download(
    tmp_path: Path,
) -> None:
    """Local sync reuses versions but refuses an incomplete source."""
    first = _write_release(
        tmp_path,
        release_id="r1",
        release_date="2026-12-01T00:00:00Z",
        tables={"types": ("v1", SCHEMA, [{"id": 1, "published": True}])},
    )
    second = _write_release(
        tmp_path,
        release_id="r2",
        release_date="2026-12-02T00:00:00Z",
        tables={"types": ("v1", SCHEMA, [{"id": 2, "published": True}])},
    )
    with SdeDatabase.init(tmp_path / "sde.db", tenant="test") as database:
        database.sync(first)
        assert database.sync(second).reused == ("types",)
        assert database.get_records("types") == [(1, {"id": 1, "published": True})]
        (second / "data" / "types.jsonl").unlink()
        with pytest.raises(ReleaseImportError, match="types"):
            database.sync(second)
        assert database.get_release().release_id == "r2"


def test_offline_sync_reactivates_newer_retained_release(tmp_path: Path) -> None:
    """Local sync advances a rolled-back database to a retained release."""
    first = _write_release(
        tmp_path,
        release_id="r1",
        release_date="2026-12-01T00:00:00Z",
        tables={"types": ("v1", SCHEMA, [{"id": 1, "published": True}])},
    )
    second = _write_release(
        tmp_path,
        release_id="r2",
        release_date="2026-12-02T00:00:00Z",
        tables={"types": ("v2", SCHEMA, [{"id": 2, "published": False}])},
    )
    with SdeDatabase.init(tmp_path / "sde.db", tenant="test") as database:
        database.sync(first)
        database.sync(second)
        database.rollback(release="r1")
        database.sync(second)
        assert database.get_release().release_id == "r2"
        with pytest.raises(ReleaseImportError, match="older"):
            database.sync(first)
        assert database.get_release().release_id == "r2"


def test_offline_sync_rejects_retained_schema_conflict(tmp_path: Path) -> None:
    """A retained release cannot be resynced with different schema bytes."""
    release = _write_release(
        tmp_path,
        release_id="r1",
        release_date="2026-12-01T00:00:00Z",
        tables={"types": ("v1", SCHEMA, [{"id": 1, "published": True}])},
    )
    with SdeDatabase.init(tmp_path / "sde.db", tenant="test") as database:
        database.sync(release)
        schema = release / "schemas" / "types.schema.json"
        schema.write_text(schema.read_text() + " ", encoding="utf-8")
        with pytest.raises(ReleaseImportError, match="match"):
            database.sync(release)
        assert database.get_release().release_id == "r1"


def test_seeded_database_create_does_not_replace_racing_file(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Atomic publication refuses a destination created during seeding."""
    release = _write_release(
        tmp_path,
        release_id="r1",
        release_date="2026-12-01T00:00:00Z",
        tables={"types": ("v1", SCHEMA, [{"id": 1, "published": True}])},
    )
    path = tmp_path / "sde.db"
    link = os.link

    def race(source: Path, destination: Path) -> None:
        destination.write_bytes(b"existing")
        link(source, destination)

    monkeypatch.setattr(facade.os, "link", race)
    with pytest.raises(FileExistsError):
        SdeDatabase.create(path, tenant="test", source=release)
    assert path.read_bytes() == b"existing"


def _release(
    release_id: str,
    release_date: str,
    datasets: dict[str, tuple[str, list[dict[str, object]]]],
) -> tuple[bytes, dict[str, bytes]]:
    """Build manifest and mocked assets for a small release."""
    tables: dict[str, object] = {}
    assets: dict[str, bytes] = {}
    for name, (version, records) in datasets.items():
        base_url = f"https://cdn.example/{release_id}/{name}"
        tables[name] = {
            "version": version,
            "jsonl": {
                "url": f"{base_url}.jsonl",
                "recordSchemaUrl": f"{base_url}.schema.json",
            },
        }
        assets[f"/{release_id}/{name}.jsonl"] = "".join(
            json.dumps(record) + "\n" for record in records
        ).encode()
        assets[f"/{release_id}/{name}.schema.json"] = json.dumps(SCHEMA).encode()
    manifest = {
        "release": release_id,
        "buildNumber": int(release_date[:4]),
        "releaseDate": release_date,
        "tables": tables,
    }
    return json.dumps(manifest).encode(), assets


def _client(
    current_manifest: dict[str, bytes],
    assets: dict[str, bytes],
    requested: list[str],
    *,
    tenant: str = "tranquility",
) -> SdeClient:
    """Create an SDE client backed by a mock service."""

    def handler(request: Request) -> Response:
        requested.append(request.url.path)
        if request.url.path.endswith("/latest/"):
            return Response(200, content=current_manifest["latest"])
        try:
            return Response(200, content=assets[request.url.path])
        except KeyError as error:
            raise AssertionError(f"Unexpected URL: {request.url}") from error

    return SdeClient(
        tenant=tenant,
        client=Client(transport=MockTransport(handler)),
        max_concurrency=1,
        max_retries=0,
    )


@pytest.mark.parametrize("backend", ["database", "store"])
def test_create_from_remote_latest(tmp_path: Path, backend: str) -> None:
    """Seed each backend using a caller-owned client with a mocked service."""
    manifest, assets = _release(
        "r1",
        "2026-12-01T00:00:00Z",
        {"types": ("v1", [{"id": 1, "published": True}])},
    )
    requested: list[str] = []
    with _client({"latest": manifest}, assets, requested) as client:
        if backend == "database":
            with SdeDatabase.create(
                tmp_path / "sde.db", tenant="tranquility", source=client
            ) as database:
                assert database.get_release().release_id == "r1"
        else:
            store = SdeFileStore.create(
                tmp_path / "store", tenant="tranquility", source=client
            )
            assert store.get_release().release_id == "r1"
        assert any(path.endswith("/latest/") for path in requested)
        assert client.get_release().release_id == "r1"


@pytest.mark.parametrize("records", [[{"id": 1, "published": True}], []])
@pytest.mark.parametrize("prune_before_read", [True, False])
def test_sync_fails_if_reused_content_is_pruned_before_publication(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    records: list[dict[str, object]],
    prune_before_read: bool,
) -> None:
    """Concurrent pruning cannot publish a snapshot without its reused records."""
    first, first_assets = _release(
        "r1", "2026-12-01T00:00:00Z", {"types": ("v1", records)}
    )
    second, second_assets = _release(
        "r2", "2026-12-02T00:00:00Z", {"types": ("v2", records)}
    )
    third, third_assets = _release(
        "r3",
        "2026-12-03T00:00:00Z",
        {
            "added": ("v1", [{"id": 2, "published": False}]),
            "types": ("v1", records),
        },
    )
    latest = {"latest": first}
    requested: list[str] = []
    path = tmp_path / "sde.db"

    with (
        SdeDatabase.init(path, tenant="tranquility") as database,
        _client(
            latest, first_assets | second_assets | third_assets, requested
        ) as client,
    ):
        database.sync(client)
        latest["latest"] = second
        database.sync(client)
        latest["latest"] = third
        original = importer._stored_dataset

        def prune_after_staging(
            connection: sqlite3.Connection,
            table: DatasetManifest,
            schema: RecordSchema,
            schema_bytes: bytes,
        ) -> importer._StagedDataset:
            if prune_before_read:
                with SdeDatabase.open(path) as other:
                    other.retain_release_range(current="r2", oldest="r2", dry_run=False)
            staged = original(connection, table, schema, schema_bytes)
            if not prune_before_read:
                with SdeDatabase.open(path) as other:
                    other.retain_release_range(current="r2", oldest="r2", dry_run=False)
            return staged

        with monkeypatch.context() as patcher:
            patcher.setattr(importer, "_stored_dataset", prune_after_staging)
            with pytest.raises(ReleaseImportError, match="(?i)retry"):
                database.sync(client)

        assert database.get_release().release_id == "r2"
        assert [release.release_id for release in database.list_releases()] == ["r2"]
        assert [dataset.name for dataset in database.list_datasets()] == ["types"]
        assert database.connection.execute(
            "SELECT COUNT(*) FROM dataset_content WHERE dataset_name = 'added'"
        ).fetchone() == (0,)
        assert database.get_records("types") == [
            (record["id"], record) for record in records
        ]

        requested.clear()
        assert database.sync(client).release_id == "r3"
        assert "/r3/types.jsonl" in requested
        assert database.get_records("types") == [
            (record["id"], record) for record in records
        ]


def test_sync_downloads_only_new_versions_and_all_schemas(tmp_path: Path) -> None:
    """Sync reuses unchanged data and reports exact snapshot membership changes."""
    first_manifest, first_assets = _release(
        "20261201T110701Z",
        "2026-12-01T11:07:01Z",
        {
            "types": ("v1", [{"id": 1, "published": True}]),
            "groups": ("v1", [{"id": 2, "published": True}]),
            "removed": ("v1", [{"id": 3, "published": True}]),
        },
    )
    second_manifest, second_assets = _release(
        "20261202T110648Z",
        "2026-12-02T11:06:48Z",
        {
            "types": ("v1", [{"id": 1, "published": True}]),
            "groups": ("v2", [{"id": 2, "published": False}]),
            "added": ("v1", [{"id": 4, "published": True}]),
        },
    )
    latest = {"latest": first_manifest}
    assets = first_assets | second_assets
    requested: list[str] = []

    with (
        SdeDatabase.init(tmp_path / "sde.db", tenant="tranquility") as database,
        _client(latest, assets, requested) as client,
    ):
        first_result = database.sync(client)
        latest["latest"] = second_manifest
        requested.clear()
        second_result = database.sync(client)

        assert first_result.release_id == "20261201T110701Z"
        assert second_result.release_id == "20261202T110648Z"
        assert second_result.added == ("added",)
        assert second_result.changed == ("groups",)
        assert second_result.reused == ("types",)
        assert second_result.removed == ("removed",)
        assert sorted(path for path in requested if path.endswith(".jsonl")) == [
            "/20261202T110648Z/added.jsonl",
            "/20261202T110648Z/groups.jsonl",
        ]
        assert sorted(path for path in requested if path.endswith(".schema.json")) == [
            "/20261202T110648Z/added.schema.json",
            "/20261202T110648Z/groups.schema.json",
            "/20261202T110648Z/types.schema.json",
        ]
        assert database.connection.execute(
            "SELECT current_release_id FROM database_settings"
        ).fetchone() == ("20261202T110648Z",)
        assert database.connection.execute(
            """
            SELECT dataset_name FROM release_datasets
            WHERE release_id = '20261202T110648Z' ORDER BY dataset_name
            """
        ).fetchall() == [("added",), ("groups",), ("types",)]

        complete_directory = client.download_release(tmp_path / "full-download")
        with SdeDatabase.init(
            tmp_path / "full.db", tenant="tranquility"
        ) as full_database:
            full_database.sync(complete_directory)
            for query in (
                """
                SELECT build_number, release_date, manifest_json, manifest_hash
                FROM releases WHERE release_id = ?
                """,
                """
                SELECT dc.dataset_name, dc.data_version, dc.key_field, dc.key_type,
                       dc.record_count, rd.schema_hash
                FROM release_datasets AS rd
                JOIN dataset_content AS dc ON dc.content_id = rd.content_id
                WHERE rd.release_id = ? ORDER BY dc.dataset_name
                """,
                """
                SELECT dc.dataset_name, rec.record_key, rec.record_json, rec.published
                FROM release_datasets AS rd
                JOIN dataset_content AS dc ON dc.content_id = rd.content_id
                JOIN records_int AS rec ON rec.content_id = dc.content_id
                WHERE rd.release_id = ?
                ORDER BY dc.dataset_name, rec.record_key
                """,
                """
                SELECT DISTINCT schemas.schema_hash, schemas.schema_json
                FROM release_datasets
                JOIN schemas USING (schema_hash)
                WHERE release_datasets.release_id = ?
                ORDER BY schemas.schema_hash
                """,
            ):
                assert (
                    database.connection.execute(query, ("20261202T110648Z",)).fetchall()
                    == full_database.connection.execute(
                        query, ("20261202T110648Z",)
                    ).fetchall()
                )


def test_sync_activates_already_retained_latest_without_data_download(
    tmp_path: Path,
) -> None:
    """Sync advances from a rolled-back pointer to retained remote latest."""
    first_manifest, first_assets = _release(
        "20261201T110701Z",
        "2026-12-01T11:07:01Z",
        {"types": ("v1", [{"id": 1, "published": True}])},
    )
    second_manifest, second_assets = _release(
        "20261202T110648Z",
        "2026-12-02T11:06:48Z",
        {"types": ("v1", [{"id": 1, "published": True}])},
    )
    latest = {"latest": first_manifest}
    requested: list[str] = []

    with (
        SdeDatabase.init(tmp_path / "sde.db", tenant="tranquility") as database,
        _client(latest, first_assets | second_assets, requested) as client,
    ):
        database.sync(client)
        latest["latest"] = second_manifest
        database.sync(client)
        database.connection.execute(
            "UPDATE database_settings SET current_release_id = ?",
            ("20261201T110701Z",),
        )
        database.connection.commit()
        requested.clear()

        result = database.sync(client)

        assert result.release_id == "20261202T110648Z"
        assert result.reused == ("types",)
        assert not any(path.endswith(".jsonl") for path in requested)
        assert requested == [
            "/tranquility/latest/",
            "/20261202T110648Z/types.schema.json",
        ]
        assert database.connection.execute(
            "SELECT current_release_id FROM database_settings"
        ).fetchone() == ("20261202T110648Z",)


def test_failed_sync_keeps_previous_release_current(tmp_path: Path) -> None:
    """Invalid downloaded records do not publish or activate a partial release."""
    first_manifest, first_assets = _release(
        "20261201T110701Z",
        "2026-12-01T11:07:01Z",
        {"types": ("v1", [{"id": 1, "published": True}])},
    )
    second_manifest, second_assets = _release(
        "20261202T110648Z",
        "2026-12-02T11:06:48Z",
        {"types": ("v2", [{"id": "invalid", "published": True}])},
    )
    second_assets["/20261202T110648Z/types.jsonl"] = b'{"id": "invalid"}\n'
    latest = {"latest": first_manifest}
    requested: list[str] = []

    with (
        SdeDatabase.init(tmp_path / "sde.db", tenant="tranquility") as database,
        _client(latest, first_assets | second_assets, requested) as client,
    ):
        database.sync(client)
        latest["latest"] = second_manifest

        with pytest.raises(ReleaseImportError):
            database.sync(client)

        assert database.connection.execute(
            "SELECT current_release_id FROM database_settings"
        ).fetchone() == ("20261201T110701Z",)
        assert database.connection.execute(
            "SELECT COUNT(*) FROM releases"
        ).fetchone() == (1,)


def test_sync_reuses_stored_content_without_record_integrity_check(
    tmp_path: Path,
) -> None:
    """A matching stored version is reused without reading or hashing records."""
    first_manifest, first_assets = _release(
        "20261201T110701Z",
        "2026-12-01T11:07:01Z",
        {"types": ("v1", [{"id": 1, "published": True}])},
    )
    second_manifest, second_assets = _release(
        "20261202T110648Z",
        "2026-12-02T11:06:48Z",
        {"types": ("v1", [{"id": 1, "published": True}])},
    )
    latest = {"latest": first_manifest}
    requested: list[str] = []

    with (
        SdeDatabase.init(tmp_path / "sde.db", tenant="tranquility") as database,
        _client(latest, first_assets | second_assets, requested) as client,
    ):
        database.sync(client)
        database.connection.execute(
            "UPDATE records_int SET record_json = ?",
            (b'{"id":2,"published":true}',),
        )
        database.connection.commit()
        latest["latest"] = second_manifest
        requested.clear()

        result = database.sync(client)

        assert result.reused == ("types",)
        assert not any(path.endswith(".jsonl") for path in requested)
        assert database.connection.execute(
            "SELECT current_release_id FROM database_settings"
        ).fetchone() == ("20261202T110648Z",)


def test_sync_rejects_a_client_for_another_tenant(tmp_path: Path) -> None:
    """Tenant mismatch is rejected before making a remote request."""
    latest = {"latest": b""}
    requested: list[str] = []

    with (
        SdeDatabase.init(tmp_path / "sde.db", tenant="tranquility") as database,
        _client(latest, {}, requested, tenant="singularity") as client,
    ):
        with pytest.raises(TenantMismatchError):
            database.sync(client)

    assert requested == []


def test_freshness_reports_empty_database_and_remote_datasets_as_added(
    tmp_path: Path,
) -> None:
    """Freshness explicitly identifies an empty local database."""
    manifest, assets = _release(
        "20261202T110648Z",
        "2026-12-02T11:06:48Z",
        {"types": ("v1", [{"id": 1, "published": True}])},
    )
    latest = {"latest": manifest}
    requested: list[str] = []

    with (
        SdeDatabase.init(tmp_path / "sde.db", tenant="tranquility") as database,
        _client(latest, assets, requested) as client,
    ):
        freshness = database.freshness(client)

    assert freshness.is_empty is True
    assert freshness.local_release_id is None
    assert freshness.local_build_number is None
    assert freshness.target_release_id == "20261202T110648Z"
    assert freshness.target_build_number == 2026
    assert [
        (dataset.dataset, dataset.status, dataset.local_version, dataset.target_version)
        for dataset in freshness.datasets
    ] == [("types", "added", None, "v1")]
    assert requested == ["/tranquility/latest/"]


def test_freshness_compares_dataset_versions_without_mutating_database(
    tmp_path: Path,
) -> None:
    """Freshness reports membership/version changes without downloading assets."""
    first_manifest, first_assets = _release(
        "20261201T110701Z",
        "2026-12-01T11:07:01Z",
        {
            "types": ("v1", [{"id": 1, "published": True}]),
            "groups": ("v1", [{"id": 2, "published": True}]),
            "removed": ("v1", [{"id": 3, "published": True}]),
        },
    )
    second_manifest, second_assets = _release(
        "20261202T110648Z",
        "2026-12-02T11:06:48Z",
        {
            "types": ("v1", [{"id": 1, "published": True}]),
            "groups": ("v2", [{"id": 2, "published": False}]),
            "added": ("v1", [{"id": 4, "published": True}]),
        },
    )
    latest = {"latest": first_manifest}
    requested: list[str] = []

    with (
        SdeDatabase.init(tmp_path / "sde.db", tenant="tranquility") as database,
        _client(latest, first_assets | second_assets, requested) as client,
    ):
        database.sync(client)
        latest["latest"] = second_manifest
        requested.clear()

        freshness = database.freshness(client)

        assert freshness.is_empty is False
        assert freshness.local_release_id == "20261201T110701Z"
        assert freshness.local_build_number == 2026
        assert freshness.target_release_id == "20261202T110648Z"
        assert freshness.target_build_number == 2026
        assert [
            (
                dataset.dataset,
                dataset.status,
                dataset.local_version,
                dataset.target_version,
            )
            for dataset in freshness.datasets
        ] == [
            ("added", "added", None, "v1"),
            ("groups", "changed", "v1", "v2"),
            ("removed", "removed", "v1", None),
            ("types", "unchanged", "v1", "v1"),
        ]
        assert requested == ["/tranquility/latest/"]
        assert database.connection.execute(
            "SELECT current_release_id FROM database_settings"
        ).fetchone() == ("20261201T110701Z",)
