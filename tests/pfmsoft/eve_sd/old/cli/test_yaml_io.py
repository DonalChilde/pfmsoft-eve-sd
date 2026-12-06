"""Tests for YAML input in development and export commands."""

import json
from datetime import date
from pathlib import Path

import msgspec
import pytest
from typer.testing import CliRunner

from pfmsoft.eve_sd.old.cli.db.browse import app as browse_app
from pfmsoft.eve_sd.old.cli.db.create import app as create_app
from pfmsoft.eve_sd.old.cli.dev.generate_test_data import (
    _generate_yaml_test_data,
    _load_mapping_file,
)
from pfmsoft.eve_sd.old.cli.export.yaml_to_json import app
from pfmsoft.eve_sd.old.helpers.sde_metadata import SourceMedia
from pfmsoft.eve_sd.old.helpers.serialization import encode_yaml


def test_yaml_encoding_warns_about_nested_lossy_values(
    capsys: pytest.CaptureFixture[str],
) -> None:
    """Warnings identify lossy types without contaminating encoded YAML."""
    data = {"nested": [{b"key": b"value"}, {1, 2}, (3,)]}
    encoded = encode_yaml(data, context="test output")
    warning = capsys.readouterr().err
    assert "test output" in warning
    assert "bytes" in warning and "set" in warning and "tuple" in warning
    assert msgspec.yaml.decode(encoded) == {
        "nested": [{"a2V5": "dmFsdWU="}, [1, 2], [3]]
    }


def test_yaml_encoding_preserves_regular_values_without_warning(
    capsys: pytest.CaptureFixture[str],
) -> None:
    """Ordinary YAML records and dates round-trip without warnings."""
    data = {1: {"name": "café", "date": date(2020, 1, 1), "list": [True, None]}}
    assert msgspec.yaml.decode(encode_yaml(data, context="test output")) == data
    assert capsys.readouterr().err == ""


def test_browse_warns_on_binary_record(tmp_path: Path) -> None:
    """Browsing emits the warning on stderr and valid YAML on stdout."""
    source = tmp_path / "source"
    source.mkdir()
    (source / "_sde.yaml").write_text(
        "sde:\n  buildNumber: 1\n  releaseDate: '2025-01-01'\n",
        encoding="utf-8",
    )
    (source / "sample.yaml").write_text("1:\n  data: !!binary YWJj\n", encoding="utf-8")
    target = tmp_path / "target"
    result = CliRunner().invoke(
        create_app,
        ["--from", str(source), "--to", str(target), "--file-name", "test.db"],
    )
    assert result.exit_code == 0, (result.output, result.exception)
    result = CliRunner().invoke(
        browse_app,
        ["--from", str(target / "test.db"), "--dataset", "sample", "--quiet"],
    )
    assert result.exit_code == 0, (result.output, result.exception)
    assert "bytes" in result.stderr and "sample" in result.stderr
    assert msgspec.yaml.decode(result.stdout) == {1: {"data": "YWJj"}}


def test_yaml_fixture_warns_with_output_path(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Fixture output identifies the destination when it changes YAML types."""
    source = tmp_path / "source"
    source.mkdir()
    (source / "sample.yaml").write_text(
        "1:\n  data: !!binary YWJj\n  tags: !!set {alpha: null}\n",
        encoding="utf-8",
    )
    target = tmp_path / "output"
    assert _generate_yaml_test_data(source, target, 3, False, SourceMedia.YAML) == 1
    path = target / "yaml" / "sample.yaml"
    warning = capsys.readouterr().err
    assert str(path) in warning
    assert "bytes" in warning and "set" in warning
    assert msgspec.yaml.decode(path.read_bytes()) == {
        1: {"data": "YWJj", "tags": ["alpha"]}
    }


def test_fixture_loader_rejects_unsafe_yaml(tmp_path: Path) -> None:
    """Fixture generation rejects Python object tags."""
    path = tmp_path / "unsafe.yaml"
    path.write_text("x: !!python/object/apply:os.system ['echo no']", encoding="utf-8")
    with pytest.raises(msgspec.DecodeError):
        _load_mapping_file(path, SourceMedia.YAML)


def test_yaml_export_preserves_json_key_conversion(tmp_path: Path) -> None:
    """YAML export converts nested integer keys to JSON strings."""
    source = tmp_path / "source"
    source.mkdir()
    (source / "sample.yaml").write_text("1:\n  nested: {2: café}\n", encoding="utf-8")
    target = tmp_path / "output"
    result = CliRunner().invoke(app, ["--from", str(source), "--to", str(target)])
    assert result.exit_code == 0, result.output
    content = (target / "sample.json").read_text(encoding="utf-8")
    assert json.loads(content) == {"1": {"nested": {"2": "café"}}}
    assert content.endswith("\n")


def test_yaml_export_reports_malformed_input(tmp_path: Path) -> None:
    """YAML export exits with a readable error on malformed input."""
    source = tmp_path / "source"
    source.mkdir()
    (source / "broken.yaml").write_text("bad: [unterminated", encoding="utf-8")
    target = tmp_path / "output"
    result = CliRunner().invoke(app, ["--from", str(source), "--to", str(target)])
    assert result.exit_code != 0
    assert "Failed to read YAML file broken.yaml" in result.output
    assert not (target / "broken.json").exists()
