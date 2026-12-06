"""Tests for incremental synchronization with the remote SDE service."""

import json
from pathlib import Path

import pytest
from httpx2 import Client, MockTransport, Request, Response

from pfmsoft.eve_sd import SdeClient, SdeDatabase
from pfmsoft.eve_sd.errors import ReleaseImportError, TenantMismatchError

SCHEMA = {
    "type": "object",
    "x-sde-key": "id",
    "properties": {
        "id": {"type": "integer"},
        "published": {"type": "boolean"},
    },
}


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
        SdeDatabase.create(tmp_path / "sde.db", tenant="tranquility") as database,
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
        with SdeDatabase.create(
            tmp_path / "full.db", tenant="tranquility"
        ) as full_database:
            full_database.import_release(complete_directory)
            for query in (
                """
                SELECT build_number, release_date, manifest_json, manifest_hash
                FROM releases WHERE release_id = ?
                """,
                """
                SELECT dc.dataset_name, dc.data_version, dc.key_field, dc.key_type,
                       dc.record_count, dc.content_hash, rd.schema_hash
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
        SdeDatabase.create(tmp_path / "sde.db", tenant="tranquility") as database,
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
        SdeDatabase.create(tmp_path / "sde.db", tenant="tranquility") as database,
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


def test_sync_rejects_corrupt_stored_content_before_reusing(
    tmp_path: Path,
) -> None:
    """A matching stored version is integrity-checked without redownloading."""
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
        SdeDatabase.create(tmp_path / "sde.db", tenant="tranquility") as database,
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

        with pytest.raises(ReleaseImportError, match="integrity check"):
            database.sync(client)

        assert not any(path.endswith(".jsonl") for path in requested)
        assert database.connection.execute(
            "SELECT current_release_id FROM database_settings"
        ).fetchone() == ("20261201T110701Z",)


def test_sync_rejects_a_client_for_another_tenant(tmp_path: Path) -> None:
    """Tenant mismatch is rejected before making a remote request."""
    latest = {"latest": b""}
    requested: list[str] = []

    with (
        SdeDatabase.create(tmp_path / "sde.db", tenant="tranquility") as database,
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
        SdeDatabase.create(tmp_path / "sde.db", tenant="tranquility") as database,
        _client(latest, assets, requested) as client,
    ):
        freshness = database.freshness(client)

    assert freshness.is_empty is True
    assert freshness.local_release_id is None
    assert freshness.local_build_number is None
    assert freshness.remote_release_id == "20261202T110648Z"
    assert freshness.remote_build_number == 2026
    assert [
        (dataset.dataset, dataset.status, dataset.local_version, dataset.remote_version)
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
        SdeDatabase.create(tmp_path / "sde.db", tenant="tranquility") as database,
        _client(latest, first_assets | second_assets, requested) as client,
    ):
        database.sync(client)
        latest["latest"] = second_manifest
        requested.clear()

        freshness = database.freshness(client)

        assert freshness.is_empty is False
        assert freshness.local_release_id == "20261201T110701Z"
        assert freshness.local_build_number == 2026
        assert freshness.remote_release_id == "20261202T110648Z"
        assert freshness.remote_build_number == 2026
        assert [
            (
                dataset.dataset,
                dataset.status,
                dataset.local_version,
                dataset.remote_version,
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
