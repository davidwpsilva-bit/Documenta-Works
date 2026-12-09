from pathlib import Path
from documenta_works.wizard import run_steps
from documenta_works.cli import main
from documenta_works.doctor import probe_mcp


def test_wizard_back_retry_cancel():
    calls = []
    answers = iter(["", "v", "", "", "c"])
    steps = [
        ("um", lambda: calls.append(1)),
        ("dois", lambda: calls.append(2)),
        ("três", lambda: calls.append(3)),
    ]
    assert run_steps(steps, lambda _: next(answers), lambda _: None) == 130
    assert calls == [1, 1, 2]


def test_wizard_does_not_advance_failed_step():
    calls = []

    def broken():
        calls.append(1)
        raise RuntimeError("SECRET_SENTINEL")

    answers = iter(["", "c"])
    messages = []
    assert run_steps([("etapa", broken)], lambda _: next(answers), messages.append) == 130
    assert calls == [1] and "SECRET_SENTINEL" not in str(messages)


def test_doctor_missing_config_no_mutation(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("HOME", str(tmp_path))
    assert main(["doctor"]) == 1
    assert not (tmp_path / ".config").exists()
    assert "setup" in capsys.readouterr().out


def test_chat_does_not_start_default_when_unconfigured(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("HOME", str(tmp_path))
    assert main(["chat"]) == 1
    assert "não iniciado" in capsys.readouterr().out.lower()


def test_missing_mcp_runtime_reported():
    assert not probe_mcp(Path("/nonexistent/python"))["ok"]


def test_update_requires_signed_input(capsys):
    assert main(["update"]) == 1
    assert "assinad" in capsys.readouterr().out.lower()
