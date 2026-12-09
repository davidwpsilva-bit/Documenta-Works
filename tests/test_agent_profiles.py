import json
import subprocess
from pathlib import Path
import pytest
from documenta_works.profiles import render_profile, install_profile, validate_profile, ProfileError
from documenta_works.preflight import inspect_environment


def test_profile_portable_restricts_six_scoped_tools(tmp_path):
    profile = render_profile(
        "2.20.1", "v2", tmp_path / "Usuário á/python", tmp_path / "config.json"
    )
    assert profile["includeMcpJson"] is False
    assert len(profile["tools"]) == 6
    assert all(x.startswith("@documenta_works/") for x in profile["tools"])
    assert "Obsidian" not in json.dumps(profile)
    assert profile["mcpServers"]["documenta_works"]["args"][0] == "-I"
    with pytest.raises(ProfileError):
        render_profile("2.20.1", "v3", Path("python"), Path("config"))
    with pytest.raises(ProfileError):
        render_profile("99.0", "v2", Path("python"), Path("config"))


def test_personal_profile_and_user_edits_preserved(tmp_path):
    target = tmp_path / "documenta-works.json"
    target.write_text('{"personal":true}')
    with pytest.raises(ProfileError):
        install_profile(target, {"name": "documenta-works"})
    target.unlink()
    install_profile(target, {"name": "documenta-works"})
    install_profile(target, {"name": "documenta-works"})
    target.write_text('{"edited":true}')
    with pytest.raises(ProfileError):
        install_profile(target, {"name": "documenta-works"})


def test_discovery_failure_blocks_fallback(tmp_path):
    target = tmp_path / ".kiro/agents/documenta-works.json"
    install_profile(target, {"name": "documenta-works"})

    def run(args, **kw):
        return subprocess.CompletedProcess(args, 0, "kiro_default default agent", "")

    with pytest.raises(ProfileError):
        validate_profile(target, runner=run)


@pytest.mark.parametrize("platform", ["linux", "windows", "wsl"])
def test_preflight_routes_mocked(platform):
    def run(args, **kw):
        return subprocess.CompletedProcess(args, 0, "kiro-cli 2.20.1", "")

    report = inspect_environment(
        platform=platform, machine="x86_64", runner=run, which=lambda x: "kiro-cli"
    )
    assert report["platform"] == platform and not report["blockers"]


def test_missing_kiro_and_architecture():
    report = inspect_environment(machine="unsupported", which=lambda x: None)
    assert len(report["blockers"]) >= 2


def test_marker_from_other_owner_is_preserved(tmp_path):
    import hashlib

    target = tmp_path / "documenta-works.json"
    target.write_text("personal")
    target.with_suffix(".owned").write_text(
        json.dumps(
            {"owner": "other-app", "sha256": hashlib.sha256(target.read_bytes()).hexdigest()}
        )
    )
    with pytest.raises(ProfileError):
        install_profile(target, {"name": "documenta-works"})


def test_discovery_accepts_workspace_table_from_stderr(tmp_path):
    target = tmp_path / ".kiro/agents/documenta-works.json"
    install_profile(target, {"name": "documenta-works"})

    def run(args, **kwargs):
        return subprocess.CompletedProcess(args, 0, "", "  documenta-works    Workspace    Busca\n")

    assert validate_profile(target, runner=run)


def test_global_discovery_cannot_be_satisfied_by_workspace_shadow(tmp_path):
    target = tmp_path / ".kiro/agents/documenta-works.json"
    install_profile(target, {"name": "documenta-works"})

    def run(args, **kwargs):
        return subprocess.CompletedProcess(args, 0, "  documenta-works Workspace Busca\n", "")

    with pytest.raises(ProfileError):
        validate_profile(target, runner=run, scope="user")

    def global_run(args, **kwargs):
        assert kwargs["cwd"] != tmp_path
        return subprocess.CompletedProcess(args, 0, "  documenta-works Global Busca\n", "")

    assert validate_profile(target, runner=global_run, scope="user")
