"""Tests for the directory-backed SDE store."""

import inspect
import subprocess
import sys
from pathlib import Path
from shutil import copyfile
from typing import get_type_hints
from unittest.mock import Mock

import pytest

from pfmsoft.eve_sd.client import SdeClient
from pfmsoft.eve_sd.database import SdeDatabase
from pfmsoft.eve_sd.errors import (
    DatabaseError,
    FileStoreFormatError,
    FileStoreIntegrityError,
    ReleaseImportError,
)
from pfmsoft.eve_sd.file_store import SdeFileStore
from pfmsoft.eve_sd.file_store import store as store_module
from pfmsoft.eve_sd.metadata import parse_release_manifest
from pfmsoft.eve_sd.model_generation import (
    ModelExerciseOptions,
    ModelFormat,
    ModelGenerationResult,
)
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


def test_generate_models_annotations_are_resolvable() -> None:
    """Runtime introspection resolves the public model-generation signature."""
    signature = inspect.signature(SdeFileStore.generate_models)
    hints = get_type_hints(SdeFileStore.generate_models)

    assert signature.parameters["formats"].annotation == tuple[ModelFormat, ...]
    assert hints["exercise"] == ModelExerciseOptions | None
    assert signature.return_annotation is ModelGenerationResult
    assert hints["return"] is ModelGenerationResult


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


def test_offline_sync_reuses_data_and_reactivates_retained_release(
    tmp_path: Path, release_directory: Path
) -> None:
    """Local sync reuses unchanged content and advances again after rollback."""
    store = SdeFileStore.init(tmp_path / "store", tenant="test")
    store.sync(release_directory)
    second = _write_release(
        tmp_path,
        release_id="release-2",
        release_date="2026-12-02T11:06:48Z",
        tables={"types": ("types-v1", SCHEMA, [{"id": 99}])},
    )
    store.sync(second)
    assert store.dataset_path("types", release="release-2") == store.dataset_path(
        "types", release="release-1"
    )
    store.rollback(release="release-1")
    store.sync(second)
    assert store.current_release_id == "release-2"
    with pytest.raises(ReleaseImportError, match="older"):
        store.sync(release_directory)
    assert store.current_release_id == "release-2"


def test_offline_sync_requires_even_reused_data(
    tmp_path: Path, release_directory: Path
) -> None:
    """A local sync is rejected if its complete release is missing a dataset."""
    store = SdeFileStore.init(tmp_path / "store", tenant="test")
    store.sync(release_directory)
    missing = _write_release(
        tmp_path,
        release_id="release-2",
        release_date="2026-12-02T11:06:48Z",
        tables={"types": ("types-v1", SCHEMA, [{"id": 1}])},
    )
    (missing / "data" / "types.jsonl").unlink()
    with pytest.raises(ReleaseImportError, match="types"):
        store.sync(missing)
    assert store.current_release_id == "release-1"


def test_offline_freshness_uses_only_manifest(
    tmp_path: Path, release_directory: Path
) -> None:
    """Freshness compares metadata without requiring dataset assets."""
    store = SdeFileStore.init(tmp_path / "store", tenant="test")
    (release_directory / "data" / "types.jsonl").unlink()
    report = store.freshness(release_directory)
    assert report.is_empty
    assert report.target_release_id == "release-1"
    assert report.datasets[0].status == "added"


@pytest.mark.parametrize("backend", ["database", "store"])
def test_seeded_create_and_offline_freshness(
    tmp_path: Path, release_directory: Path, backend: str
) -> None:
    """Both APIs create a seeded target and compare a local manifest."""
    path = tmp_path / backend
    if backend == "database":
        database = SdeDatabase.create(path, tenant="test", source=release_directory)
        try:
            assert database.get_release().release_id == "release-1"
            report = database.freshness(release_directory)
            assert report.datasets[0].status == "unchanged"
        finally:
            database.close()
    else:
        store = SdeFileStore.create(path, tenant="test", source=release_directory)
        assert store.get_release().release_id == "release-1"
        assert store.freshness(release_directory).datasets[0].status == "unchanged"


@pytest.mark.parametrize("backend", ["database", "store"])
def test_seeded_create_failure_leaves_no_target(
    tmp_path: Path, release_directory: Path, backend: str
) -> None:
    """Invalid source data does not publish an initial target."""
    (release_directory / "data" / "types.jsonl").unlink()
    path = tmp_path / backend
    cls = SdeDatabase if backend == "database" else SdeFileStore
    with pytest.raises(ReleaseImportError):
        cls.create(path, tenant="test", source=release_directory)
    assert not path.exists()


@pytest.mark.parametrize("backend", ["database", "store"])
def test_seeded_create_open_failure_removes_published_target(
    tmp_path: Path,
    release_directory: Path,
    backend: str,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Failure reopening a freshly published target cleans up that target."""
    path = tmp_path / backend
    cls = SdeDatabase if backend == "database" else SdeFileStore
    error = DatabaseError if backend == "database" else FileStoreFormatError

    def fail_open(*args: object, **kwargs: object) -> None:
        raise error("cannot reopen")

    monkeypatch.setattr(cls, "open", fail_open)
    with pytest.raises(error, match="cannot reopen"):
        cls.create(path, tenant="test", source=release_directory)
    assert not path.exists()


def test_seeded_store_create_does_not_replace_racing_directory(
    tmp_path: Path, release_directory: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A destination created during seeding is not overwritten."""
    destination = tmp_path / "store"
    publish = store_module.publish_directory

    def race(source: Path, target: Path) -> None:
        if target == destination:
            target.mkdir()
        publish(source, target)

    monkeypatch.setattr(store_module, "publish_directory", race)
    with pytest.raises(FileExistsError):
        SdeFileStore.create(destination, tenant="test", source=release_directory)
    assert destination.is_dir()
    assert list(destination.iterdir()) == []


def test_sync_pointer_failure_removes_unpublished_release(
    tmp_path: Path, release_directory: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A failed current-pointer update does not leave a visible orphan."""
    store = SdeFileStore.init(tmp_path / "store", tenant="test")
    store.sync(release_directory)
    second = _write_release(
        tmp_path,
        release_id="release-2",
        release_date="2026-12-02T11:06:48Z",
        tables={"types": ("v2", SCHEMA, [{"id": 3}])},
    )

    def fail_pointer(release_id: str) -> None:
        raise OSError("pointer write failed")

    monkeypatch.setattr(store, "_write_current", fail_pointer)
    with pytest.raises(OSError, match="pointer write failed"):
        store.sync(second)
    assert store.current_release_id == "release-1"
    assert [item.release_id for item in store.list_releases()] == ["release-1"]


def test_offline_sync_rejects_retained_schema_conflict(
    tmp_path: Path, release_directory: Path
) -> None:
    """An existing release ID cannot be resynced with different schema bytes."""
    store = SdeFileStore.init(tmp_path / "store", tenant="test")
    store.sync(release_directory)
    schema = release_directory / "schemas" / "types.schema.json"
    schema.write_text(schema.read_text() + " ", encoding="utf-8")
    with pytest.raises(FileStoreIntegrityError, match="schema"):
        store.sync(release_directory)
    assert store.current_release_id == "release-1"


def test_offline_sync_rejects_corrupted_retained_data(
    tmp_path: Path, release_directory: Path
) -> None:
    """Reactivation rejects a retained release with changed data bytes."""
    store = SdeFileStore.init(tmp_path / "store", tenant="test")
    store.sync(release_directory)
    second = _write_release(
        tmp_path,
        release_id="release-2",
        release_date="2026-12-02T11:06:48Z",
        tables={"types": ("types-v2", SCHEMA, [{"id": 3}])},
    )
    store.sync(second)
    store.rollback(release="release-1")
    retained_data = store.dataset_path("types", release="release-2")
    original = retained_data.read_bytes()
    corrupted = original.replace(b'"id": 3', b'"id": 9', 1)
    assert corrupted != original and len(corrupted) == len(original)
    retained_data.write_bytes(corrupted)

    with pytest.raises(FileStoreIntegrityError, match="types.*data"):
        store.sync(second)

    assert store.current_release_id == "release-1"


def test_rollback_rejects_corrupted_retained_data(
    tmp_path: Path, release_directory: Path
) -> None:
    """Rollback rejects a retained release with changed data bytes."""
    store = SdeFileStore.init(tmp_path / "store", tenant="test")
    store.sync(release_directory)
    second = _write_release(
        tmp_path,
        release_id="release-2",
        release_date="2026-12-02T11:06:48Z",
        tables={"types": ("types-v2", SCHEMA, [{"id": 3}])},
    )
    store.sync(second)
    retained_data = store.dataset_path("types", release="release-1")
    original = retained_data.read_bytes()
    corrupted = original.replace(b'"id": 1', b'"id": 9', 1)
    assert corrupted != original and len(corrupted) == len(original)
    retained_data.write_bytes(corrupted)

    with pytest.raises(FileStoreIntegrityError, match="types.*data"):
        store.rollback(release="release-1")

    assert store.current_release_id == "release-2"


@pytest.mark.parametrize("data_version", ["types-v1", "types-v2"])
def test_sync_rejects_corrupted_reusable_schema(
    tmp_path: Path, release_directory: Path, data_version: str
) -> None:
    """A later release cannot reuse a corrupted same-size schema asset."""
    store = SdeFileStore.init(tmp_path / "store", tenant="test")
    store.sync(release_directory)
    second = _write_release(
        tmp_path,
        release_id="release-2",
        release_date="2026-12-02T11:06:48Z",
        tables={"types": (data_version, SCHEMA, [{"id": 3}])},
    )
    stored_schema = (
        store.path / "releases" / "release-1" / "schemas" / "types.schema.json"
    )
    original = stored_schema.read_bytes()
    corrupted = original.replace(b"integer", b"boolean")
    assert corrupted != original and len(corrupted) == len(original)
    stored_schema.write_bytes(corrupted)

    with pytest.raises(FileStoreIntegrityError, match="types.*schema"):
        store.sync(second)

    assert store.current_release_id == "release-1"
    assert not (store.path / "releases" / "release-2").exists()


def test_sync_rejects_corrupted_reusable_data(
    tmp_path: Path, release_directory: Path
) -> None:
    """A later release cannot reuse a corrupted same-size data asset."""
    store = SdeFileStore.init(tmp_path / "store", tenant="test")
    store.sync(release_directory)
    second = _write_release(
        tmp_path,
        release_id="release-2",
        release_date="2026-12-02T11:06:48Z",
        tables={"types": ("types-v1", SCHEMA, [{"id": 3}])},
    )
    stored_data = store.dataset_path("types")
    original = stored_data.read_bytes()
    corrupted = original.replace(b'"id": 1', b'"id": 9', 1)
    assert corrupted != original and len(corrupted) == len(original)
    stored_data.write_bytes(corrupted)

    with pytest.raises(FileStoreIntegrityError, match="types.*data"):
        store.sync(second)

    assert store.current_release_id == "release-1"
    assert not (store.path / "releases" / "release-2").exists()


def test_import_iterate_convert_verify_and_reopen(
    tmp_path: Path, release_directory: Path
) -> None:
    """A complete release is readable as raw and converted objects."""
    path = tmp_path / "store"
    store = SdeFileStore.init(path, tenant="test")
    summary = store.sync(release_directory)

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
    store = SdeFileStore.init(tmp_path / "store", tenant="test")
    store.sync(release_directory)
    asset = store.dataset_path("types")
    asset.write_bytes(b'{"id":99}\n')

    with pytest.raises(FileStoreIntegrityError, match="types"):
        store.verify(dataset="types")


def test_sync_reuses_unchanged_dataset_files(
    tmp_path: Path, release_directory: Path
) -> None:
    """A later release reuses unchanged data and advances the current pointer."""
    store = SdeFileStore.init(tmp_path / "store", tenant="test")
    store.sync(release_directory)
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
    client._download_sync_release.reset_mock()
    store.sync(client)  # pyright: ignore[reportArgumentType]
    client._download_sync_release.assert_called_once()


def test_open_rejects_path_outside_store(tmp_path: Path) -> None:
    """A store manifest cannot redirect a dataset read outside its root."""
    store = SdeFileStore.init(tmp_path / "store", tenant="test")
    release_directory = _write_release(
        tmp_path,
        release_id="release-1",
        release_date="2026-12-01T11:07:01Z",
        tables={"types": ("types-v1", SCHEMA, [{"id": 1}])},
    )
    store.sync(release_directory)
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
