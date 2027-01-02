"""Keep unit tests independent of developer credentials and shell settings."""

import os

import pytest

from app.config import Settings


@pytest.fixture(autouse=True)
def isolated_settings(
    request: pytest.FixtureRequest, monkeypatch: pytest.MonkeyPatch
) -> None:
    if request.node.get_closest_marker("integration"):
        # Tests using Settings() directly must never inherit a V1 endpoint.
        Settings().require_v2()
        return
    for name in list(os.environ):
        if name.lower() in Settings.model_fields or name.upper() == "V2_NEO4J_PASSWORD":
            monkeypatch.delenv(name)
    monkeypatch.setitem(Settings.model_config, "env_file", None)
