import json
from datetime import datetime, timedelta, timezone

import pytest

from documenta_works.browser_setup import SetupController
from documenta_works.paths import resolve_paths
from documenta_works.request_audit import RequestJournal


def test_ui_failure_records_action_and_safe_category(tmp_path):
    paths = resolve_paths(tmp_path, "linux")
    controller = SetupController(paths)

    def fail():
        raise TimeoutError("SECRET customer@example.invalid https://secret.invalid")

    assert controller.start(fail, action_name="connect")
    controller.worker.join(5)
    records = list((paths.logs / "requests").glob("*/*.json"))
    assert len(records) == 1
    raw = records[0].read_text()
    record = json.loads(raw)
    assert record["diagnostic"] == {"action": "connect", "errorCode": "timeout"}
    assert record["requestId"] in controller.message
    assert "SECRET" not in raw + controller.message
    assert "example.invalid" not in raw + controller.message
    assert "secret.invalid" not in raw + controller.message


def test_diagnostic_records_are_retained_only_thirty_days(tmp_path):
    journal = RequestJournal(tmp_path / "requests")
    ticket = journal.begin("configure", "setup-ui")
    journal.finish(ticket, "failed", diagnostic={"action": "sync", "errorCode": "unexpected"})
    assert journal.prune(datetime.now(timezone.utc) + timedelta(days=31))["deleted"] == 1


@pytest.mark.parametrize("diagnostic", [
    {"action": "connect", "errorCode": "secret"},
    {"action": "secret", "errorCode": "unexpected"},
    {"action": "connect", "errorCode": "unexpected", "message": "secret"},
    {"action": "connect", "errorCode": "oauth", "oauthPhase": "secret"},
    {"action": "sync", "errorCode": "oauth", "oauthPhase": "token_exchange"},
])
def test_journal_rejects_uncontrolled_diagnostic_fields(tmp_path, diagnostic):
    journal = RequestJournal(tmp_path / "requests")
    ticket = journal.begin("configure", "setup-ui")
    with pytest.raises(ValueError):
        journal.finish(ticket, "failed", diagnostic=diagnostic)
    assert "secret" not in ticket["path"].read_text()


@pytest.mark.parametrize("exception_name,category", [("vault", "vault"), ("oauth", "oauth")])
def test_known_connection_errors_are_classified_without_provider_text(tmp_path, exception_name, category):
    from documenta_works.oauth import AuthError
    from documenta_works.vault import VaultError

    controller = SetupController(resolve_paths(tmp_path, "linux"))
    error_type = VaultError if exception_name == "vault" else AuthError

    def fail():
        raise error_type("SECRET_TOKEN https://secret.invalid customer@example.invalid")

    controller.start(fail, action_name="connect")
    controller.worker.join(5)
    record = json.loads(next((controller.paths.logs / "requests").glob("*/*.json")).read_text())
    assert record["diagnostic"]["errorCode"] == category
    assert record["requestId"] in controller.message
    assert "SECRET_TOKEN" not in json.dumps(record) + controller.message
    assert "secret.invalid" not in json.dumps(record) + controller.message


def test_connection_failure_records_oauth_phase_without_exception_text(tmp_path):
    from documenta_works.oauth import AuthError, OAuthPhase

    controller = SetupController(resolve_paths(tmp_path, "linux"))

    def fail():
        raise AuthError("SECRET_SENTINEL", phase=OAuthPhase.TOKEN_EXCHANGE)

    assert controller.start(fail, action_name="connect")
    controller.worker.join(5)
    record = json.loads(next((controller.paths.logs / "requests").glob("*/*.json")).read_text())
    assert record["diagnostic"] == {
        "action": "connect", "errorCode": "oauth", "oauthPhase": "token_exchange",
    }
    assert "token_exchange" in controller.message
    assert "SECRET_SENTINEL" not in json.dumps(record) + controller.message


def test_diagnose_preserves_checks_when_connector_probe_raises(tmp_path, monkeypatch):
    controller = SetupController(resolve_paths(tmp_path, "linux"))
    monkeypatch.setattr("documenta_works.preflight.inspect_environment", lambda **kw: {"blockers": []})
    monkeypatch.setattr("documenta_works.global_integration.global_status", lambda *a: {"configured": True})
    monkeypatch.setattr("documenta_works.global_integration.registered_mcp", lambda *a: {"command": "synthetic", "args": []})

    def fail(**kwargs):
        raise RuntimeError("SECRET")

    monkeypatch.setattr("documenta_works.doctor.probe_mcp", fail)
    controller.diagnose("codex")
    checks = {c["label"]: c for c in controller.diagnostic_checks}
    assert checks["Aplicativo de IA"]["ok"] is True
    assert checks["Conector local"]["ok"] is False
    assert "Cofre seguro" in checks
    assert "SECRET" not in json.dumps(checks)


def test_diagnose_and_doctor_survive_missing_anyio_runtime(tmp_path, monkeypatch):
    import sys
    from documenta_works.doctor import probe_mcp, run_doctor

    paths = resolve_paths(tmp_path, "linux")
    controller = SetupController(paths)
    monkeypatch.setitem(sys.modules, "anyio", None)
    monkeypatch.setattr("documenta_works.preflight.missing_runtime_modules", lambda: ["anyio"])
    monkeypatch.setattr("documenta_works.preflight.inspect_environment", lambda **kw: {"blockers": []})
    monkeypatch.setattr("documenta_works.global_integration.global_status", lambda *a: {"configured": True})
    monkeypatch.setattr(
        "documenta_works.global_integration.registered_mcp",
        lambda *a: {"command": sys.executable, "args": []},
    )
    assert controller.start(lambda: controller.diagnose("codex"), preserve_ready=True, action_name="diagnose")
    controller.worker.join(5)
    assert controller.error is False
    checks = {c["label"]: c for c in controller.diagnostic_checks}
    assert checks["Dependências do runtime"]["ok"] is False
    assert "anyio" in checks["Dependências do runtime"]["message"]
    assert checks["Aplicativo de IA"]["ok"] is True
    assert checks["Agente e MCP globais"]["ok"] is True
    assert checks["Conector local"]["ok"] is False
    assert "anyio/mcp" in checks["Conector local"]["message"]
    assert "Cofre seguro" in checks

    probe = probe_mcp()
    assert probe["ok"] is False and "anyio/mcp" in probe["message"]

    doctor_report = run_doctor(paths)
    doctor_checks = {c["name"]: c for c in doctor_report["checks"]}
    assert doctor_checks["runtime_python"]["ok"] is False
    assert "backend_cofre" in doctor_checks


def test_wsl_vault_classification_is_specific_and_sanitized(tmp_path, monkeypatch):
    from documenta_works.vault import VAULT_HELP, VaultError, _classify_unavailable

    monkeypatch.setattr("sys.platform", "linux")
    monkeypatch.delenv("DBUS_SESSION_BUS_ADDRESS", raising=False)
    assert _classify_unavailable() == "no_dbus"

    monkeypatch.setenv("DBUS_SESSION_BUS_ADDRESS", "unix:path=/run/user/1000/bus")
    controller = SetupController(resolve_paths(tmp_path, "linux"))

    def fail():
        raise VaultError("SECRET_DBUS_SOCKET", code="secretservice_daemon_missing")

    controller.start(fail, action_name="connect")
    controller.worker.join(5)
    assert VAULT_HELP["secretservice_daemon_missing"] in controller.message
    assert "SECRET_DBUS_SOCKET" not in controller.message


def test_incomplete_runtime_warns_on_open_and_blocks_repair_before_mutation(tmp_path, monkeypatch):
    monkeypatch.setattr("documenta_works.preflight.missing_runtime_modules", lambda: ["anyio", "mcp"])
    paths = resolve_paths(tmp_path, "linux")
    controller = SetupController(paths)
    assert controller.error is True
    assert "anyio, mcp" in controller.message

    assert controller.start(lambda: controller.repair_integration("codex"), action_name="repair")
    controller.worker.join(5)
    assert controller.error is True
    assert "anyio, mcp" in controller.message
    assert not (paths.home / ".codex/config.toml").exists()


def test_repair_blocks_when_mcp_probe_fails_even_if_imports_exist(tmp_path, monkeypatch):
    paths = resolve_paths(tmp_path, "linux")
    controller = SetupController(paths)
    monkeypatch.setattr("documenta_works.preflight.missing_runtime_modules", lambda: [])
    monkeypatch.setattr("documenta_works.preflight.inspect_environment", lambda **kw: {"blockers": []})
    monkeypatch.setattr(
        "documenta_works.doctor.probe_mcp",
        lambda **kw: {"ok": False, "message": "MCP indisponível ou inesperado. Repare a instalação; chat bloqueado."},
    )
    assert controller.start(lambda: controller.repair_integration("codex"), action_name="repair")
    controller.worker.join(5)
    assert controller.error is True
    assert "MCP indisponível" in controller.message
    assert not (paths.home / ".codex/config.toml").exists()


def test_vault_probe_uses_unique_ref_cleans_up_in_finally_and_distinguishes_errors(monkeypatch):
    import documenta_works.vault as vault_mod
    from documenta_works.vault import diagnose_vault

    class ProbeBackend:
        def __init__(self, fail_mode=None):
            self.fail_mode = fail_mode
            self.entries = {}
            self.seen_refs = []
            self.deleted_refs = []

        def set_password(self, service, ref, value):
            self.seen_refs.append(ref)
            if self.fail_mode == "locked":
                raise RuntimeError("Collection is locked by session")
            if self.fail_mode == "write_io":
                raise RuntimeError("Disk I/O error")
            self.entries[service, ref] = value

        def get_password(self, service, ref):
            if self.fail_mode == "read_corrupt":
                return "e30="  # valid base64 for b"{}", mismatches sentinel
            return self.entries.get((service, ref))

        def delete_password(self, service, ref):
            self.deleted_refs.append(ref)
            self.entries.pop((service, ref), None)

    monkeypatch.setattr(vault_mod, "_secure_backend_types", lambda: (ProbeBackend,))

    ok_backend = ProbeBackend()
    monkeypatch.setattr("keyring.get_keyring", lambda: ok_backend)
    first = diagnose_vault(probe=True)
    second = diagnose_vault(probe=True)
    assert first["ok"] is True and first["code"] == "ok"
    assert second["ok"] is True and second["code"] == "ok"
    assert len(ok_backend.seen_refs) == 2
    assert ok_backend.seen_refs[0] != ok_backend.seen_refs[1]
    assert ok_backend.entries == {}

    corrupt_backend = ProbeBackend(fail_mode="read_corrupt")
    monkeypatch.setattr("keyring.get_keyring", lambda: corrupt_backend)
    corrupt_result = diagnose_vault(probe=True)
    assert corrupt_result["ok"] is False
    assert corrupt_result["code"] == "probe_failed"
    assert corrupt_backend.entries == {}
    assert corrupt_backend.deleted_refs == corrupt_backend.seen_refs

    io_backend = ProbeBackend(fail_mode="write_io")
    monkeypatch.setattr("keyring.get_keyring", lambda: io_backend)
    io_result = diagnose_vault(probe=True)
    assert io_result["ok"] is False
    assert io_result["code"] == "probe_failed"

    locked_backend = ProbeBackend(fail_mode="locked")
    monkeypatch.setattr("keyring.get_keyring", lambda: locked_backend)
    locked_result = diagnose_vault(probe=True)
    assert locked_result["ok"] is False
    assert locked_result["code"] == "locked"
