"""Tests for the directory-backed SDE store."""

import subprocess
import sys
from pathlib import Path
from shutil import copyfile
from unittest.mock import Mock

import pytest

from pfmsoft.eve_sd.client import SdeClient
from pfmsoft.eve_sd.errors import FileStoreFormatError, FileStoreIntegrityError
from pfmsoft.eve_sd.file_store import SdeFileStore
from pfmsoft.eve_sd.metadata import parse_release_manifest
from tests.pfmsoft.eve_sd.database.test_queries import _write_release  # pyright: ignore[reportPrivateUsage]

SCHEMA: dict[str, object] = {
    "type": "object",
    "x-sde-key": "id",
    "properties": {"id": {"type": "integer"}},
}


def test_public_file_store_imports_share_class_in_fresh_interpreter(
    tmp_path: Path,
) -> None:
    """Root and subpackage exports expose the same class without import cycles."""
    code = (
        "from pfmsoft.eve_sd import SdeFileStore as root\n"
        "from pfmsoft.eve_sd.file_store import SdeFileStore as package\n"
        "from pfmsoft.eve_sd.file_store.store import SdeFileStore as implementation\n"
        "from pfmsoft.eve_sd import *\n"
        "assert root is package is implementation is SdeFileStore\n"
    )
    result = subprocess.run(
        [sys.executable, "-c", code],
        cwd=tmp_path,
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0, result.stderr


@pytest.fixture
def release_directory(tmp_path: Path) -> Path:
    """Write a small complete release for file-store tests."""
    return _write_release(
        tmp_path,
        release_id="release-1",
        release_date="2026-12-01T11:07:01Z",
        tables={
            "types": (
                "types-v1",
                SCHEMA,
                [
                    {"id": 1, "published": True},
                    {"id": 2, "published": False},
                ],
            ),
        },
    )


def test_import_iterate_convert_verify_and_reopen(
    tmp_path: Path, release_directory: Path
) -> None:
    """A complete release is readable as raw and converted objects."""
    path = tmp_path / "store"
    store = SdeFileStore.create(path, tenant="test")
    summary = store.import_release(release_directory)

    assert summary.release_id == "release-1"
    assert store.get_release().release_id == "release-1"
    assert list(store.iter_records("types")) == [
        {"id": 1, "published": True},
        {"id": 2, "published": False},
    ]
    assert list(store.iter_records("types", converter=lambda record: record["id"])) == [
        1,
        2,
    ]
    assert store.verify() is None

    reopened = SdeFileStore.open(path, tenant="test")
    assert reopened.get_release().release_id == "release-1"


def test_verify_detects_changed_asset(tmp_path: Path, release_directory: Path) -> None:
    """On-demand verification detects edits without hashing on ordinary reads."""
    store = SdeFileStore.create(tmp_path / "store", tenant="test")
    store.import_release(release_directory)
    asset = store.dataset_path("types")
    asset.write_bytes(b'{"id":99}\n')

    with pytest.raises(FileStoreIntegrityError, match="types"):
        store.verify(dataset="types")


def test_sync_reuses_unchanged_dataset_files(
    tmp_path: Path, release_directory: Path
) -> None:
    """A later release reuses unchanged data and advances the current pointer."""
    store = SdeFileStore.create(tmp_path / "store", tenant="test")
    store.import_release(release_directory)
    second = _write_release(
        tmp_path,
        release_id="release-2",
        release_date="2026-12-02T11:06:48Z",
        tables={
            "types": (
                "types-v1",
                SCHEMA,
                [{"id": 1, "published": True}, {"id": 2, "published": False}],
            ),
        },
    )
    manifest_bytes = (second / "release-2-manifest.json").read_bytes()
    manifest = parse_release_manifest(manifest_bytes)
    client = Mock(spec=SdeClient)
    client.tenant = "test"
    client._fetch_release_manifest.return_value = (manifest_bytes, manifest)
    received_names: set[str] = set()

    def download(
        directory: Path,
        raw: bytes,
        parsed: object,
        *,
        data_names: set[str],
        progress: object,
    ) -> Path:
        received_names.update(data_names)
        downloaded = directory / "release-2"
        (downloaded / "data").mkdir(parents=True)
        (downloaded / "schemas").mkdir()
        (downloaded / "release-2-manifest.json").write_bytes(raw)
        copyfile(
            second / "schemas" / "types.schema.json",
            downloaded / "schemas" / "types.schema.json",
        )
        for name in data_names:
            copyfile(
                second / "data" / f"{name}.jsonl",
                downloaded / "data" / f"{name}.jsonl",
            )
        return downloaded

    client._download_sync_release.side_effect = download

    summary = store.sync(client)  # pyright: ignore[reportArgumentType]

    assert summary.release_id == "release-2"
    assert received_names == set()
    assert store.current_release_id == "release-2"
    assert store.dataset_path("types", release="release-2") == store.dataset_path(
        "types", release="release-1"
    )


def test_open_rejects_path_outside_store(tmp_path: Path) -> None:
    """A store manifest cannot redirect a dataset read outside its root."""
    store = SdeFileStore.create(tmp_path / "store", tenant="test")
    release_directory = _write_release(
        tmp_path,
        release_id="release-1",
        release_date="2026-12-01T11:07:01Z",
        tables={"types": ("types-v1", SCHEMA, [{"id": 1}])},
    )
    store.import_release(release_directory)
    manifest_path = (
        tmp_path / "store" / "releases" / "release-1" / "store-manifest.json"
    )
    content = manifest_path.read_text(encoding="utf-8")
    manifest_path.write_text(
        content.replace("releases/release-1/data/types.jsonl", "../outside.jsonl"),
        encoding="utf-8",
    )

    with pytest.raises(FileStoreFormatError):
        SdeFileStore.open(tmp_path / "store")
