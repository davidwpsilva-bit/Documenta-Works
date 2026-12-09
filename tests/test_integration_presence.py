import json
import sys

from documenta_works.paths import resolve_paths


def test_setup_web_accepts_resume_from_installer(monkeypatch):
    from documenta_works.cli import main

    called = []
    monkeypatch.setattr(
        "documenta_works.browser_setup.main", lambda args: called.append(args) or 130
    )
    assert main(["setup-web", "--resume", "--no-browser"]) == 130
    assert called == [["--no-browser", "--resume"]]


def test_indicator_reports_absent_without_treating_file_as_host_connection(tmp_path):
    from documenta_works.global_integration import integration_presence

    paths = resolve_paths(tmp_path, "linux")
    status = integration_presence("codex", paths, env={})
    assert not status["installed"]
    assert status["localMcpStatus"] == "not_tested"
    assert status["hostSessionVerified"] is False
    assert status["verifyCommand"] == "codex mcp list"


def test_indicator_tracks_local_probe_and_invalidates_removed_registration(tmp_path):
    from documenta_works.global_integration import (
        integration_presence,
        install_global,
        registered_mcp,
    )

    paths = resolve_paths(tmp_path, "linux")
    install_global("codex", paths, python=sys.executable, env={})
    probe = dict(entry=registered_mcp("codex", paths, env={}), ok=True, checkedAt=123)
    status = integration_presence("codex", paths, probe=probe, env={})
    assert status["installed"] and status["agentFileVerified"]
    assert status["localMcpStatus"] == "ok" and status["localMcpCheckedAt"] == 123
    assert not status["hostSessionVerified"]
    assert "entry" not in status
    (paths.home / ".codex/config.toml").write_text('model="personal"\n')
    status = integration_presence("codex", paths, probe=probe, env={})
    assert not status["installed"] and status["localMcpStatus"] == "not_tested"


def test_presence_never_exposes_surrounding_config(tmp_path):
    from documenta_works.global_integration import install_global, integration_presence

    paths = resolve_paths(tmp_path, "linux")
    config = paths.home / ".claude.json"
    config.parent.mkdir(parents=True, exist_ok=True)
    config.write_text(json.dumps({"secret": "PRIVATE_SENTINEL"}))
    install_global("claude-code", paths, env={})
    assert "PRIVATE_SENTINEL" not in json.dumps(integration_presence("claude-code", paths, env={}))


def test_failed_probe_does_not_keep_previous_success(tmp_path, monkeypatch):
    from documenta_works.browser_setup import SetupController

    controller = SetupController(resolve_paths(tmp_path, "linux"))
    entry = {"command": sys.executable, "args": []}
    controller.remember_mcp_probe("codex", entry, {"ok": True})
    monkeypatch.setattr(
        "documenta_works.global_integration.global_status", lambda *a: {"configured": True}
    )
    monkeypatch.setattr("documenta_works.global_integration.registered_mcp", lambda *a: entry)

    def fail(**kw):
        raise RuntimeError("PRIVATE_SENTINEL")

    monkeypatch.setattr("documenta_works.doctor.probe_mcp", fail)
    controller.diagnose("codex")
    assert not controller.integration_probes["codex"]["ok"]
    assert "PRIVATE_SENTINEL" not in json.dumps(controller.status())
