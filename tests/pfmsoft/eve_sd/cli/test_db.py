"""Tests for the rewrite-era database CLI commands."""

import json
from collections.abc import Callable
from pathlib import Path
from typing import Self

import pytest
from typer.testing import CliRunner

from pfmsoft.eve_sd import (
    DatasetFreshness,
    DownloadProgress,
    FreshnessReport,
    ImportSummary,
    LocalizedLanguage,
    SdeDatabase,
)
from pfmsoft.eve_sd.cli.main_typer import app
from pfmsoft.eve_sd.settings import EveSDSettings
from tests.pfmsoft.eve_sd.database.test_queries import (  # pyright: ignore[reportPrivateUsage]
    _write_release as _write_query_release,
)
from tests.pfmsoft.eve_sd.test_localization import (
    LOCALIZED_RECORDS,
    LOCALIZED_SCHEMA,
    _write_localized_release,  # pyright: ignore[reportPrivateUsage]
)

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
    settings = EveSDSettings(
        application_directory=tmp_path / "application",
        sde_database_file=tmp_path / "application" / "sde_db.sqlite",
        logging_directory=tmp_path / "application" / "logs",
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


@pytest.fixture
def database_path(tmp_path: Path) -> Path:
    """Create an empty test-tenant database and return its path."""
    path = tmp_path / "sde.db"
    SdeDatabase.init(path, tenant="test").close()
    return path


def test_init_creates_database_and_refuses_existing_path(tmp_path: Path) -> None:
    """Init creates an empty tenant database and never replaces an existing file."""
    path = tmp_path / "nested" / "database" / "sde.db"

    created = runner.invoke(app, ["db", "init", "--db", str(path), "--tenant", "test"])
    repeated = runner.invoke(app, ["db", "init", "--db", str(path), "--tenant", "test"])

    assert created.exit_code == 0, created.output
    assert json.loads(created.stdout) == {"database": str(path), "tenant": "test"}
    with SdeDatabase.open(path) as database:
        assert database.tenant == "test"
    assert repeated.exit_code == 1
    assert repeated.stdout == ""
    assert "Error:" in repeated.stderr


def test_init_sync_and_query_use_managed_database_by_default(tmp_path: Path) -> None:
    """Database commands use the settings path when --db is omitted."""
    managed_path = tmp_path / "application" / "sde_db.sqlite"
    release = _write_release(tmp_path / "managed-release")

    initialized = runner.invoke(app, ["db", "init", "--tenant", "test"])
    synced = runner.invoke(app, ["db", "sync", "--from", str(release)])
    count = runner.invoke(app, ["db", "count", "--dataset", "types", "--indent", "-1"])

    assert initialized.exit_code == 0, initialized.output
    assert json.loads(initialized.stdout)["database"] == str(managed_path)
    assert synced.exit_code == 0, synced.output
    assert json.loads(synced.stdout)["release_id"] == "r1"
    assert count.exit_code == 0, count.output
    assert count.stdout == "2\n"
    assert managed_path.is_file()


def test_create_uses_managed_database_by_default(tmp_path: Path) -> None:
    """Seeded creation publishes to the application-managed path."""
    managed_path = tmp_path / "application" / "sde_db.sqlite"
    release = _write_release(tmp_path / "managed-create")

    result = runner.invoke(
        app,
        ["db", "create", "--from", str(release), "--tenant", "test"],
    )

    assert result.exit_code == 0, result.output
    assert json.loads(result.stdout) == {
        "database": str(managed_path),
        "tenant": "test",
        "release_id": "r1",
    }
    assert managed_path.is_file()


def test_init_and_create_use_configured_default_tenant(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Database creation uses host settings when --tenant is omitted."""
    settings = EveSDSettings(
        application_directory=tmp_path / "application",
        sde_database_file=tmp_path / "application" / "sde_db.sqlite",
        logging_directory=tmp_path / "application" / "logs",
        default_tenant="configured",
    )
    monkeypatch.setattr(
        "pfmsoft.eve_sd.cli.main_typer.get_settings",
        lambda *, application_directory=None: settings,
    )
    release = _write_release(tmp_path / "configured-release")

    initialized = runner.invoke(app, ["db", "init", "--db", str(tmp_path / "empty.db")])
    created = runner.invoke(
        app,
        [
            "db",
            "create",
            "--db",
            str(tmp_path / "seeded.db"),
            "--from",
            str(release),
        ],
    )

    assert initialized.exit_code == created.exit_code == 0
    assert json.loads(initialized.stdout)["tenant"] == "configured"
    assert json.loads(created.stdout)["tenant"] == "configured"


def test_explicit_database_overrides_managed_path(tmp_path: Path) -> None:
    """An explicit --db path never falls back to the managed database."""
    managed_path = tmp_path / "application" / "sde_db.sqlite"
    explicit_path = tmp_path / "user" / "sde.db"

    result = runner.invoke(
        app,
        ["db", "init", "--db", str(explicit_path), "--tenant", "test"],
    )

    assert result.exit_code == 0, result.output
    assert json.loads(result.stdout)["database"] == str(explicit_path)
    assert explicit_path.is_file()
    assert not managed_path.exists()


def test_open_command_does_not_create_missing_managed_database(
    tmp_path: Path,
) -> None:
    """Commands that open a database leave an absent managed path unchanged."""
    managed_path = tmp_path / "application" / "sde_db.sqlite"

    result = runner.invoke(app, ["db", "releases"])

    assert result.exit_code == 1
    assert result.stdout == ""
    assert "Database does not exist" in result.stderr
    assert not managed_path.exists()


def test_sync_passes_source_directory_and_emits_summary(
    database_path: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Sync delegates the --from directory to the database and emits JSON."""
    source = tmp_path / "release"
    source.mkdir()
    received: list[Path] = []

    def sync(
        self: SdeDatabase,
        directory: Path,
        *,
        progress: Callable[[DownloadProgress], None] | None = None,
    ) -> ImportSummary:
        received.append(directory)
        return SUMMARY

    monkeypatch.setattr(SdeDatabase, "sync", sync)

    result = runner.invoke(
        app, ["db", "sync", "--db", str(database_path), "--from", str(source)]
    )

    assert result.exit_code == 0, result.output
    assert received == [source]
    assert json.loads(result.stdout) == SUMMARY_JSON
    assert "Warning:" in result.stderr
    assert "tenant cannot be verified" in result.stderr
    assert "test" in result.stderr


def test_sync_reports_missing_database(tmp_path: Path) -> None:
    """Commands that need a database open it rather than creating one."""
    path = tmp_path / "missing.db"
    source = tmp_path / "release"
    source.mkdir()

    result = runner.invoke(
        app, ["db", "sync", "--db", str(path), "--from", str(source)]
    )

    assert result.exit_code == 1
    assert result.stdout == ""
    assert "Database does not exist" in result.stderr
    assert not path.exists()


def test_create_sync_and_freshness_offline(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Local database operations never construct a network client."""
    release = _write_release(tmp_path)
    path = tmp_path / "created.db"

    def fail_client(*args: object, **kwargs: object) -> None:
        raise AssertionError("offline operation constructed a client")

    monkeypatch.setattr("pfmsoft.eve_sd.cli.storage.SdeClient", fail_client)
    created = runner.invoke(
        app,
        ["db", "create", "--db", str(path), "--from", str(release), "--tenant", "test"],
    )
    assert created.exit_code == 0, created.output
    assert json.loads(created.stdout)["release_id"] == "r1"
    assert "tenant cannot be verified" in created.stderr
    synced = runner.invoke(
        app, ["db", "sync", "--db", str(path), "--from", str(release)]
    )
    assert synced.exit_code == 0, synced.output
    (release / "data" / "types.jsonl").unlink()
    freshness = runner.invoke(
        app, ["db", "freshness", "--db", str(path), "--from", str(release)]
    )
    assert freshness.exit_code == 0, freshness.output
    assert json.loads(freshness.stdout)["target_release_id"] == "r1"


def test_models_command_generates_selected_formats(
    database_path: Path, tmp_path: Path
) -> None:
    """Model generation requires formats and reports generated package files."""
    release = _write_release(tmp_path)
    with SdeDatabase.open(database_path) as database:
        database.sync(release)
    output = tmp_path / "generated"
    result = runner.invoke(
        app,
        [
            "db",
            "models",
            "--db",
            str(database_path),
            "--to",
            str(output),
            "--format",
            "dataclass",
            "--format",
            "msgspec",
            "--dataset",
            "types",
        ],
    )
    assert result.exit_code == 0, result.output
    data = json.loads(result.stdout)
    assert data["release_id"] == "r1"
    assert data["formats"] == ["dataclass", "msgspec"]
    assert len(data["files"]) == 6
    assert (output / "eve_sde_dataclass" / "models.py").is_file()
    assert (output / "eve_sde_msgspec" / "converters.py").is_file()

    repeated = runner.invoke(
        app,
        [
            "db",
            "models",
            "--db",
            str(database_path),
            "--to",
            str(output),
            "--format",
            "dataclass",
        ],
    )
    assert repeated.exit_code == 1
    assert repeated.stdout == ""
    assert "already exists" in repeated.stderr


def test_models_command_requires_format(database_path: Path, tmp_path: Path) -> None:
    """A missing format is rejected without creating output."""
    output = tmp_path / "generated"
    result = runner.invoke(
        app, ["db", "models", "--db", str(database_path), "--to", str(output)]
    )
    assert result.exit_code != 0
    assert "--format" in result.output
    assert not output.exists()


def test_models_command_exercises_selected_dataset(
    database_path: Path, tmp_path: Path
) -> None:
    """Exercise flags produce JSON results while progress stays on stderr."""
    release = _write_release(tmp_path)
    with SdeDatabase.open(database_path) as database:
        database.sync(release)
    output = tmp_path / "generated"
    result = runner.invoke(
        app,
        [
            "db",
            "models",
            "--db",
            str(database_path),
            "--to",
            str(output),
            "--format",
            "typeddict",
            "--format",
            "msgspec",
            "--dataset",
            "names",
            "--exercise",
            "--exercise-repeat",
            "2",
        ],
    )
    assert result.exit_code == 0, result.output
    data = json.loads(result.stdout)
    assert data["exercise_report"]["success"] is True
    assert len(data["exercise_report"]["trials"]) == 4
    assert Path(data["exercise_report_path"]).is_file()
    assert "Exercising" in result.stderr


def test_models_command_generates_and_exercises_localized_models(
    database_path: Path, tmp_path: Path
) -> None:
    """Localized flags select localized packages and the exercise language."""
    release = _write_localized_release(tmp_path)
    with SdeDatabase.open(database_path) as database:
        database.sync(release)
    output = tmp_path / "generated"
    args = [
        "db",
        "models",
        "--db",
        str(database_path),
        "--to",
        str(output),
        "--format",
        "msgspec",
        "--exercise",
        "--exercise-language",
        "de",
    ]

    rejected = runner.invoke(app, args)
    assert rejected.exit_code != 0
    assert "--localized" in rejected.stderr
    assert not output.exists()

    result = runner.invoke(app, [*args, "--localized"])
    assert result.exit_code == 0, result.output
    data = json.loads(result.stdout)
    assert data["exercise_report"]["localized"] == "de"
    assert (output / "eve_sde_msgspec_localized" / "models.py").is_file()


def test_models_command_reports_collected_exercise_failures(
    database_path: Path, tmp_path: Path
) -> None:
    """A failed comparison preserves generated files/report and exits nonzero."""
    release = _write_release(tmp_path)
    with SdeDatabase.open(database_path) as database:
        database.sync(release)
    output = tmp_path / "generated"
    result = runner.invoke(
        app,
        [
            "db",
            "models",
            "--db",
            str(database_path),
            "--to",
            str(output),
            "--format",
            "dataclass",
            "--format",
            "msgspec",
            "--exercise",
        ],
    )
    assert result.exit_code == 1, result.output
    assert result.stdout == ""
    assert "2 failure(s)" in result.stderr
    assert "model-exercise.json" in result.stderr
    report = json.loads((output / "model-exercise.json").read_text(encoding="utf-8"))
    assert report["success"] is False
    assert sum(row["status"] == "passed" for row in report["trials"]) == 2
    assert (output / "eve_sde_dataclass" / "models.py").is_file()


@pytest.mark.parametrize(
    "arguments",
    [["--exercise-repeat", "2"], ["--exercise", "--exercise-repeat", "0"]],
)
def test_models_rejects_invalid_exercise_flags(
    database_path: Path, tmp_path: Path, arguments: list[str]
) -> None:
    """Exercise-only or invalid repeat settings fail before creating outputs."""
    output = tmp_path / "generated"
    result = runner.invoke(
        app,
        [
            "db",
            "models",
            "--db",
            str(database_path),
            "--to",
            str(output),
            "--format",
            "msgspec",
            *arguments,
        ],
    )
    assert result.exit_code != 0
    assert result.stdout == ""
    assert not output.exists()


def test_sync_uses_database_tenant_and_emits_only_json(
    database_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Sync builds a tenant client and reports progress on stderr."""
    tenants: list[str] = []
    progress_callbacks: list[Callable[[DownloadProgress], None] | None] = []

    class FakeClient:
        def __init__(self, *, tenant: str) -> None:
            tenants.append(tenant)
            self.tenant = tenant

        def __enter__(self) -> Self:
            return self

        def __exit__(self, *args: object) -> None:
            return None

    def sync(
        self: SdeDatabase,
        client: FakeClient,
        *,
        progress: Callable[[DownloadProgress], None] | None = None,
    ) -> ImportSummary:
        progress_callbacks.append(progress)
        if progress is not None:
            progress(DownloadProgress("types", "jsonl", 1, 2))
        return SUMMARY

    monkeypatch.setattr("pfmsoft.eve_sd.cli.storage.SdeClient", FakeClient)
    monkeypatch.setattr(SdeDatabase, "sync", sync)

    result = runner.invoke(app, ["db", "sync", "--db", str(database_path)])

    assert result.exit_code == 0, result.output
    assert tenants == ["test"]
    assert len(progress_callbacks) == 1
    assert progress_callbacks[0] is not None
    assert json.loads(result.stdout) == SUMMARY_JSON
    assert "[1/2] types (jsonl)" in result.stderr


def _write_release(
    root: Path,
    *,
    release_id: str = "r1",
    release_date: str = "2026-12-01T11:07:01Z",
) -> Path:
    """Write a complete release with integer- and string-keyed datasets."""
    build_number = int(release_id[1:])
    tables: dict[str, tuple[dict[str, object], list[dict[str, object]]]] = {
        "types": (
            {
                "type": "object",
                "x-sde-key": "id",
                "properties": {"id": {"type": "integer"}},
            },
            [
                {"id": 2, "name": "b" if release_id == "r1" else f"{release_id}-b"},
                {"id": 1, "name": "a" if release_id == "r1" else f"{release_id}-a"},
            ],
        ),
        "names": (
            {
                "type": "object",
                "x-sde-key": "name",
                "properties": {"name": {"type": "string"}},
            },
            [{"name": "587" if release_id == "r1" else f"{release_id}-587"}],
        ),
    }
    release_dir = root / release_id
    (release_dir / "data").mkdir(parents=True)
    (release_dir / "schemas").mkdir()
    manifest_tables: dict[str, object] = {}
    for name, (schema, records) in tables.items():
        manifest_tables[name] = {
            "version": f"{name}-{release_id}",
            "jsonl": {
                "url": f"https://example.test/{release_id}/{name}.jsonl",
                "recordSchemaUrl": (
                    f"https://example.test/{release_id}/{name}.schema.json"
                ),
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
        "release": release_id,
        "buildNumber": build_number,
        "releaseDate": release_date,
        "tables": manifest_tables,
    }
    (release_dir / f"{release_id}-manifest.json").write_text(
        json.dumps(manifest), encoding="utf-8"
    )
    return release_dir


@pytest.fixture
def populated_path(database_path: Path, tmp_path: Path) -> Path:
    """Return a test database containing one imported release."""
    with SdeDatabase.open(database_path) as database:
        database.sync(_write_release(tmp_path / "releases"))
    return database_path


@pytest.fixture
def history_path(database_path: Path, tmp_path: Path) -> Path:
    """Return a database with three retained releases and r3 current."""
    with SdeDatabase.open(database_path) as database:
        for release_id, release_date in (
            ("r1", "2026-12-01T11:07:01Z"),
            ("r2", "2026-12-02T11:06:48Z"),
            ("r3", "2026-12-03T11:06:48Z"),
        ):
            database.sync(
                _write_release(
                    tmp_path / "releases",
                    release_id=release_id,
                    release_date=release_date,
                )
            )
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


def test_record_commands_localize_json_and_show_language_choices(
    database_path: Path, tmp_path: Path
) -> None:
    """Database record commands expose localized values and enum choices."""
    release = _write_query_release(
        tmp_path / "release",
        release_id="r1",
        release_date="2026-12-01T11:07:01Z",
        tables={
            "types": ("types-v1", LOCALIZED_SCHEMA, LOCALIZED_RECORDS),
        },
    )
    with SdeDatabase.open(database_path) as database:
        database.sync(release)

    get = runner.invoke(
        app,
        [
            "db",
            "get",
            "--db",
            str(database_path),
            "--dataset",
            "types",
            "--key",
            "1",
            "--localized",
            LocalizedLanguage.DE.value,
        ],
    )
    records = runner.invoke(
        app,
        [
            "db",
            "records",
            "--db",
            str(database_path),
            "--dataset",
            "types",
            "--localized",
            "de",
            "--limit",
            "1",
        ],
    )
    help_result = runner.invoke(app, ["db", "get", "--help"])

    assert get.exit_code == records.exit_code == help_result.exit_code == 0
    assert json.loads(get.stdout)["title"] == "Titel"
    assert json.loads(records.stdout)[0][1]["title"] == "Titel"
    assert get.stderr == records.stderr == ""
    for language in ("de", "en", "es", "fr", "ja", "ko", "ru", "zh"):
        assert language in help_result.stdout


def test_record_command_rejects_unknown_localized_language(
    populated_path: Path,
) -> None:
    """CLI language choices reject case-mismatched values before querying."""
    result = runner.invoke(
        app,
        [
            "db",
            "get",
            "--db",
            str(populated_path),
            "--dataset",
            "types",
            "--key",
            "1",
            "--localized",
            "DE",
        ],
    )

    assert result.exit_code != 0
    assert result.stdout == ""
    assert "de" in result.output


def test_record_command_reports_localization_integrity_errors(
    database_path: Path, tmp_path: Path
) -> None:
    """Malformed localized values are errors on stderr, not JSON stdout."""
    release = _write_query_release(
        tmp_path / "release",
        release_id="r1",
        release_date="2026-12-01T11:07:01Z",
        tables={
            "types": (
                "types-v1",
                LOCALIZED_SCHEMA,
                [{"id": 1, "title": None}],
            ),
        },
    )
    with SdeDatabase.open(database_path) as database:
        database.sync(release)

    result = runner.invoke(
        app,
        [
            "db",
            "get",
            "--db",
            str(database_path),
            "--dataset",
            "types",
            "--key",
            "1",
            "--localized",
            "de",
        ],
    )

    assert result.exit_code == 1
    assert result.stdout == ""
    assert "release 'r1'" in result.stderr
    assert "$.title" in result.stderr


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


@pytest.mark.parametrize(
    ("command", "option"),
    [("get", "--key"), ("records", "--limit"), ("records", "--offset")],
)
def test_query_reports_oversized_integers(
    populated_path: Path, command: str, option: str
) -> None:
    """Out-of-range SQLite integers are reported as user errors."""
    result = runner.invoke(
        app,
        [
            "db",
            command,
            "--db",
            str(populated_path),
            "--dataset",
            "types",
            option,
            str(2**63),
        ],
    )

    assert result.exit_code == 1
    assert result.stdout == ""
    assert "Error:" in result.stderr
    assert "SQLite" in result.stderr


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
        target_release_id="r1",
        target_build_number=1,
        is_empty=True,
        datasets=(DatasetFreshness("types", "added", None, "v1"),),
    )

    class FakeClient:
        def __init__(self, *, tenant: str) -> None:
            tenants.append(tenant)

        def __enter__(self) -> Self:
            return self

        def __exit__(self, *args: object) -> None:
            return None

    monkeypatch.setattr("pfmsoft.eve_sd.cli.storage.SdeClient", FakeClient)
    monkeypatch.setattr(SdeDatabase, "freshness", lambda self, client: report)

    output = _invoke_json("freshness", "--db", str(database_path))

    assert tenants == ["test"]
    assert output == {
        "local_release_id": None,
        "local_build_number": None,
        "target_release_id": "r1",
        "target_build_number": 1,
        "is_empty": True,
        "datasets": [
            {
                "dataset": "types",
                "status": "added",
                "local_version": None,
                "target_version": "v1",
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
                "create",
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


@pytest.mark.parametrize("command", [["db"], ["db", "records"]])
def test_records_help_describes_record_pairs(command: list[str]) -> None:
    """Group and command help both explain the records output."""
    result = runner.invoke(
        app,
        [*command, "--help"],
        env={"COLUMNS": "160", "_TYPER_FORCE_DISABLE_TERMINAL": "1"},
    )

    assert result.exit_code == 0, result.output
    assert "ordered key and record pairs" in " ".join(result.stdout.split())


@pytest.mark.parametrize("backend", ["db", "store"])
def test_models_help_lists_supported_formats(backend: str) -> None:
    """Both model commands identify the accepted format values."""
    result = runner.invoke(
        app,
        [backend, "models", "--help"],
        env={"COLUMNS": "160", "_TYPER_FORCE_DISABLE_TERMINAL": "1"},
    )

    assert result.exit_code == 0, result.output
    for format_name in ("typeddict", "dataclass", "msgspec"):
        assert format_name in result.stdout


@pytest.mark.parametrize("backend", ["db", "store"])
def test_create_help_explains_required_source_choice(backend: str) -> None:
    """Create help states that exactly one source is required."""
    result = runner.invoke(
        app,
        [backend, "create", "--help"],
        env={"COLUMNS": "160", "_TYPER_FORCE_DISABLE_TERMINAL": "1"},
    )

    assert result.exit_code == 0, result.output
    assert "Choose exactly one source: --download or --from PATH." in " ".join(
        result.stdout.split()
    )


def test_store_rollback_help_describes_verification() -> None:
    """File-store rollback help describes verification and its failure effect."""
    result = runner.invoke(
        app,
        ["store", "rollback", "--help"],
        env={"COLUMNS": "160", "_TYPER_FORCE_DISABLE_TERMINAL": "1"},
    )

    assert result.exit_code == 0, result.output
    help_text = " ".join(result.stdout.split())
    assert (
        "reads the target manifest and all data and schema assets in full" in help_text
    )
    assert "verify their hashes and sizes" in help_text
    assert "Integrity failures leave the current release unchanged" in help_text


def test_rollback_activates_selected_earlier_release(history_path: Path) -> None:
    """Rollback activates an intact prior release and returns its result."""
    result = runner.invoke(
        app,
        ["db", "rollback", "--db", str(history_path), "--release", "r1"],
    )

    assert result.exit_code == 0, result.output
    assert json.loads(result.stdout) == {
        "previous_release_id": "r3",
        "current_release_id": "r1",
    }
    with SdeDatabase.open(history_path) as database:
        assert database.get_release().release_id == "r1"
        assert len(database.list_releases()) == 3


def test_rollback_reports_unknown_release(history_path: Path) -> None:
    """Rollback of an unretained release is reported as a nonzero error."""
    result = runner.invoke(
        app,
        ["db", "rollback", "--db", str(history_path), "--release", "missing"],
    )

    assert result.exit_code == 1
    assert result.stdout == ""
    assert "not retained" in result.stderr


def test_retain_previews_by_default_without_changing_database(
    history_path: Path,
) -> None:
    """The retention preview lists the inclusive window but leaves DB unchanged."""
    result = runner.invoke(
        app,
        [
            "db",
            "retain",
            "--db",
            str(history_path),
            "--current",
            "r2",
            "--oldest",
            "r1",
        ],
    )

    assert result.exit_code == 0, result.output
    assert json.loads(result.stdout) == {
        "dry_run": True,
        "previous_current_release_id": "r3",
        "current_release_id": "r2",
        "oldest_release_id": "r1",
        "retained_release_ids": ["r2", "r1"],
        "removed_release_ids": ["r3"],
        "dataset_content_count": 2,
        "schema_count": 0,
    }
    with SdeDatabase.open(history_path) as database:
        assert database.get_release().release_id == "r3"
        assert len(database.list_releases()) == 3


def test_retain_apply_sets_current_and_deletes_outside_range(
    history_path: Path,
) -> None:
    """--apply retains the inclusive range and makes --current active."""
    result = runner.invoke(
        app,
        [
            "db",
            "retain",
            "--db",
            str(history_path),
            "--current",
            "r2",
            "--oldest",
            "r2",
            "--apply",
        ],
    )

    assert result.exit_code == 0, result.output
    payload = json.loads(result.stdout)
    assert payload["dry_run"] is False
    assert payload["current_release_id"] == "r2"
    assert payload["retained_release_ids"] == ["r2"]
    assert payload["removed_release_ids"] == ["r3", "r1"]
    assert payload["dataset_content_count"] == 4
    with SdeDatabase.open(history_path) as database:
        assert database.get_release().release_id == "r2"
        assert [summary.release_id for summary in database.list_releases()] == ["r2"]


@pytest.mark.parametrize(
    ("name", "arguments"),
    [
        ("rollback", ["--db", "unused", "--release", "r1"]),
        (
            "retain",
            ["--db", "unused", "--current", "r2", "--oldest", "r1"],
        ),
    ],
)
def test_state_commands_offer_indent(name: str, arguments: list[str]) -> None:
    """State-changing commands expose the shared JSON indentation option."""
    result = runner.invoke(app, ["db", name, *arguments, "--help"])

    assert result.exit_code == 0, result.output
    assert "--indent" in result.stdout
