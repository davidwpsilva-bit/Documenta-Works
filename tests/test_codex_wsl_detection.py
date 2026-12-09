import subprocess
import pytest
from documenta_works.preflight import inspect_environment


def test_failed_native_codex_still_checks_desktop(monkeypatch):
    monkeypatch.setattr(
        "documenta_works.assistants.codex_desktop", lambda: {"version": "26.11.1.0"}
    )
    report = inspect_environment(
        platform="windows",
        machine="amd64",
        assistant="codex",
        which=lambda _: "codex",
        runner=lambda args, **kw: subprocess.CompletedProcess(args, 1, "", "PRIVATE_SENTINEL"),
    )
    assert not report["blockers"]
    assert report["assistant_mode"] == "desktop"
    assert "PRIVATE_SENTINEL" not in str(report)


def test_wsl_only_report_does_not_approve_windows_mcp(monkeypatch):
    monkeypatch.setattr("documenta_works.assistants.codex_desktop", lambda: None)

    def run(args, **kwargs):
        if "--list" in args:
            return subprocess.CompletedProcess(args, 0, "Ubuntu\n".encode("utf-16-le"), b"")
        if "--distribution" in args:
            return subprocess.CompletedProcess(args, 0, b"codex-cli 0.167.0\n", b"")
        return subprocess.CompletedProcess(args, 1, b"", b"PRIVATE_SENTINEL")

    report = inspect_environment(
        platform="windows", machine="amd64", assistant="codex", which=lambda name: name, runner=run
    )
    assert report["blockers"]
    assert "WSL" in " ".join(report["blockers"])
    assert "Ubuntu" in " ".join(report["blockers"])
    assert report["diagnostics"]["wsl"]["installations"][0]["version"] == "0.167.0"
    assert "PRIVATE_SENTINEL" not in str(report)


def test_wsl_list_failure_is_sanitized():
    from documenta_works.wsl_probe import probe_codex

    def run(args, **kwargs):
        raise subprocess.TimeoutExpired(args, 5, stderr=b"PRIVATE_SENTINEL")

    result = probe_codex(runner=run, which=lambda _: "wsl.exe")
    assert result["status"] == "unverified"
    assert not result["installations"]
    assert "PRIVATE_SENTINEL" not in str(result)


def test_native_success_does_not_start_wsl(monkeypatch):
    def forbidden(*args, **kwargs):
        pytest.fail("Must not start WSL when native works")

    monkeypatch.setattr("documenta_works.assistants.codex_desktop", forbidden)

    def run(args, **kwargs):
        assert "--list" not in args
        return subprocess.CompletedProcess(args, 0, "codex-cli 0.167.0", "")

    report = inspect_environment(
        platform="windows", machine="amd64", assistant="codex", which=lambda _: "codex", runner=run
    )
    assert not report["blockers"]


def test_wsl_probe_is_bounded_and_uses_fixed_script():
    from documenta_works.wsl_probe import probe_codex

    calls = []

    def run(args, **kw):
        calls.append((args, kw))
        if "--list" in args:
            return subprocess.CompletedProcess(
                args, 0, ("\n".join(["Distro " + str(i) for i in range(7)])).encode(), b""
            )
        return subprocess.CompletedProcess(args, 0, b"codex-cli 0.167.0", b"")

    result = probe_codex(runner=run, which=lambda _: "wsl.exe")
    assert result["truncated"] and len(result["installations"]) == 4
    assert len(calls) == 5
    for args, kwargs in calls:
        assert kwargs["timeout"] <= 5
        assert not kwargs.get("shell")
        assert not any(flag in args for flag in ["--install", "--shutdown", "--unregister"])


def test_native_invalid_version_is_not_accepted(monkeypatch):
    monkeypatch.setattr("documenta_works.assistants.codex_desktop", lambda: None)
    report = inspect_environment(
        platform="linux",
        machine="amd64",
        assistant="codex",
        which=lambda _: "codex",
        runner=lambda args, **kw: subprocess.CompletedProcess(args, 0, "unrelated 1.2.3", ""),
    )
    assert report["blockers"]


def test_diagnostic_command_uses_selected_assistant_before_google(monkeypatch, capsys):
    from documenta_works.cli import main

    monkeypatch.setattr(
        "documenta_works.preflight.inspect_environment",
        lambda **kw: {
            "assistant": kw["assistant"],
            "blockers": [],
            "diagnostics": {"native": {"status": "available"}},
        },
    )
    assert main(["check-assistant", "--assistant", "codex"]) == 0
    assert '"assistant": "codex"' in capsys.readouterr().out
