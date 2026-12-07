"""Tests for the file-store CLI commands."""

import json
from collections.abc import Callable
from pathlib import Path
from types import TracebackType
from typing import Self

import pytest
from typer.testing import CliRunner

from pfmsoft.eve_sd.cli.main_typer import app
from pfmsoft.eve_sd.file_store import SdeFileStore
from tests.pfmsoft.eve_sd.database.test_queries import _write_release  # pyright: ignore[reportPrivateUsage]

runner = CliRunner()
SCHEMA: dict[str, object] = {
    "type": "object",
    "x-sde-key": "id",
    "properties": {"id": {"type": "integer"}},
}


@pytest.fixture(autouse=True)
def isolate_cli_settings(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Prevent standalone CLI setup from touching user configuration."""
    from pfmsoft.eve_sd.settings import EveSDSettings

    settings = EveSDSettings(tmp_path, tmp_path / "logs")
    monkeypatch.setattr("pfmsoft.eve_sd.cli.main_typer.get_settings", lambda: settings)
    monkeypatch.setattr(
        "pfmsoft.eve_sd.cli.main_typer.setup_logging", lambda *, log_dir: None
    )


def _release(root: Path) -> Path:
    return _write_release(
        root,
        release_id="release-1",
        release_date="2026-12-01T11:07:01Z",
        tables={"types": ("v1", SCHEMA, [{"id": 1}])},
    )


def test_create_imports_local_release_without_network(tmp_path: Path) -> None:
    """The --from source creates a seeded store and reports its identity."""
    release = _release(tmp_path)
    destination = tmp_path / "store"

    result = runner.invoke(
        app,
        [
            "store",
            "create",
            "--store",
            str(destination),
            "--tenant",
            "test",
            "--from",
            str(release),
        ],
    )

    assert result.exit_code == 0, result.output
    assert json.loads(result.stdout) == {
        "store": str(destination.resolve()),
        "tenant": "test",
        "release_id": "release-1",
    }
    assert "tenant cannot be verified" in result.stderr
    store = SdeFileStore.open(destination, tenant="test")
    assert list(store.iter_records("types")) == [{"id": 1}]


def test_create_requires_exactly_one_source(tmp_path: Path) -> None:
    """Create rejects neither or both sources before creating the destination."""
    release = _release(tmp_path)
    destination = tmp_path / "store"
    args = ["store", "create", "--store", str(destination)]

    missing = runner.invoke(app, args)
    both = runner.invoke(app, [*args, "--download", "--from", str(release)])

    assert missing.exit_code == 1
    assert both.exit_code == 1
    assert "Choose exactly one source" in missing.stderr
    assert "Choose exactly one source" in both.stderr
    assert not destination.exists()


def test_create_downloads_release_into_atomic_store(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The --download source seeds the store from the selected tenant."""
    release = _release(tmp_path)

    class FakeClient:
        """Minimal client fake for the create command."""

        def __init__(self, *, tenant: str) -> None:
            self.tenant = tenant

        def __enter__(self) -> Self:
            return self

        def __exit__(
            self,
            exc_type: type[BaseException] | None,
            exc_value: BaseException | None,
            traceback: TracebackType | None,
        ) -> None:
            return None

        def download_release(
            self, output_root: Path, *, progress: Callable[..., object]
        ) -> Path:
            return release

    monkeypatch.setattr("pfmsoft.eve_sd.cli.store.SdeClient", FakeClient)
    destination = tmp_path / "downloaded-store"

    result = runner.invoke(
        app,
        [
            "store",
            "create",
            "--store",
            str(destination),
            "--tenant",
            "test",
            "--download",
        ],
    )

    assert result.exit_code == 0, result.output
    store = SdeFileStore.open(destination)
    assert store.get_release().release_id == "release-1"
    assert not list(tmp_path.glob(".downloaded-store.*"))
