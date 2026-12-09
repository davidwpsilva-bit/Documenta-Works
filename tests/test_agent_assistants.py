import json
import subprocess
import tomllib
from pathlib import Path
import pytest
from documenta_works.assistants import prepare_workspace_integration as prepare_integration, detect_assistants
from documenta_works.paths import resolve_paths
from documenta_works.preflight import inspect_environment


@pytest.mark.parametrize("assistant", ["codex", "claude-code", "claude-desktop"])
def test_other_assistant_does_not_require_kiro(assistant):
    def run(args, **kw):
        return subprocess.CompletedProcess(
            args, 0, "codex-cli 0.167.0" if args[0] == "codex" else "2.1.0 (Claude Code)", ""
        )

    report = inspect_environment(
        assistant=assistant,
        platform="linux",
        machine="x86_64",
        which=lambda x: x if x != "kiro-cli" else None,
        runner=run,
    )
    assert not report["blockers"]
    assert report["assistant"] == assistant


def test_missing_selected_ai_only():
    report = inspect_environment(assistant="codex", which=lambda _: None)
    assert any("Codex" in x for x in report["blockers"])
    assert not any("Kiro" in x for x in report["blockers"])


def test_detect_local_binaries_only():
    found = detect_assistants(which=lambda x: "/bin/codex" if x == "codex" else None)
    assert found["codex"] and not found["kiro"] and not found["claude-code"]


def test_uninstall_removes_only_owned_exports(tmp_path):
    from documenta_works.bootstrap import uninstall_owned

    paths = resolve_paths(tmp_path, "linux")
    result = prepare_integration("codex", paths, Path("python"))
    workspace = Path(result["workspace"])
    modified = workspace / "AGENTS.md"
    modified.write_text("my instructions")
    uninstall_owned(paths)
    assert not (workspace / ".codex/config.toml").exists()
    assert modified.read_text() == "my instructions"


def test_codex_generated_without_touching_global_settings(tmp_path):
    paths = resolve_paths(tmp_path / "Usuário á", "linux")
    personal = tmp_path / ".codex/config.toml"
    personal.parent.mkdir()
    personal.write_text("personal = true")
    result = prepare_integration("codex", paths, Path("/runtime com á/bin/python"))
    workspace = Path(result["workspace"])
    config = tomllib.loads((workspace / ".codex/config.toml").read_text())
    server = config["mcp_servers"]["documenta_works"]
    assert server["required"] and set(server["enabled_tools"]) == {
        "find_documents",
        "list_clients",
        "inventory_status",
        "read_document",
        "search_context",
        "prepare_context_index",
    }
    assert server["args"][:4] == ["-I", "-m", "documenta_works.bootstrap", "mcp"]
    assert personal.read_text() == "personal = true"
    assert (workspace / "AGENTS.md").is_file()
    assert result["status"] == "prepared" and not result["hostSessionVerified"]


@pytest.mark.parametrize("assistant", ["claude-code", "claude-desktop"])
def test_claude_config_and_guide(assistant, tmp_path):
    paths = resolve_paths(tmp_path, "linux")
    result = prepare_integration(assistant, paths, Path("/runtime com á/bin/python"))
    config = json.loads(Path(result["mcpConfig"]).read_text())
    assert set(config["mcpServers"]) == {"documenta_works"}
    assert "token" not in json.dumps(config).lower()
    guide = Path(result["guide"]).read_text()
    assert "Claude Code" in guide if assistant == "claude-code" else "Desktop" in guide
    assert not (tmp_path / ".claude.json").exists()


def test_repeated_export_and_personal_edit_preserved(tmp_path):
    paths = resolve_paths(tmp_path, "linux")
    result = prepare_integration("codex", paths, Path("python"))
    prepare_integration("codex", paths, Path("python"))
    target = Path(result["workspace"]) / ".codex/config.toml"
    target.write_text("personal = true")
    with pytest.raises(ValueError):
        prepare_integration("codex", paths, Path("python"))
    assert target.read_text() == "personal = true"


def test_guided_chat_does_not_launch_unverified_host(tmp_path, monkeypatch, capsys):
    from documenta_works.cli import main
    from documenta_works.paths import atomic_json

    monkeypatch.setenv("HOME", str(tmp_path))
    paths = resolve_paths()
    atomic_json(
        paths.config / "config.json",
        {
            "schemaVersion": 1,
            "account_id": "a",
            "root_id": "r",
            "credential_ref": "ref",
            "assistant": "codex",
        },
    )

    def forbidden(*a, **kw):
        pytest.fail("Must not launch model or login")

    monkeypatch.setattr("subprocess.call", forbidden)
    assert main(["chat"]) == 1
    assert "integrate" in capsys.readouterr().out


def test_preflight_runs_resolved_binary_path():
    calls = []

    def run(args, **kw):
        calls.append(args)
        return subprocess.CompletedProcess(args, 0, "codex-cli 0.167.0", "")

    path = "/existing path with spaces/codex"
    report = inspect_environment(assistant="codex", which=lambda _: path, runner=run)
    assert not report["blockers"]
    assert calls == [[path, "--version"]]


def test_codex_windows_app_does_not_require_cli(monkeypatch):
    monkeypatch.setattr(
        "documenta_works.assistants.codex_desktop", lambda **kw: {"version": "26.11.1.0"}
    )
    report = inspect_environment(
        platform="windows", machine="amd64", assistant="codex", which=lambda _: None
    )
    assert not report["blockers"]
    assert report["assistant_mode"] == "desktop"


@pytest.mark.parametrize("name,accepted", [("OpenAI.Codex", True), ("Unknown.Package", False)])
def test_windows_codex_package_query_is_read_only(monkeypatch, name, accepted):
    from documenta_works import assistants

    monkeypatch.setattr(assistants.sys, "platform", "win32")
    calls = []

    def run(args, **kwargs):
        calls.append(args)
        return subprocess.CompletedProcess(
            args, 0, json.dumps({"Name": name, "Version": "26.11.1.0"}), ""
        )

    assert bool(assistants.inspect_codex_desktop(run)) == accepted
    command = calls[0][-1]
    assert "Get-AppxPackage" in command and "-AllUsers" not in command
    assert command == (
        "Get-AppxPackage -Name OpenAI.Codex -ErrorAction Stop | "
        "Select-Object Name,Version,InstallLocation | ConvertTo-Json -Compress"
    )


def test_linux_discovery_finds_nvm_newest_and_ignores_non_exec_dirs(tmp_path, monkeypatch):
    from documenta_works import assistants

    monkeypatch.delenv("NVM_DIR", raising=False)
    monkeypatch.delenv("PNPM_HOME", raising=False)
    fake_home = tmp_path / "home"
    # Directory with same name must be ignored
    (fake_home / ".local/share/codex").mkdir(parents=True)
    # Non-executable file must be ignored
    non_exec = fake_home / ".local/bin/codex"
    non_exec.parent.mkdir(parents=True)
    non_exec.write_text("#!/bin/sh\n")
    non_exec.chmod(0o644)

    # Two nvm versions: v24 must win over v20
    old_bin = fake_home / ".nvm/versions/node/v20.11.0/bin/codex"
    old_bin.parent.mkdir(parents=True)
    old_bin.write_text("#!/bin/sh\necho old\n")
    old_bin.chmod(0o755)

    new_bin = fake_home / ".nvm/versions/node/v24.15.0/bin/codex"
    new_bin.parent.mkdir(parents=True)
    new_bin.write_text("#!/bin/sh\necho new\n")
    new_bin.chmod(0o755)

    found = assistants.resolve_linux_binary(
        "codex", home=fake_home, system_roots=[], include_login_shell=False
    )
    assert found == str(new_bin)


def test_linux_discovery_deep_scans_home_and_custom_system_root(tmp_path, monkeypatch):
    from documenta_works import assistants

    monkeypatch.delenv("NVM_DIR", raising=False)
    monkeypatch.delenv("PNPM_HOME", raising=False)
    fake_home = tmp_path / "home"
    fake_home.mkdir()
    # Ignored .git/cache match
    ignored = fake_home / ".cache/foo/kiro-cli"
    ignored.parent.mkdir(parents=True)
    ignored.write_text("#!/bin/sh\n")
    ignored.chmod(0o755)

    custom_sys = tmp_path / "custom_opt"
    real_bin = custom_sys / "company/tools/bin/kiro-cli"
    real_bin.parent.mkdir(parents=True)
    real_bin.write_text("#!/bin/sh\necho kiro-cli 2.20.1\n")
    real_bin.chmod(0o755)

    found = assistants.resolve_linux_binary(
        "kiro-cli", home=fake_home, system_roots=[custom_sys], include_login_shell=False
    )
    assert found == str(real_bin)


def test_linux_ensure_dir_in_path_prepends_node_dir(tmp_path, monkeypatch):
    from documenta_works import assistants

    nvm_bin = tmp_path / "nvm/bin"
    nvm_bin.mkdir(parents=True)
    codex = nvm_bin / "codex"
    codex.write_text("#!/usr/bin/env node\n")
    codex.chmod(0o755)
    node = nvm_bin / "node"
    node.write_text("#!/bin/sh\n")
    node.chmod(0o755)

    monkeypatch.setenv("PATH", "/usr/bin:/bin")
    assistants._ensure_dir_in_path(str(codex))
    assert assistants.os.environ["PATH"].startswith(str(nvm_bin) + assistants.os.pathsep)
