"""Tests for application defaults and runtime settings."""

from pfmsoft.eve_sd import __app_name__, __url__, __version__
from pfmsoft.eve_sd.settings import EVE_SD_HOST_IDENTITY, USER_AGENT


def test_user_agent_uses_application_host_identity() -> None:
    """Build the project User-Agent from its settings-owned identity."""
    assert EVE_SD_HOST_IDENTITY == {
        "product_name": __app_name__,
        "version": __version__,
        "contact": __url__,
    }
    assert USER_AGENT == f"{__app_name__}/{__version__} ({__url__})"
