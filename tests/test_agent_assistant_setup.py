import json
import pytest
from documenta_works.paths import resolve_paths
from documenta_works.wizard import run_setup


@pytest.mark.parametrize("assistant", ["codex", "claude-code", "claude-desktop"])
@pytest.mark.parametrize("managed", [False, True])
def test_setup_existing_ia_never_calls_kiro_or_model(assistant, managed, tmp_path, monkeypatch):
    from test_agent_sync_access import FakeDrive

    class Vault:
        def put(self, *a):
            pass

    paths = resolve_paths(tmp_path / "Usuário Teste", "linux")
    oauth = paths.config / "google-oauth-client.json" if managed else tmp_path / "app.json"
    oauth.parent.mkdir(parents=True, exist_ok=True)
    from test_agent_oauth import CONFIG

    oauth.write_text(json.dumps(CONFIG))
    monkeypatch.setattr(
        "documenta_works.preflight.inspect_environment",
        lambda **kw: {"assistant": assistant, "blockers": []},
    )
    monkeypatch.setattr("documenta_works.vault.SecureVault", Vault)
    monkeypatch.setattr(
        "documenta_works.oauth.authenticate",
        lambda *a, **kw: {"account_id": "account-a", "credential_ref": "fake"},
    )
    monkeypatch.setattr("documenta_works.oauth.load_credentials", lambda *a: object())
    monkeypatch.setattr("documenta_works.drive.DriveClient", lambda *a, **kw: FakeDrive())
    monkeypatch.setattr("documenta_works.doctor.probe_mcp", lambda **kw: {"ok": True})

    def forbidden(*args, **kw):
        pytest.fail("Existing AI must not trigger Kiro/model or provider login")

    monkeypatch.setattr("documenta_works.wizard.subprocess.run", forbidden)
    monkeypatch.setattr("documenta_works.profiles.validate_profile", forbidden)

    def answer(prompt):
        if "Caminho" in prompt:
            assert not managed, "Managed OAuth must not ask for a filename"
            return str(oauth)
        if "esperada" in prompt:
            return "example@example.test"
        if "Link ou" in prompt:
            return "root"
        return ""

    assert run_setup(answer, lambda _: None, paths, assistant=assistant) == 0
    config = json.loads((paths.config / "config.json").read_text())
    assert config["assistant"] == assistant and config["assistant_status"] == "prepared"
    assert not (paths.config / "workspace/.kiro").exists()


def test_invalid_choice_can_be_corrected(tmp_path, monkeypatch):
    monkeypatch.setattr(
        "documenta_works.assistants.detect_assistants",
        lambda: {"kiro": False, "codex": False, "claude-code": False},
    )
    seen = []

    def environment(**kw):
        seen.append(kw["assistant"])
        if kw["assistant"] == "codex":
            raise EOFError()  # stop after corrected choice
        return {"blockers": ["Opção inválida"]}

    monkeypatch.setattr("documenta_works.preflight.inspect_environment", environment)
    answers = iter(["", "typo", "", "codex"])

    def answer(_):
        try:
            return next(answers)
        except StopIteration:
            raise KeyboardInterrupt()

    assert run_setup(answer, lambda _: None, resolve_paths(tmp_path, "linux")) == 130
    assert seen == ["typo", "codex"]
