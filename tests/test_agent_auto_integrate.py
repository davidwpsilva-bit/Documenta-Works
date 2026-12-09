from pathlib import Path
import subprocess
import pytest
from documenta_works.paths import resolve_paths
from documenta_works.assistants import auto_integrate


def test_detect_and_prepare_all_installed(tmp_path):
    paths = resolve_paths(tmp_path / "Usuário com espaços", "linux")
    result = auto_integrate(
        paths, which=lambda b: "/bin/" + b if b in {"codex", "claude"} else None
    )
    assert set(result["prepared"]) == {"codex", "claude-code"}
    assert not result["errors"]
    assert Path(result["prepared"]["codex"]["mcpConfig"]).exists()
    assert not (tmp_path / ".codex/config.toml").exists()


def test_absent_hosts_no_install_or_login(tmp_path):
    result = auto_integrate(resolve_paths(tmp_path, "linux"), which=lambda b: None)
    assert not result["prepared"] and not result["errors"]
    assert set(result["missing"]) == {"kiro", "codex", "claude-code"}


def test_repeat_and_conflict_does_not_block_other_host(tmp_path):
    paths = resolve_paths(tmp_path, "linux")

    def which(binary):
        return binary if binary in {"codex", "claude"} else None

    first = auto_integrate(paths, which=which)
    auto_integrate(paths, which=which)
    target = Path(first["prepared"]["codex"]["mcpConfig"])
    target.write_text("personal = true")
    result = auto_integrate(paths, which=which)
    assert "codex" in result["errors"]
    assert "claude-code" in result["prepared"]
    assert target.read_text() == "personal = true"


@pytest.mark.parametrize("version,expected", [("2.20.1", True), ("2.21.0", True), ("2.20.0", False)])
def test_kiro_version_gate(tmp_path, version, expected):
    result = auto_integrate(
        resolve_paths(tmp_path, "linux"),
        which=lambda b: b if b == "kiro-cli" else None,
        runner=lambda *a, **k: subprocess.CompletedProcess(a, 0, "kiro-cli " + version, ""),
    )
    assert ("kiro" in result["prepared"]) is expected
    if expected:
        assert "kiro" not in result["errors"] and "kiro" not in result["warnings"]
    else:
        assert "kiro" in result["warnings"] or "kiro" in result["errors"]


def test_cli_pending_is_not_installation_failure(monkeypatch, capsys):
    from documenta_works.cli import main

    monkeypatch.setattr(
        "documenta_works.assistants.auto_integrate",
        lambda paths: {
            "prepared": {},
            "errors": {"kiro": "incompatível"},
            "missing": ["codex", "claude-code"],
        },
    )
    assert main(["auto-install"]) == 2
    out = capsys.readouterr().out
    assert "pendente" in out.lower()
    assert "MCP configurado" not in out
