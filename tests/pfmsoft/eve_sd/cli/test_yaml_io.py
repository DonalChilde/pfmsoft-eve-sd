"""Tests for YAML input in development and export commands."""

import json
from pathlib import Path

import msgspec
import pytest
from typer.testing import CliRunner

from pfmsoft.eve_sd.cli.dev.generate_test_data import _load_mapping_file
from pfmsoft.eve_sd.cli.export.yaml_to_json import app
from pfmsoft.eve_sd.helpers.sde_metadata import SourceMedia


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
