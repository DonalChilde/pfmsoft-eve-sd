"""Tests for the rewrite-era database CLI commands."""

import json
from collections.abc import Callable
from pathlib import Path

import pytest
from typer.testing import CliRunner

from pfmsoft.eve_sd import DownloadProgress, ImportSummary, SdeDatabase
from pfmsoft.eve_sd.cli.main_typer import app
from pfmsoft.eve_sd.settings import EveSDSettings

runner = CliRunner()

SUMMARY = ImportSummary(
    release_id="r2",
    added=("new",),
    changed=("types",),
    reused=("groups",),
    removed=("old",),
)
SUMMARY_JSON = {
    "release_id": "r2",
    "added": ["new"],
    "changed": ["types"],
    "reused": ["groups"],
    "removed": ["old"],
}


@pytest.fixture(autouse=True)
def isolate_cli_settings(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Prevent CLI initialization from changing real settings or logging."""
    settings = EveSDSettings(tmp_path, tmp_path / "logs")
    monkeypatch.setattr("pfmsoft.eve_sd.cli.main_typer.get_settings", lambda: settings)
    monkeypatch.setattr(
        "pfmsoft.eve_sd.cli.main_typer.setup_logging", lambda *, log_dir: None
    )


@pytest.fixture
def database_path(tmp_path: Path) -> Path:
    """Create an empty test-tenant database and return its path."""
    path = tmp_path / "sde.db"
    SdeDatabase.create(path, tenant="test").close()
    return path


def test_init_creates_database_and_refuses_existing_path(tmp_path: Path) -> None:
    """Init creates an empty tenant database and never replaces an existing file."""
    path = tmp_path / "sde.db"

    created = runner.invoke(app, ["db", "init", "--db", str(path), "--tenant", "test"])
    repeated = runner.invoke(app, ["db", "init", "--db", str(path), "--tenant", "test"])

    assert created.exit_code == 0, created.output
    assert json.loads(created.stdout) == {"database": str(path), "tenant": "test"}
    with SdeDatabase.open(path) as database:
        assert database.tenant == "test"
    assert repeated.exit_code == 1
    assert repeated.stdout == ""
    assert "Error:" in repeated.stderr


def test_import_passes_source_directory_and_emits_summary(
    database_path: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Import delegates the --from directory to the database and emits JSON."""
    source = tmp_path / "release"
    source.mkdir()
    received: list[Path] = []

    def import_release(self: SdeDatabase, directory: Path) -> ImportSummary:
        received.append(directory)
        return SUMMARY

    monkeypatch.setattr(SdeDatabase, "import_release", import_release)

    result = runner.invoke(
        app, ["db", "import", "--db", str(database_path), "--from", str(source)]
    )

    assert result.exit_code == 0, result.output
    assert received == [source]
    assert json.loads(result.stdout) == SUMMARY_JSON


def test_import_reports_missing_database(tmp_path: Path) -> None:
    """Commands that need a database open it rather than creating one."""
    path = tmp_path / "missing.db"
    source = tmp_path / "release"
    source.mkdir()

    result = runner.invoke(
        app, ["db", "import", "--db", str(path), "--from", str(source)]
    )

    assert result.exit_code == 1
    assert result.stdout == ""
    assert "Database does not exist" in result.stderr
    assert not path.exists()


def test_sync_uses_database_tenant_and_reports_progress(
    database_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Sync builds a client for the database tenant and reports progress."""
    tenants: list[str] = []

    class FakeClient:
        def __init__(self, *, tenant: str) -> None:
            tenants.append(tenant)
            self.tenant = tenant

        def __enter__(self) -> FakeClient:
            return self

        def __exit__(self, *args: object) -> None:
            return None

    def sync(
        self: SdeDatabase,
        client: FakeClient,
        *,
        progress: Callable[[DownloadProgress], None] | None = None,
    ) -> ImportSummary:
        if progress is not None:
            progress(DownloadProgress("types", "jsonl", 1, 2))
        return SUMMARY

    monkeypatch.setattr("pfmsoft.eve_sd.cli.db.SdeClient", FakeClient)
    monkeypatch.setattr(SdeDatabase, "sync", sync)

    result = runner.invoke(app, ["db", "sync", "--db", str(database_path)])
    quiet = runner.invoke(app, ["db", "sync", "--db", str(database_path), "--quiet"])

    assert result.exit_code == 0, result.output
    assert tenants == ["test", "test"]
    assert json.loads(result.stdout) == SUMMARY_JSON
    assert "[1/2] types (jsonl)" in result.stderr
    assert quiet.exit_code == 0, quiet.output
    assert quiet.stderr == ""
