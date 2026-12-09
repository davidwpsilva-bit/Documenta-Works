import json
from types import SimpleNamespace
import pytest
from documenta_works.paths import resolve_paths, atomic_json, context_key
from documenta_works.browser_setup import SetupController


def saved(tmp_path):
    paths = resolve_paths(tmp_path / "Pessoa á", "linux")
    context = {
        "schemaVersion": 1,
        "account_id": "a",
        "root_id": "r",
        "credential_ref": "PRIVATE_REF",
        "assistant": "codex",
        "assistant_mode": "cli",
        "integration_scope": "user",
    }
    atomic_json(paths.config / "config.json", context)
    inventory = paths.data / "contexts" / context_key("a", "r") / "inventory_latest.json"
    atomic_json(
        inventory,
        {
            "schemaVersion": 1,
            "collectedAt": "2026-11-10T10:00:00Z",
            "complete": True,
            "files": [{"name": "PRIVATE_FILE"}],
        },
    )
    return paths, inventory


def test_reopening_loads_only_saved_state_without_google(tmp_path, monkeypatch):
    paths, inventory = saved(tmp_path)

    def forbidden(*args, **kwargs):
        pytest.fail("Reopening must not login, sync or call Google")

    monkeypatch.setattr("documenta_works.config.load_service", forbidden)
    monkeypatch.setattr("documenta_works.oauth.authenticate", forbidden)
    monkeypatch.setattr("documenta_works.sync.sync_inventory", forbidden)
    first = SetupController(paths, resume=True)
    second = SetupController(paths, resume=True)
    assert second.status()["lastCollection"]["collectedAt"] == "2026-11-10T10:00:00Z"
    assert second.status()["setupDefaults"]["assistant"] == "codex"
    assert not second.status()["agentContextProvided"]
    assert second.api is None and not second.busy
    assert "PRIVATE" not in json.dumps(second.status())
    assert first.status()["lastCollection"] == second.status()["lastCollection"]


def test_continue_reuses_vault_and_inventory_without_sync(tmp_path, monkeypatch):
    from documenta_works.global_integration import install_global

    paths, inventory = saved(tmp_path)
    install_global("codex", paths, env={})
    before = inventory.read_bytes()
    monkeypatch.setattr(
        "documenta_works.config.load_service",
        lambda *args: SimpleNamespace(
            api=object(),
            status=lambda: {
                "status": "ok",
                "collectedAt": "2026-11-10T10:00:00Z",
                "complete": True,
            },
        ),
    )
    monkeypatch.setattr("documenta_works.vault.SecureVault", lambda: object())
    monkeypatch.setattr("documenta_works.doctor.probe_mcp", lambda **kw: {"ok": True})

    def forbidden(*a, **kw):
        pytest.fail("Continue cannot reinstall/login/rescan")

    monkeypatch.setattr("documenta_works.oauth.authenticate", forbidden)
    monkeypatch.setattr("documenta_works.sync.sync_inventory", forbidden)
    controller = SetupController(paths, resume=True)
    controller.restore()
    assert controller.ready and controller.reuse_root
    assert inventory.read_bytes() == before
    assert controller.status()["lastCollection"]["accessChecked"] is True


def test_revoked_access_clears_ready_state(tmp_path, monkeypatch):
    paths, inventory = saved(tmp_path)
    monkeypatch.setattr(
        "documenta_works.config.load_service",
        lambda *a: SimpleNamespace(status=lambda: {"status": "access_unverified"}),
    )
    controller = SetupController(paths, resume=True)
    controller.api, controller.ready = object(), True
    with pytest.raises(Exception):
        controller.restore()
    assert controller.api is None and not controller.ready


def test_open_cli_selects_resume_without_reinstall(monkeypatch):
    from documenta_works.cli import main

    calls = []
    monkeypatch.setattr(
        "documenta_works.browser_setup.main", lambda args: calls.append(args) or 130
    )
    assert main(["open", "--no-browser"]) == 130
    assert calls == [["--resume", "--chat", "--no-browser"]]


def test_owned_agent_uses_lf_on_windows(tmp_path, monkeypatch):
    import os
    import hashlib
    from documenta_works.assistants import write_owned_text
    original = os.fdopen
    def windows_fdopen(fd, mode, **kwargs):
        kwargs.setdefault("newline", "\r\n")
        return original(fd, mode, **kwargs)
    monkeypatch.setattr(os, "fdopen", windows_fdopen)
    path = tmp_path / "agent.md"
    text = "Agente\nConfiguração\n"
    write_owned_text(path, text)
    assert path.read_bytes() == text.encode("utf-8")
    receipt = json.loads(path.with_suffix(".owned").read_text(encoding="utf-8"))
    assert receipt["sha256"] == hashlib.sha256(text.encode("utf-8")).hexdigest()
