"""Tests for the rewrite-era database CLI commands."""

import json
from collections.abc import Callable
from pathlib import Path

import pytest
from typer.testing import CliRunner

from pfmsoft.eve_sd import (
    DatasetFreshness,
    DownloadProgress,
    FreshnessReport,
    ImportSummary,
    SdeDatabase,
)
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


def _write_release(root: Path) -> Path:
    """Write a complete release with integer- and string-keyed datasets."""
    tables: dict[str, tuple[dict[str, object], list[dict[str, object]]]] = {
        "types": (
            {
                "type": "object",
                "x-sde-key": "id",
                "properties": {"id": {"type": "integer"}},
            },
            [{"id": 2, "name": "b"}, {"id": 1, "name": "a"}],
        ),
        "names": (
            {
                "type": "object",
                "x-sde-key": "name",
                "properties": {"name": {"type": "string"}},
            },
            [{"name": "587"}],
        ),
    }
    release_dir = root / "r1"
    (release_dir / "data").mkdir(parents=True)
    (release_dir / "schemas").mkdir()
    manifest_tables: dict[str, object] = {}
    for name, (schema, records) in tables.items():
        manifest_tables[name] = {
            "version": f"{name}-v1",
            "jsonl": {
                "url": f"https://example.test/r1/{name}.jsonl",
                "recordSchemaUrl": f"https://example.test/r1/{name}.schema.json",
            },
        }
        (release_dir / "data" / f"{name}.jsonl").write_text(
            "".join(json.dumps(record) + "\n" for record in records),
            encoding="utf-8",
        )
        (release_dir / "schemas" / f"{name}.schema.json").write_text(
            json.dumps(schema), encoding="utf-8"
        )
    manifest = {
        "release": "r1",
        "buildNumber": 1,
        "releaseDate": "2026-12-01T11:07:01Z",
        "tables": manifest_tables,
    }
    (release_dir / "r1-manifest.json").write_text(
        json.dumps(manifest), encoding="utf-8"
    )
    return release_dir


@pytest.fixture
def populated_path(database_path: Path, tmp_path: Path) -> Path:
    """Return a test database containing one imported release."""
    with SdeDatabase.open(database_path) as database:
        database.import_release(_write_release(tmp_path / "releases"))
    return database_path


def _invoke_json(*args: str) -> object:
    """Invoke a successful command and decode its JSON stdout."""
    result = runner.invoke(app, ["db", *args])
    assert result.exit_code == 0, result.output
    return json.loads(result.stdout)


def test_release_queries_emit_json(populated_path: Path) -> None:
    """Release and dataset metadata commands emit API results as JSON."""
    db = str(populated_path)

    releases = _invoke_json("releases", "--db", db)
    manifest = _invoke_json("release", "--db", db, "--release", "r1")
    datasets = _invoke_json("datasets", "--db", db)

    assert releases == [
        {
            "release_id": "r1",
            "build_number": 1,
            "release_date": "2026-12-01T11:07:01Z",
            "is_current": True,
        }
    ]
    assert isinstance(manifest, dict)
    assert manifest["release"] == "r1"
    assert isinstance(datasets, list)
    assert {dataset["name"] for dataset in datasets} == {"types", "names"}


def test_dataset_queries_emit_json(populated_path: Path) -> None:
    """Schema, count, and records commands query the selected dataset."""
    db = str(populated_path)

    schema = _invoke_json("schema", "--db", db, "--dataset", "types")
    count = _invoke_json("count", "--db", db, "--dataset", "types")
    records = _invoke_json(
        "records", "--db", db, "--dataset", "types", "--limit", "1", "--offset", "1"
    )

    assert isinstance(schema, dict)
    assert schema["x-sde-key"] == "id"
    assert count == 2
    assert records == [[2, {"id": 2, "name": "b"}]]


def test_get_parses_key_by_dataset_key_type(populated_path: Path) -> None:
    """Get parses integer keys for integer datasets and keeps string keys."""
    db = str(populated_path)

    integer = _invoke_json("get", "--db", db, "--dataset", "types", "--key", "1")
    string = _invoke_json("get", "--db", db, "--dataset", "names", "--key", "587")

    assert integer == {"id": 1, "name": "a"}
    assert string == {"name": "587"}


@pytest.mark.parametrize(
    ("dataset", "key", "message"),
    [
        ("types", "99", "Record 99 is not present"),
        ("types", "abc", "integer record key"),
        ("missing", "1", "Dataset 'missing' is not present"),
    ],
)
def test_get_reports_missing_or_invalid_records(
    populated_path: Path, dataset: str, key: str, message: str
) -> None:
    """Missing records, bad keys, and unknown datasets are nonzero errors."""
    result = runner.invoke(
        app,
        ["db", "get", "--db", str(populated_path), "--dataset", dataset, "--key", key],
    )

    assert result.exit_code == 1
    assert result.stdout == ""
    assert message in result.stderr


def test_query_reports_unknown_release(populated_path: Path) -> None:
    """Selecting a release that is not retained is a nonzero error."""
    result = runner.invoke(
        app, ["db", "release", "--db", str(populated_path), "--release", "nope"]
    )

    assert result.exit_code == 1
    assert result.stdout == ""
    assert "Error:" in result.stderr


def test_freshness_uses_database_tenant_and_emits_report(
    database_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Freshness compares against a client for the database tenant."""
    tenants: list[str] = []
    report = FreshnessReport(
        local_release_id=None,
        local_build_number=None,
        remote_release_id="r1",
        remote_build_number=1,
        is_empty=True,
        datasets=(DatasetFreshness("types", "added", None, "v1"),),
    )

    class FakeClient:
        def __init__(self, *, tenant: str) -> None:
            tenants.append(tenant)

        def __enter__(self) -> FakeClient:
            return self

        def __exit__(self, *args: object) -> None:
            return None

    monkeypatch.setattr("pfmsoft.eve_sd.cli.db.SdeClient", FakeClient)
    monkeypatch.setattr(SdeDatabase, "freshness", lambda self, client: report)

    output = _invoke_json("freshness", "--db", str(database_path))

    assert tenants == ["test"]
    assert output == {
        "local_release_id": None,
        "local_build_number": None,
        "remote_release_id": "r1",
        "remote_build_number": 1,
        "is_empty": True,
        "datasets": [
            {
                "dataset": "types",
                "status": "added",
                "local_version": None,
                "remote_version": "v1",
            }
        ],
    }


@pytest.mark.parametrize(
    ("indent_args", "expected"),
    [
        ([], '[\n  {\n    "release_id": "r1",'),
        (["--indent", "0"], '[{"release_id": "r1", '),
        (["--indent", "-1"], '[{"release_id":"r1",'),
    ],
)
def test_indent_formats_json_output(
    populated_path: Path, indent_args: list[str], expected: str
) -> None:
    """JSON output defaults to two-space indent; 0 is one line; negative compact."""
    result = runner.invoke(
        app, ["db", "releases", "--db", str(populated_path), *indent_args]
    )

    assert result.exit_code == 0, result.output
    assert result.stdout.startswith(expected)


@pytest.mark.parametrize(
    "command",
    [
        ["remote", "tenants"],
        ["remote", "releases"],
        ["remote", "release"],
        ["download"],
        *(
            ["db", name]
            for name in (
                "init",
                "import",
                "sync",
                "freshness",
                "releases",
                "release",
                "datasets",
                "schema",
                "count",
                "get",
                "records",
            )
        ),
    ],
)
def test_json_commands_offer_indent(command: list[str]) -> None:
    """Every command that writes JSON exposes the --indent option."""
    result = runner.invoke(app, [*command, "--help"])

    assert result.exit_code == 0, result.output
    assert "--indent" in result.stdout
