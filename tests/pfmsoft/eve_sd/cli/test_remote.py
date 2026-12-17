"""Tests for the rewrite-era remote CLI commands."""

import json
from pathlib import Path
from unittest.mock import MagicMock

import pytest
from httpx2 import Client, MockTransport, Request, Response
from typer.testing import CliRunner

from pfmsoft.eve_sd import DownloadProgress, RemoteError, SdeClient
from pfmsoft.eve_sd.cli.main_typer import app
from pfmsoft.eve_sd.settings import EveSDSettings

runner = CliRunner()


@pytest.fixture(autouse=True)
def isolate_cli_settings(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Prevent CLI initialization from changing real settings or logging."""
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


def test_remote_commands_use_client_and_emit_json(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Discovery output is JSON and the release command emits the full manifest."""
    manifest = {
        "release": "r1",
        "buildNumber": 1,
        "releaseDate": "2026-12-01T11:07:01Z",
        "tables": {},
        "extra": {"preserved": True},
    }
    requested: list[str] = []

    def handler(request: Request) -> Response:
        requested.append(request.url.path)
        match request.url.path:
            case "/":
                return Response(
                    200,
                    json={
                        "tenants": [
                            {"name": "test", "tenantUrl": "https://example.test/test/"}
                        ]
                    },
                )
            case "/test/":
                return Response(
                    200,
                    json={
                        "releases": [
                            {
                                "release": "r1",
                                "releaseUrl": "https://example.test/test/r1/",
                            }
                        ]
                    },
                )
            case "/test/r1/":
                return Response(200, json=manifest)
            case _:
                raise AssertionError(f"Unexpected URL: {request.url}")

    def client_factory(tenant: str = "tranquility") -> SdeClient:
        return SdeClient(
            tenant=tenant,
            client=Client(transport=MockTransport(handler)),
            service_root_url="https://example.test/",
        )

    monkeypatch.setattr("pfmsoft.eve_sd.cli.remote.SdeClient", client_factory)
    tenants = runner.invoke(app, ["remote", "tenants"])
    releases = runner.invoke(app, ["remote", "releases", "--tenant", "test"])
    release = runner.invoke(
        app, ["remote", "release", "--tenant", "test", "--release", "r1"]
    )

    assert tenants.exit_code == releases.exit_code == release.exit_code == 0
    assert json.loads(tenants.stdout) == [
        {"name": "test", "tenant_url": "https://example.test/test/"}
    ]
    assert json.loads(releases.stdout) == [
        {"release_id": "r1", "release_url": "https://example.test/test/r1/"}
    ]
    assert json.loads(release.stdout) == manifest
    assert tenants.stderr == releases.stderr == release.stderr == ""
    assert requested == ["/", "/test/", "/test/r1/"]


@pytest.mark.parametrize("quiet_option", [None, "--quiet", "-q"])
def test_download_reports_json_path_and_optional_stderr_progress(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, *, quiet_option: str | None
) -> None:
    """Download uses the requested release and sends progress only to stderr."""
    quiet = quiet_option is not None
    client = MagicMock(spec=SdeClient)
    client.__enter__.return_value = client

    def download(root: Path, *, release: str, progress: object) -> Path:
        assert root == tmp_path
        assert release == "r1"
        if quiet:
            assert progress is None
        else:
            assert callable(progress)
            progress(
                DownloadProgress(
                    dataset="types", asset_type="jsonl", completed=1, total=2
                )
            )
        return root / release

    client.download_release.side_effect = download
    factory = MagicMock(return_value=client)
    monkeypatch.setattr("pfmsoft.eve_sd.cli.download.SdeClient", factory)
    args = ["download", "--to", str(tmp_path), "--tenant", "test", "--release", "r1"]
    if quiet_option is not None:
        args.append(quiet_option)

    result = runner.invoke(app, args)

    assert result.exit_code == 0, result.output
    assert json.loads(result.stdout) == {"directory": str(tmp_path / "r1")}
    assert ("types" in result.stderr) is not quiet
    factory.assert_called_once_with(tenant="test")
    client.__exit__.assert_called_once()


def test_remote_error_is_nonzero_and_never_appears_in_stdout(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Service errors are reported as diagnostics without JSON-shaped success."""
    client = MagicMock(spec=SdeClient)
    client.__enter__.return_value = client
    client.list_releases.side_effect = RemoteError("service unavailable")
    monkeypatch.setattr(
        "pfmsoft.eve_sd.cli.remote.SdeClient", MagicMock(return_value=client)
    )

    result = runner.invoke(app, ["remote", "releases"])

    assert result.exit_code != 0
    assert result.stdout == ""
    assert "service unavailable" in result.stderr
    client.__exit__.assert_called_once()


def test_download_reports_existing_destination_even_when_quiet(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Quiet suppresses progress, not filesystem failure diagnostics."""
    client = MagicMock(spec=SdeClient)
    client.__enter__.return_value = client
    client.download_release.side_effect = FileExistsError("destination exists")
    monkeypatch.setattr(
        "pfmsoft.eve_sd.cli.download.SdeClient", MagicMock(return_value=client)
    )

    result = runner.invoke(app, ["download", "--to", str(tmp_path), "--quiet"])

    assert result.exit_code != 0
    assert result.stdout == ""
    assert "destination exists" in result.stderr
    client.download_release.assert_called_once_with(
        tmp_path, release="latest", progress=None
    )


def test_remote_and_download_use_configured_default_tenant(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Omitted tenant options use the standalone host settings."""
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
    client = MagicMock(spec=SdeClient)
    client.__enter__.return_value = client
    client.list_releases.return_value = []
    client.download_release.return_value = tmp_path / "release"
    factory = MagicMock(return_value=client)
    monkeypatch.setattr("pfmsoft.eve_sd.cli.remote.SdeClient", factory)
    monkeypatch.setattr("pfmsoft.eve_sd.cli.download.SdeClient", factory)

    releases = runner.invoke(app, ["remote", "releases"])
    download = runner.invoke(app, ["download", "--to", str(tmp_path), "--quiet"])

    assert releases.exit_code == download.exit_code == 0
    assert factory.call_args_list == [
        ((), {"tenant": "configured"}),
        ((), {"tenant": "configured"}),
    ]
