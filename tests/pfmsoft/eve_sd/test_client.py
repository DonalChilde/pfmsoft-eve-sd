"""Tests for rewrite-era SDE service access and release downloads."""

import json
import threading
import time
from collections.abc import Callable
from pathlib import Path

import pytest
from httpx2 import Client, MockTransport, Request, Response

from pfmsoft.eve_sd import SdeClient, SdeDatabase
from pfmsoft.eve_sd.errors import DownloadError, ManifestError, RemoteError
from pfmsoft.eve_sd.settings import (
    DEFAULT_TENANT,
    RELEASE_URL,
    SERVICE_ROOT_URL,
    USER_AGENT,
)

MANIFEST = {
    "release": "release-1",
    "buildNumber": 42,
    "releaseDate": "2026-12-02T11:06:48Z",
    "tables": {
        "types": {
            "version": "types-v1",
            "jsonl": {
                "url": "https://cdn.example/release-1/types.jsonl",
                "recordSchemaUrl": ("https://cdn.example/release-1/types.schema.json"),
            },
        }
    },
}


def _client(
    handler: Callable[[Request], Response],
    *,
    max_concurrency: int = 2,
    max_retries: int = 0,
) -> SdeClient:
    """Create an SDE client using a mocked HTTP transport."""
    transport = MockTransport(handler)
    return SdeClient(
        client=Client(transport=transport),
        max_concurrency=max_concurrency,
        max_retries=max_retries,
    )


def test_client_defaults_use_settings_constants() -> None:
    """Default tenant and service endpoint come from application settings."""
    with _client(lambda _request: Response(200)) as sde:
        assert sde.tenant == DEFAULT_TENANT
        assert sde.service_root_url == SERVICE_ROOT_URL


def test_requests_use_project_user_agent_without_mutating_injected_client(
    tmp_path: Path,
) -> None:
    """Metadata, asset, and redirected requests identify eve-sd."""
    requests: list[tuple[str, str]] = []

    def handler(request: Request) -> Response:
        requests.append((request.url.path, request.headers["User-Agent"]))
        if request.url.path.endswith("/latest/"):
            return Response(200, json=MANIFEST)
        if request.url.path.endswith("/types.schema.json"):
            return Response(302, headers={"Location": "https://cdn.example/schema"})
        return Response(200, content=b"data")

    with Client(
        transport=MockTransport(handler), headers={"User-Agent": "caller-agent"}
    ) as http_client:
        with SdeClient(client=http_client) as sde:
            sde.download_release(tmp_path)
        assert http_client.headers["User-Agent"] == "caller-agent"

    assert {path for path, _ in requests} == {
        "/tranquility/latest/",
        "/release-1/types.jsonl",
        "/release-1/types.schema.json",
        "/schema",
    }
    assert all(user_agent == USER_AGENT for _, user_agent in requests)


def test_list_tenants_and_releases() -> None:
    """Tenant and release listings are returned as typed summaries."""

    def handler(request: Request) -> Response:
        if request.url.path == "/":
            return Response(
                200,
                json={
                    "tenants": [
                        {
                            "name": "tranquility",
                            "tenantUrl": "https://sde.evetech.net/tranquility/",
                        }
                    ]
                },
            )
        return Response(
            200,
            json={
                "latestUrl": "https://sde.evetech.net/tranquility/latest/",
                "releases": [
                    {
                        "release": "release-1",
                        "releaseUrl": (
                            "https://sde.evetech.net/tranquility/release-1/"
                        ),
                    }
                ],
            },
        )

    with _client(handler) as sde:
        tenants = sde.list_tenants()
        releases = sde.list_releases()

    assert tenants[0].name == "tranquility"
    assert tenants[0].tenant_url.endswith("/tranquility/")
    assert releases[0].release_id == "release-1"
    assert releases[0].release_url.endswith("/release-1/")


def test_get_release_checks_explicit_manifest_identity() -> None:
    """Explicit selectors must match the manifest; latest may resolve to any ID."""
    with _client(lambda _request: Response(200, json=MANIFEST)) as sde:
        assert sde.get_release("release-1").release_id == "release-1"
        assert sde.get_release("latest").release_id == "release-1"
        with pytest.raises(ManifestError, match="requested.*release-1"):
            sde.get_release("requested")


def test_download_rejects_mismatched_manifest_before_creating_output(
    tmp_path: Path,
) -> None:
    """An explicit release mismatch fails before downloading assets."""
    requested: list[str] = []

    def handler(request: Request) -> Response:
        requested.append(request.url.path)
        return Response(200, json=MANIFEST)

    output_root = tmp_path / "downloads"
    with (
        _client(handler) as sde,
        pytest.raises(ManifestError, match="requested.*release-1"),
    ):
        sde.download_release(output_root, release="requested")

    assert requested == ["/tranquility/requested/"]
    assert not output_root.exists()


def test_download_two_explicitly_selected_releases(tmp_path: Path) -> None:
    """Each available release key downloads its own manifest and assets."""
    release_ids = ("release-new", "release-previous")
    manifests = {
        release_id: {
            "release": release_id,
            "buildNumber": index,
            "releaseDate": f"2026-12-0{index}T11:06:48Z",
            "tables": {
                "types": {
                    "version": f"types-{release_id}",
                    "jsonl": {
                        "url": f"https://cdn.example/{release_id}/types.jsonl",
                        "recordSchemaUrl": (
                            f"https://cdn.example/{release_id}/types.schema.json"
                        ),
                    },
                }
            },
        }
        for index, release_id in enumerate(release_ids, start=2)
    }
    requested: list[str] = []

    def handler(request: Request) -> Response:
        requested.append(str(request.url))
        if request.url.path == "/tranquility/":
            return Response(
                200,
                json={
                    "releases": [
                        {
                            "release": release_id,
                            "releaseUrl": f"{RELEASE_URL}{release_id}/",
                        }
                        for release_id in release_ids
                    ]
                },
            )
        for release_id, manifest in manifests.items():
            if request.url.path == f"/tranquility/{release_id}/":
                return Response(200, json=manifest)
            if request.url.path == f"/{release_id}/types.jsonl":
                return Response(200, content=b'{"typeID": 1}\n')
            if request.url.path == f"/{release_id}/types.schema.json":
                return Response(
                    200,
                    json={
                        "type": "object",
                        "x-sde-key": "typeID",
                        "properties": {"typeID": {"type": "integer"}},
                    },
                )
        raise AssertionError(f"Unexpected URL: {request.url}")

    with _client(handler) as sde:
        releases = sde.list_releases()
        destinations = [
            sde.download_release(tmp_path, release=release.release_id)
            for release in releases
        ]

    assert tuple(release.release_id for release in releases) == release_ids
    assert destinations == [tmp_path / release_id for release_id in release_ids]
    for release_id, destination in zip(release_ids, destinations, strict=True):
        assert (
            json.loads((destination / f"{release_id}-manifest.json").read_bytes())[
                "release"
            ]
            == release_id
        )
        assert (destination / "data" / "types.jsonl").read_bytes() == (
            b'{"typeID": 1}\n'
        )
    assert all(f"{RELEASE_URL}{release_id}/" in requested for release_id in release_ids)


def test_download_release_uses_pinned_manifest_urls_and_layout(
    tmp_path: Path,
) -> None:
    """Every dataset and schema is downloaded into the release layout."""
    manifest_bytes = json.dumps(MANIFEST).encode()
    requested: list[str] = []
    progress = []

    def handler(request: Request) -> Response:
        requested.append(str(request.url))
        if request.url.path.endswith("/latest/"):
            return Response(200, content=manifest_bytes)
        if request.url.path.endswith("/types.jsonl"):
            return Response(200, content=b'{"typeID": 1}\n')
        if request.url.path.endswith("/types.schema.json"):
            return Response(
                302,
                headers={
                    "Location": (
                        "https://cdn.example/release-1/redirected-types.schema.json"
                    )
                },
            )
        if request.url.path.endswith("/redirected-types.schema.json"):
            return Response(
                200,
                json={
                    "type": "object",
                    "x-sde-key": "typeID",
                    "properties": {"typeID": {"type": "integer"}},
                },
            )
        raise AssertionError(f"Unexpected URL: {request.url}")

    output_root = tmp_path / "nested" / "downloads"
    with _client(handler) as sde:
        destination = sde.download_release(output_root, progress=progress.append)

    assert destination == output_root / "release-1"
    assert output_root.is_dir()
    assert (destination / "release-1-manifest.json").read_bytes() == manifest_bytes
    assert (destination / "data" / "types.jsonl").read_bytes() == b'{"typeID": 1}\n'
    assert (
        json.loads((destination / "schemas" / "types.schema.json").read_bytes())[
            "x-sde-key"
        ]
        == "typeID"
    )
    assert all("release-1" in url for url in requested if "latest" not in url)
    assert any("redirected-types.schema.json" in url for url in requested)
    assert [event.completed for event in progress] == [1, 2]


def test_download_refuses_existing_destination_before_fetching_assets(
    tmp_path: Path,
) -> None:
    """An existing release directory is preserved and its assets are not fetched."""
    requested: list[str] = []
    existing = tmp_path / "release-1"
    existing.mkdir()
    sentinel = existing / "keep.txt"
    sentinel.write_text("keep")

    def handler(request: Request) -> Response:
        requested.append(str(request.url))
        return Response(200, json=MANIFEST)

    with _client(handler) as sde, pytest.raises(FileExistsError):
        sde.download_release(tmp_path)

    assert len(requested) == 1
    assert sentinel.read_text() == "keep"


def test_download_does_not_replace_destination_created_during_publication(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A destination created after the last existence check is not overwritten."""
    destination = tmp_path / "release-1"
    original_is_symlink = Path.is_symlink
    checks = 0
    created_inode: int | None = None

    def race(path: Path) -> bool:
        nonlocal checks, created_inode
        if path == destination:
            checks += 1
            if checks == 2:
                path.mkdir()
                created_inode = path.stat().st_ino
                return False
        return original_is_symlink(path)

    def handler(request: Request) -> Response:
        if request.url.path.endswith("/latest/"):
            return Response(200, json=MANIFEST)
        return Response(200, content=b"data")

    monkeypatch.setattr(Path, "is_symlink", race)
    with _client(handler) as sde, pytest.raises(FileExistsError):
        sde.download_release(tmp_path)

    assert checks == 2
    assert created_inode is not None
    assert destination.stat().st_ino == created_inode
    assert list(destination.iterdir()) == []
    assert list(tmp_path.iterdir()) == [destination]


def test_failed_download_removes_staging_directory(tmp_path: Path) -> None:
    """A failed asset download does not publish an incomplete release."""
    manifest_bytes = json.dumps(MANIFEST).encode()

    def handler(request: Request) -> Response:
        if request.url.path.endswith("/latest/"):
            return Response(200, content=manifest_bytes)
        if request.url.path.endswith("/types.jsonl"):
            return Response(200, content=b'{"typeID": 1}\n')
        return Response(503, text="temporarily unavailable")

    with _client(handler, max_concurrency=1) as sde:
        with pytest.raises(DownloadError):
            sde.download_release(tmp_path)

    assert not (tmp_path / "release-1").exists()
    assert list(tmp_path.iterdir()) == []


def test_download_retries_transient_server_errors(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A transient server error is retried within the configured bound."""
    manifest_bytes = json.dumps(MANIFEST).encode()
    data_attempts = 0
    monkeypatch.setattr("pfmsoft.eve_sd.client.sleep", lambda _seconds: None)

    def handler(request: Request) -> Response:
        nonlocal data_attempts
        if request.url.path.endswith("/latest/"):
            return Response(200, content=manifest_bytes)
        if request.url.path.endswith("/types.jsonl"):
            data_attempts += 1
            if data_attempts == 1:
                return Response(503, text="temporary")
            return Response(200, content=b'{"typeID": 1}\n')
        return Response(
            200,
            json={
                "type": "object",
                "x-sde-key": "typeID",
                "properties": {"typeID": {"type": "integer"}},
            },
        )

    with _client(handler, max_retries=1) as sde:
        sde.download_release(tmp_path)

    assert data_attempts == 2
    assert (tmp_path / "release-1" / "data" / "types.jsonl").exists()


def test_download_concurrency_is_bounded(tmp_path: Path) -> None:
    """Asset requests never exceed the configured worker count."""
    manifest = json.loads(json.dumps(MANIFEST))
    manifest["tables"]["groups"] = {
        "version": "groups-v1",
        "jsonl": {
            "url": "https://cdn.example/release-1/groups.jsonl",
            "recordSchemaUrl": ("https://cdn.example/release-1/groups.schema.json"),
        },
    }
    manifest_bytes = json.dumps(manifest).encode()
    lock = threading.Lock()
    active = 0
    peak_active = 0

    def handler(request: Request) -> Response:
        nonlocal active, peak_active
        if request.url.path.endswith("/latest/"):
            return Response(200, content=manifest_bytes)
        with lock:
            active += 1
            peak_active = max(peak_active, active)
        time.sleep(0.02)
        with lock:
            active -= 1
        if request.url.path.endswith(".jsonl"):
            return Response(200, content=b"{}\n")
        return Response(
            200,
            json={
                "type": "object",
                "x-sde-key": "id",
                "properties": {"id": {"type": "integer"}},
            },
        )

    with _client(handler, max_concurrency=2) as sde:
        sde.download_release(tmp_path)

    assert peak_active == 2


def test_downloaded_release_can_be_imported(tmp_path: Path) -> None:
    """The downloader output is a valid input to the offline importer."""
    manifest_bytes = json.dumps(MANIFEST).encode()

    def handler(request: Request) -> Response:
        if request.url.path.endswith("/latest/"):
            return Response(200, content=manifest_bytes)
        if request.url.path.endswith("/types.jsonl"):
            return Response(200, content=b'{"typeID": 1}\n')
        return Response(
            200,
            json={
                "type": "object",
                "x-sde-key": "typeID",
                "properties": {"typeID": {"type": "integer"}},
            },
        )

    with _client(handler) as sde:
        release_dir = sde.download_release(tmp_path / "downloads")

    with SdeDatabase.init(tmp_path / "sde.db", tenant="tranquility") as database:
        result = database.sync(release_dir)

        assert result.release_id == "release-1"
        assert database.connection.execute(
            "SELECT record_key FROM records_int"
        ).fetchall() == [(1,)]


@pytest.mark.parametrize(
    ("path", "payload", "message"),
    [
        ("/", {"tenants": [{"name": "t"}]}, "$.tenants[0]"),
        (
            "/",
            {"tenants": [{"name": "", "tenantUrl": "https://x/"}]},
            "$.tenants[0].name",
        ),
        ("/", [], "tenant list"),
        ("/", {"tenants": [{"name": "t", "tenantUrl": "ftp://x/"}]}, "tenant URL"),
        (
            f"/{DEFAULT_TENANT}/",
            {"releases": [{"release": 1, "releaseUrl": "https://x/"}]},
            "$.releases[0].release",
        ),
        (f"/{DEFAULT_TENANT}/", {}, "releases"),
    ],
)
def test_invalid_listing_responses_raise_remote_error(
    path: str, payload: object, message: str
) -> None:
    """Malformed tenant and release listings identify the invalid location."""

    def handler(request: Request) -> Response:
        return Response(200, json=payload)

    with _client(handler) as sde:
        with pytest.raises(RemoteError) as error:
            if path == "/":
                sde.list_tenants()
            else:
                sde.list_releases()

    assert message in str(error.value)
