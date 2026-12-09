"""All application tests run under a synthetic per-user home, including global exports."""

import pytest


@pytest.fixture(autouse=True)
def isolate_personal_config(monkeypatch, tmp_path):
    home = tmp_path / "isolated user"
    home.mkdir()
    monkeypatch.setenv("HOME", str(home))
    monkeypatch.setenv("USERPROFILE", str(home))
    monkeypatch.setenv("APPDATA", str(home / "AppData/Roaming"))
    monkeypatch.setenv("LOCALAPPDATA", str(home / "AppData/Local"))
    for name in ("CODEX_HOME", "CLAUDE_CONFIG_DIR", "KIRO_HOME"):
        monkeypatch.delenv(name, raising=False)
