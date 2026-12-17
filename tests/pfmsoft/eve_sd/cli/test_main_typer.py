"""Tests for shared CLI initialization."""

from pathlib import Path
from unittest.mock import MagicMock, Mock

import pytest
import typer
from typer.testing import CliRunner

from pfmsoft.eve_sd.cli import main_typer
from pfmsoft.eve_sd.cli.main_typer import app
from pfmsoft.eve_sd.settings import SETTINGS_KEY, EveSDSettings


def test_root_callback_initializes_settings_and_logging_for_subcommands(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The root context exposes the initialized settings to nested commands."""
    settings = EveSDSettings(
        application_directory=tmp_path,
        sde_database_file=tmp_path / "sde_db.sqlite",
        logging_directory=tmp_path / "logs",
    )
    load = Mock(return_value=settings)
    initialize = Mock(return_value=settings)
    setup = Mock()
    monkeypatch.setattr("pfmsoft.eve_sd.cli.main_typer.get_settings", load)
    monkeypatch.setattr("pfmsoft.eve_sd.cli.main_typer.initialize_settings", initialize)
    monkeypatch.setattr("pfmsoft.eve_sd.cli.main_typer.setup_logging", setup)

    probe = typer.Typer(callback=main_typer.default_options)
    nested = typer.Typer()

    @nested.command()
    def check(ctx: typer.Context) -> None:
        assert ctx.find_root().obj[SETTINGS_KEY] is settings
        typer.echo("ok")

    probe.add_typer(nested, name="nested")
    result = CliRunner().invoke(probe, ["nested", "check"])

    assert result.exit_code == 0, result.output
    assert result.stdout.strip() == "ok"
    load.assert_called_once_with(application_directory=None)
    initialize.assert_called_once_with(settings)
    setup.assert_called_once_with(
        log_dir=settings.logging_directory, log_level=settings.log_level
    )


@pytest.mark.parametrize("arguments", [["--version"], ["--version", "remote"]])
def test_version_exits_without_initialization(
    monkeypatch: pytest.MonkeyPatch, arguments: list[str]
) -> None:
    """Print the version before settings, filesystem, or logging work."""
    load = Mock()
    initialize = Mock()
    setup = Mock()
    monkeypatch.setattr(main_typer, "get_settings", load)
    monkeypatch.setattr(main_typer, "initialize_settings", initialize)
    monkeypatch.setattr(main_typer, "setup_logging", setup)

    result = CliRunner().invoke(app, arguments)

    assert result.exit_code == 0
    assert result.stdout == f"{main_typer.__app_name__} {main_typer.__version__}\n"
    assert result.stderr == ""
    load.assert_not_called()
    initialize.assert_not_called()
    setup.assert_not_called()


def test_application_directory_option_is_resolved_before_initialization(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Pass the root option into settings inspection before initialization."""
    application_directory = tmp_path / "selected"
    settings = EveSDSettings(
        application_directory=application_directory,
        sde_database_file=application_directory / "sde_db.sqlite",
        logging_directory=application_directory / "logs",
    )
    load = Mock(return_value=settings)
    initialize = Mock(return_value=settings)
    setup = Mock()
    monkeypatch.setattr(main_typer, "get_settings", load)
    monkeypatch.setattr(main_typer, "initialize_settings", initialize)
    monkeypatch.setattr(main_typer, "setup_logging", setup)
    probe = typer.Typer(callback=main_typer.default_options)

    @probe.command()
    def check() -> None:
        typer.echo("ok")

    result = CliRunner().invoke(
        probe,
        ["--application-directory", str(application_directory), "check"],
    )

    assert result.exit_code == 0, result.output
    load.assert_called_once_with(application_directory=application_directory)
    initialize.assert_called_once_with(settings)
    setup.assert_called_once_with(
        log_dir=settings.logging_directory,
        log_level=settings.log_level,
    )


def test_initialization_failure_is_reported_on_stderr(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Settings failures stop execution and produce a diagnostic."""
    monkeypatch.setattr(
        "pfmsoft.eve_sd.cli.main_typer.get_settings",
        Mock(side_effect=OSError("cannot initialize settings")),
    )

    result = CliRunner().invoke(app, ["remote", "tenants"])

    assert result.exit_code != 0
    assert result.stdout == ""
    assert "cannot initialize settings" in result.stderr


def test_embedded_app_uses_host_context_without_initialization(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The reusable app inherits host settings without configuring logging."""
    from pfmsoft.eve_sd.cli import app as reusable_app

    settings = EveSDSettings(
        application_directory=tmp_path,
        sde_database_file=tmp_path / "sde_db.sqlite",
        logging_directory=tmp_path / "logs",
    )
    host_context = {SETTINGS_KEY: settings, "host": "preserved"}
    load = Mock(side_effect=AssertionError("embedded app loaded settings"))
    setup = Mock(side_effect=AssertionError("embedded app configured logging"))
    monkeypatch.setattr(main_typer, "get_settings", load)
    monkeypatch.setattr(main_typer, "setup_logging", setup)
    monkeypatch.setattr(
        reusable_app, "registered_commands", list(reusable_app.registered_commands)
    )

    @reusable_app.command(name="context-probe")
    def context_probe(ctx: typer.Context) -> None:
        assert ctx.obj is host_context
        assert ctx.obj[SETTINGS_KEY] is settings
        typer.echo(ctx.obj["host"])

    host = typer.Typer()

    @host.callback()
    def initialize_host(ctx: typer.Context) -> None:
        ctx.obj = host_context

    host.add_typer(reusable_app, name="eve-sd")
    result = CliRunner().invoke(host, ["eve-sd", "context-probe"])

    assert result.exit_code == 0, result.output
    assert result.stdout.strip() == "preserved"

    client = MagicMock()
    client.__enter__.return_value = client
    client.list_tenants.return_value = []
    monkeypatch.setattr(
        "pfmsoft.eve_sd.cli.remote.SdeClient", Mock(return_value=client)
    )
    result = CliRunner().invoke(host, ["eve-sd", "remote", "tenants"])

    assert result.exit_code == 0, result.output
    assert result.stdout.strip() == "[]"
    load.assert_not_called()
    setup.assert_not_called()


def test_embedded_database_app_uses_host_managed_path(tmp_path: Path) -> None:
    """An embedded database app resolves --db defaults from host settings."""
    from pfmsoft.eve_sd.cli.db import app as database_app

    settings = EveSDSettings(
        application_directory=tmp_path,
        sde_database_file=tmp_path / "managed.db",
        logging_directory=tmp_path / "logs",
    )
    host = typer.Typer()

    @host.callback()
    def initialize_host(ctx: typer.Context) -> None:
        ctx.obj = {SETTINGS_KEY: settings}

    host.add_typer(database_app, name="db")
    result = CliRunner().invoke(host, ["db", "init", "--tenant", "test"])

    assert result.exit_code == 0, result.output
    assert settings.sde_database_file.is_file()
