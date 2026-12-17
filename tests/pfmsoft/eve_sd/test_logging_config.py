"""Tests for standalone application logging configuration."""

from pathlib import Path
from typing import Any

import pytest

from pfmsoft.eve_sd import logging_config


@pytest.mark.parametrize("level", ["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"])
def test_setup_logging_uses_configured_root_level(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, level: str
) -> None:
    """Apply the validated threshold to the root logger."""
    captured_config: dict[str, Any] = {}

    def capture_dict_config(config: dict[str, Any]) -> None:
        captured_config.update(config)

    monkeypatch.setattr(
        logging_config.logging.config, "dictConfig", capture_dict_config
    )

    logging_config.setup_logging(
        log_dir=tmp_path / "logs",
        log_level=level,
    )

    assert captured_config["loggers"][""]["level"] == level
    assert captured_config["handlers"]["rot_file_info"]["level"] == "INFO"
    assert captured_config["handlers"]["rot_file_warn"]["level"] == "WARNING"
    assert captured_config["handlers"]["console"]["level"] == "CRITICAL"
