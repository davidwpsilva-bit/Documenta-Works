import json
from pathlib import Path
import tomllib
import pytest
from documenta_works.paths import resolve_paths


def paths(tmp_path):
    return resolve_paths(tmp_path / "Pessoa com espaço á", "linux")


def test_codex_global_merge_and_agent_preserve_personal_settings(tmp_path):
    from documenta_works.global_integration import install_global

    p = paths(tmp_path)
    target = p.home / ".codex/config.toml"
    target.parent.mkdir(parents=True)
    personal = (
        'model = "existing"\n# preserve this comment\n[mcp_servers.other]\ncommand = "personal"\n'
    )
    target.write_text(personal)
    result = install_global("codex", p, python="/runtime á/bin/python", env={})
    current = tomllib.loads(target.read_text())
    assert (
        current["model"] == "existing" and current["mcp_servers"]["other"]["command"] == "personal"
    )
    assert "# preserve this comment" in target.read_text()
    assert result["scope"] == "user"
    agent = tomllib.loads((p.home / ".codex/agents/documenta-works.toml").read_text())
    assert agent["name"] == "documenta-works" and "developer_instructions" in agent
    assert current["mcp_servers"]["documenta_works"]["enabled_tools"] == [
        "find_documents",
        "list_clients",
        "inventory_status",
        "read_document",
        "search_context",
        "prepare_context_index",
    ]


@pytest.mark.parametrize(
    "assistant,relative,agent_relative",
    [
        ("claude-code", ".claude.json", ".claude/agents/documenta-works.md"),
        ("kiro", ".kiro/settings/mcp.json", ".kiro/agents/documenta-works.json"),
    ],
)
def test_json_global_merges_only_own_server(tmp_path, assistant, relative, agent_relative):
    from documenta_works.global_integration import install_global

    p = paths(tmp_path)
    target = p.home / relative
    target.parent.mkdir(parents=True)
    target.write_text(
        json.dumps({"personal": {"keep": True}, "mcpServers": {"other": {"command": "personal"}}})
    )
    result = install_global(
        assistant, p, python="/runtime/bin/python", env={}, kiro_version="2.20.1"
    )
    value = json.loads(target.read_text())
    assert value["personal"]["keep"] and value["mcpServers"]["other"]["command"] == "personal"
    assert "documenta_works" in value["mcpServers"] and (p.home / agent_relative).exists()
    assert result["scope"] == "user"


def test_update_repeat_and_uninstall_preserve_other_fields(tmp_path):
    from documenta_works.global_integration import install_global, remove_globals

    p = paths(tmp_path)
    install_global("codex", p, python="/v1/python", env={})
    target = p.home / ".codex/config.toml"
    before = target.read_bytes()
    install_global("codex", p, python="/v1/python", env={})
    assert before == target.read_bytes()
    target.write_text(target.read_text() + '\n[projects.personal]\ntrust_level = "trusted"\n')
    install_global("codex", p, python="/v2/python", env={})
    assert (
        tomllib.loads(target.read_text())["mcp_servers"]["documenta_works"]["command"]
        == "/v2/python"
    )
    result = remove_globals(p, env={})
    assert result["removed"] and not result["preserved"]
    assert tomllib.loads(target.read_text())["projects"]["personal"]["trust_level"] == "trusted"
    assert "documenta_works" not in tomllib.loads(target.read_text()).get("mcp_servers", {})
    assert not (p.home / ".codex/agents/documenta-works.toml").exists()


def test_personal_collision_or_edited_agent_is_preserved(tmp_path):
    from documenta_works.global_integration import install_global, remove_globals

    p = paths(tmp_path)
    target = p.home / ".claude.json"
    target.parent.mkdir(parents=True)
    target.write_text(json.dumps({"mcpServers": {"documenta_works": {"command": "personal"}}}))
    before = target.read_bytes()
    with pytest.raises(ValueError):
        install_global("claude-code", p, env={})
    assert (
        target.read_bytes() == before
        and not (p.home / ".claude/agents/documenta-works.md").exists()
    )
    install_global("codex", p, env={})
    agent = p.home / ".codex/agents/documenta-works.toml"
    agent.write_text("personal edit")
    with pytest.raises(ValueError):
        install_global("codex", p, env={})
    assert agent.read_text() == "personal edit"
    assert remove_globals(p, env={})["preserved"]


def test_custom_host_home_and_symlink_refusal(tmp_path):
    from documenta_works.global_integration import install_global

    p = paths(tmp_path)
    custom = p.home / "Codex personalizado á"
    install_global("codex", p, env={"CODEX_HOME": str(custom)})
    assert (custom / "config.toml").exists()
    other = p.home / "other"
    other.mkdir()
    claude = p.home / ".claude.json"
    original = other / "personal.json"
    original.write_text("{}")
    claude.symlink_to(original)
    with pytest.raises(ValueError):
        install_global("claude-code", p, env={})
    assert original.read_text() == "{}"


def test_receipt_failure_rolls_back_global_mcp_and_agent(tmp_path, monkeypatch):
    from documenta_works import global_integration as g

    p = paths(tmp_path)
    target = p.home / ".codex/config.toml"
    target.parent.mkdir(parents=True)
    before = b'model="personal"\n'
    target.write_bytes(before)

    def fail(*a, **kw):
        raise OSError("synthetic receipt failure")

    monkeypatch.setattr(g, "atomic_json", fail)
    with pytest.raises(OSError):
        g.install_global("codex", p, env={})
    assert target.read_bytes() == before
    assert not (p.home / ".codex/agents/documenta-works.toml").exists()


def test_global_status_requires_mcp_entry_not_only_agent(tmp_path):
    from documenta_works.global_integration import install_global, global_status

    p = paths(tmp_path)
    install_global("codex", p, env={})
    assert global_status("codex", p, env={})["configured"]
    (p.home / ".codex/config.toml").write_text('model="personal"\n')
    assert not global_status("codex", p, env={})["configured"]


def test_global_migration_removes_only_owned_legacy_exports(tmp_path):
    from documenta_works.assistants import prepare_workspace_integration, prepare_integration

    p = paths(tmp_path)
    old = prepare_workspace_integration("codex", p, "/runtime/python")
    edited = Path(old["workspace"]) / "AGENTS.md"
    edited.write_text("personal addition")
    result = prepare_integration("codex", p, "/runtime/python")
    assert result["scope"] == "user"
    assert not (Path(old["workspace"]) / ".codex/config.toml").exists()
    assert edited.read_text() == "personal addition"
    assert result["legacyCleanup"]["preserved"]


@pytest.mark.parametrize("content", ["[]", '{"mcpServers":{"documenta_works":null}}'])
def test_invalid_or_reserved_json_entry_never_adopted(tmp_path, content):
    from documenta_works.global_integration import install_global

    p = paths(tmp_path)
    target = p.home / ".claude.json"
    target.parent.mkdir(parents=True)
    target.write_text(content)
    with pytest.raises(ValueError):
        install_global("claude-code", p, env={})
    assert target.read_text() == content


def test_uninstall_edited_agent_preserves_whole_integration(tmp_path):
    from documenta_works.global_integration import install_global, remove_globals

    p = paths(tmp_path)
    install_global("codex", p, env={})
    mcp = p.home / ".codex/config.toml"
    before = mcp.read_bytes()
    (p.home / ".codex/agents/documenta-works.toml").write_text("personal edit")
    assert remove_globals(p, env={})["preserved"]
    assert mcp.read_bytes() == before


def test_uninstall_receipt_failure_restores_all_files(tmp_path, monkeypatch):
    from documenta_works import global_integration as g

    p = paths(tmp_path)
    g.install_global("codex", p, env={})
    mcp = p.home / ".codex/config.toml"
    agent = p.home / ".codex/agents/documenta-works.toml"
    before = [mcp.read_bytes(), agent.read_bytes(), agent.with_suffix(".owned").read_bytes()]

    def fail(*a, **kw):
        raise OSError("receipt failure")

    monkeypatch.setattr(g, "atomic_json", fail)
    with pytest.raises(OSError):
        g.remove_globals(p, env={})
    assert [
        mcp.read_bytes(),
        agent.read_bytes(),
        agent.with_suffix(".owned").read_bytes(),
    ] == before


def test_forged_receipt_without_owned_agent_preserves_personal_server(tmp_path):
    from documenta_works.global_integration import remove_globals
    from documenta_works.paths import atomic_json

    p = paths(tmp_path)
    mcp = p.home / ".claude.json"
    mcp.parent.mkdir(parents=True)
    entry = {"command": "personal-command", "args": []}
    mcp.write_text(json.dumps({"mcpServers": {"documenta_works": entry}}))
    before = mcp.read_bytes()
    atomic_json(
        p.config / "global-integrations.json",
        {
            "schemaVersion": 1,
            "owner": "documenta-works",
            "integrations": {
                "claude-code": {
                    "mcpPath": str(mcp),
                    "agentPath": str(p.home / ".claude/agents/documenta-works.md"),
                    "mcpEntry": entry,
                    "agentSha": "fake",
                    "blockSha": None,
                }
            },
        },
    )
    assert remove_globals(p, env={})["preserved"]
    assert mcp.read_bytes() == before


def test_missing_registered_python_is_not_ready(tmp_path):
    from documenta_works.global_integration import install_global, global_status

    p = paths(tmp_path)
    install_global("codex", p, python=str(p.home / "missing/python"), env={})
    assert not global_status("codex", p, env={})["configured"]
