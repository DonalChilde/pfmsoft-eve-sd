"""Pytest configuration and fixtures for eve-argus tests."""

from pathlib import Path

import pytest


# ---------------------------------------------------------------------------------
# Add an option to mark slow tests, so that they don't run every time.
# ---------------------------------------------------------------------------------
def pytest_addoption(parser: pytest.Parser) -> None:
    """Add a command line option to run slow tests."""
    # https://docs.pytest.org/en/stable/example/simple.html#control-skipping-of-tests-according-to-command-line-option
    # conftest.py must be in the root test package.
    parser.addoption(
        "--runslow", action="store_true", default=False, help="run slow tests"
    )


def pytest_configure(config: pytest.Config) -> None:
    """Register the slow marker."""
    config.addinivalue_line("markers", "slow: mark test as slow to run")


def pytest_collection_modifyitems(
    config: pytest.Config, items: list[pytest.Item]
) -> None:
    """Skip slow tests unless --runslow is given."""
    if config.getoption("--runslow"):
        # --runslow given in cli: do not skip slow tests
        return
    skip_slow = pytest.mark.skip(reason="need --runslow option to run")
    for item in items:
        if "slow" in item.keywords:
            item.add_marker(skip_slow)


# ---------------------------------------------------------------------------------


@pytest.fixture(scope="session", name="test_output_dir")
def test_output_dir_(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """Make a temp directory for output data."""
    test_app_data_dir = tmp_path_factory.mktemp("eve-argus")
    return test_app_data_dir
