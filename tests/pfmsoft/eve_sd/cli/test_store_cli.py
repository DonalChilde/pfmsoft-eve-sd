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
from tests.pfmsoft.eve_sd.test_localization import (
    _write_localized_release,  # pyright: ignore[reportPrivateUsage]
)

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

    settings = EveSDSettings(
        application_directory=tmp_path,
        sde_database_file=tmp_path / "sde_db.sqlite",
        logging_directory=tmp_path / "logs",
    )
    monkeypatch.setattr(
        "pfmsoft.eve_sd.cli.main_typer.get_settings",
        lambda *, application_directory=None: settings,
    )
    monkeypatch.setattr(
        "pfmsoft.eve_sd.cli.main_typer.initialize_settings", lambda value: value
    )
    monkeypatch.setattr(
        "pfmsoft.eve_sd.cli.main_typer.setup_logging",
        lambda *, log_dir, log_level: None,
    )


def _release(root: Path) -> Path:
    return _write_release(
        root,
        release_id="release-1",
        release_date="2026-12-01T11:07:01Z",
        tables={"types": ("v1", SCHEMA, [{"id": 1}])},
    )


def test_init_and_offline_sync_and_freshness(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The store CLI initializes empty and synchronizes a local release."""
    release = _release(tmp_path)
    path = tmp_path / "store"

    def fail_client(*args: object, **kwargs: object) -> None:
        raise AssertionError("offline operation constructed a client")

    monkeypatch.setattr("pfmsoft.eve_sd.cli.storage.SdeClient", fail_client)
    init = runner.invoke(app, ["store", "init", "--store", str(path)])
    assert init.exit_code == 0, init.output
    sync = runner.invoke(
        app, ["store", "sync", "--store", str(path), "--from", str(release)]
    )
    assert sync.exit_code == 0, sync.output
    assert json.loads(sync.stdout)["release_id"] == "release-1"
    freshness = runner.invoke(
        app, ["store", "freshness", "--store", str(path), "--from", str(release)]
    )
    assert freshness.exit_code == 0, freshness.output
    assert json.loads(freshness.stdout)["target_release_id"] == "release-1"
    assert "tenant cannot be verified" in freshness.stderr
    for command in ("releases", "release", "datasets", "schema"):
        arguments = ["store", command, "--store", str(path)]
        if command == "schema":
            arguments += ["--dataset", "types"]
        result = runner.invoke(app, arguments)
        assert result.exit_code == 0, result.output
        assert json.loads(result.stdout)


def test_init_and_create_use_configured_default_tenant(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """File-store creation uses host settings when --tenant is omitted."""
    from pfmsoft.eve_sd.settings import EveSDSettings

    settings = EveSDSettings(
        application_directory=tmp_path,
        sde_database_file=tmp_path / "sde_db.sqlite",
        logging_directory=tmp_path / "logs",
        default_tenant="configured",
    )
    monkeypatch.setattr(
        "pfmsoft.eve_sd.cli.main_typer.get_settings",
        lambda *, application_directory=None: settings,
    )
    release = _release(tmp_path)

    initialized = runner.invoke(
        app, ["store", "init", "--store", str(tmp_path / "empty")]
    )
    created = runner.invoke(
        app,
        [
            "store",
            "create",
            "--store",
            str(tmp_path / "seeded"),
            "--from",
            str(release),
        ],
    )

    assert initialized.exit_code == created.exit_code == 0
    assert json.loads(initialized.stdout)["tenant"] == "configured"
    assert json.loads(created.stdout)["tenant"] == "configured"


def test_store_rollback_returns_previous_and_current_ids(tmp_path: Path) -> None:
    """CLI rollback reports both sides of the active-release change."""
    first = _release(tmp_path)
    second = _write_release(
        tmp_path,
        release_id="release-2",
        release_date="2026-12-02T11:06:48Z",
        tables={"types": ("v2", SCHEMA, [{"id": 2}])},
    )
    store = SdeFileStore.init(tmp_path / "store", tenant="test")
    store.sync(first)
    store.sync(second)
    result = runner.invoke(
        app,
        ["store", "rollback", "--store", str(store.path), "--release", "release-1"],
    )
    assert result.exit_code == 0, result.output
    assert json.loads(result.stdout) == {
        "previous_release_id": "release-2",
        "current_release_id": "release-1",
    }


def test_verify_help_explains_dataset_scope() -> None:
    """Verify help distinguishes scoped hashing from release-wide checks."""
    result = runner.invoke(
        app,
        ["store", "verify", "--help"],
        env={"COLUMNS": "160", "_TYPER_FORCE_DISABLE_TERMINAL": "1"},
    )

    assert result.exit_code == 0, result.output
    help_text = " ".join(result.stdout.split())
    assert "--dataset limits asset hashing" in help_text
    assert "metadata, paths, and sizes for every dataset" in help_text
    assert "Opening the store also validates its current release" in help_text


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

    original_sync = SdeFileStore.sync

    def sync_local(
        self: SdeFileStore,
        source: FakeClient,
        *,
        progress: Callable[..., object] | None = None,
    ) -> object:
        assert source.tenant == "test"
        return original_sync(self, release)

    monkeypatch.setattr("pfmsoft.eve_sd.cli.storage.SdeClient", FakeClient)
    monkeypatch.setattr(SdeFileStore, "sync", sync_local)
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


def test_store_models_generates_without_exercise(tmp_path: Path) -> None:
    """Generate selected formats for a retained file-store release."""
    store = SdeFileStore.init(tmp_path / "store", tenant="test")
    store.sync(_release(tmp_path))
    output = tmp_path / "generated"
    args = [
        "store",
        "models",
        "--store",
        str(store.path),
        "--to",
        str(output),
        "--format",
        "dataclass",
        "--format",
        "msgspec",
        "--dataset",
        "types",
        "--release",
        "release-1",
    ]

    result = runner.invoke(app, args)
    assert result.exit_code == 0, result.output
    data = json.loads(result.stdout)
    assert data["release_id"] == "release-1"
    assert data["formats"] == ["dataclass", "msgspec"]
    assert len(data["files"]) == 6
    assert "exercise_report" not in data
    assert not (output / "model-exercise.json").exists()

    repeated = runner.invoke(app, args)
    assert repeated.exit_code == 1
    assert "already exists" in repeated.stderr
    overwritten = runner.invoke(app, [*args, "--overwrite"])
    assert overwritten.exit_code == 0, overwritten.output


def test_store_models_generates_localized_models(tmp_path: Path) -> None:
    """The localized flag writes localized packages for a file store."""
    store = SdeFileStore.init(tmp_path / "store", tenant="test")
    store.sync(_write_localized_release(tmp_path))
    output = tmp_path / "generated"

    result = runner.invoke(
        app,
        [
            "store",
            "models",
            "--store",
            str(store.path),
            "--to",
            str(output),
            "--format",
            "dataclass",
            "--localized",
        ],
    )

    assert result.exit_code == 0, result.output
    assert (output / "eve_sde_dataclass_localized" / "models.py").is_file()


def test_store_models_exercises_selected_dataset(tmp_path: Path) -> None:
    """Exercise flags produce a tagged report with progress only on stderr."""
    store = SdeFileStore.init(tmp_path / "store", tenant="test")
    store.sync(_release(tmp_path))
    output = tmp_path / "generated"
    result = runner.invoke(
        app,
        [
            "store",
            "models",
            "--store",
            str(store.path),
            "--to",
            str(output),
            "--format",
            "typeddict",
            "--format",
            "msgspec",
            "--dataset",
            "types",
            "--exercise",
            "--exercise-repeat",
            "2",
        ],
    )
    assert result.exit_code == 0, result.output
    data = json.loads(result.stdout)
    report = data["exercise_report"]
    assert report["source"]["kind"] == "file_store"
    assert report["success"] is True
    assert len(report["trials"]) == 4
    assert Path(data["exercise_report_path"]).is_file()
    assert "Exercising" in result.stderr


@pytest.mark.parametrize(
    ("arguments", "message"),
    [
        ([], "--format"),
        (["--format", "unknown"], "Unsupported model format"),
        (["--format", "msgspec", "--exercise-repeat", "2"], "requires --exercise"),
        (
            ["--format", "msgspec", "--exercise", "--exercise-repeat", "0"],
            "greater than or equal",
        ),
    ],
)
def test_store_models_rejects_invalid_options(
    tmp_path: Path, arguments: list[str], message: str
) -> None:
    """Invalid generation options fail without creating output."""
    store = SdeFileStore.init(tmp_path / "store", tenant="test")
    store.sync(_release(tmp_path))
    output = tmp_path / "generated"
    result = runner.invoke(
        app,
        [
            "store",
            "models",
            "--store",
            str(store.path),
            "--to",
            str(output),
            *arguments,
        ],
    )
    assert result.exit_code != 0
    assert message in result.output
    assert not output.exists()


def test_store_models_preserves_failed_exercise_report(tmp_path: Path) -> None:
    """Failed conversions exit nonzero and retain the generated files and report."""
    release = _write_release(
        tmp_path,
        release_id="release-1",
        release_date="2026-12-01T11:07:01Z",
        tables={"types": ("v1", SCHEMA, [{"id": 1, "unexpected": True}])},
    )
    store = SdeFileStore.init(tmp_path / "store", tenant="test")
    store.sync(release)
    output = tmp_path / "generated"
    result = runner.invoke(
        app,
        [
            "store",
            "models",
            "--store",
            str(store.path),
            "--to",
            str(output),
            "--format",
            "dataclass",
            "--exercise",
        ],
    )
    assert result.exit_code == 1, result.output
    assert result.stdout == ""
    assert "model-exercise.json" in result.stderr
    report = json.loads((output / "model-exercise.json").read_text(encoding="utf-8"))
    assert report["success"] is False
    assert (output / "eve_sde_dataclass" / "models.py").is_file()
