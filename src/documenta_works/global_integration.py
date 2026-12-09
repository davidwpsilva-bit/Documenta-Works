"""Per-user MCP and named agents, preserving unrelated host configuration.

Only our entry/block is owned. Receipts contain paths/hashes and our MCP entry,
never the surrounding configuration (which can contain personal secrets).
"""

import hashlib
import json
import os
from pathlib import Path
import re
import sys
import tempfile
import tomllib
import uuid

from .paths import atomic_json, operation_lock
from .profiles import PROMPT, render_profile
from .assistants import IntegrationPreserved, _check_owned, write_owned_text, TOOL_NAMES

BEGIN = "# BEGIN DOCUMENTA WORKS MCP"
END = "# END DOCUMENTA WORKS MCP"
_BLOCK = re.compile(r"(?ms)^" + re.escape(BEGIN) + r"\r?\n.*?^" + re.escape(END) + r"(?:\r?\n|$)")
DESCRIPTION = (
    "Documenta Works: localizar documentos por cliente e tema, com fontes e acesso validado."
)


def locations(assistant, paths, env=None):
    env = os.environ if env is None else env
    home = paths.home
    if home is None:
        raise IntegrationPreserved("diretório do usuário não identificado")
    if assistant == "codex":
        root = Path(env.get("CODEX_HOME") or home / ".codex").expanduser()
        return root / "config.toml", root / "agents/documenta-works.toml"
    if assistant == "claude-code":
        root = Path(env.get("CLAUDE_CONFIG_DIR") or home / ".claude").expanduser()
        config = root / ".claude.json" if env.get("CLAUDE_CONFIG_DIR") else home / ".claude.json"
        return config, root / "agents/documenta-works.md"
    if assistant == "kiro":
        root = Path(env.get("KIRO_HOME") or home / ".kiro").expanduser()
        return root / "settings/mcp.json", root / "agents/documenta-works.json"
    raise IntegrationPreserved("IA sem suporte para instalação global")


def _safe(path):
    if not path.is_absolute() or path.is_symlink() or any(p.is_symlink() for p in path.parents):
        raise IntegrationPreserved("caminho global relativo ou simbólico recusado")


def _write(path, data):
    _safe(path)
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    fd, temporary = tempfile.mkstemp(prefix=".documenta-", dir=path.parent)
    try:
        with os.fdopen(fd, "wb") as file:
            file.write(data)
            file.flush()
            os.fsync(file.fileno())
        os.replace(temporary, path)
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)


def _sha(data):
    return hashlib.sha256(data).hexdigest()


def _registry(paths):
    file = paths.config / "global-integrations.json"
    _safe(file)
    if not file.exists():
        return {"schemaVersion": 1, "owner": "documenta-works", "integrations": {}}
    try:
        value = json.loads(file.read_text(encoding="utf-8"))
    except ValueError:
        raise IntegrationPreserved("registro de integrações inválido") from None
    if (
        not isinstance(value, dict)
        or value.get("schemaVersion") != 1
        or value.get("owner") != "documenta-works"
        or not isinstance(value.get("integrations"), dict)
    ):
        raise IntegrationPreserved("registro de integrações inválido")
    return value


def _mcp_entry(assistant, python, paths):
    value = {
        "command": str(python),
        "args": [
            "-I",
            "-m",
            "documenta_works.bootstrap",
            "mcp",
            "--config",
            str(paths.config / "config.json"),
        ],
    }
    if assistant == "codex":
        value.update(
            enabled=True,
            required=True,
            enabled_tools=TOOL_NAMES,
            startup_timeout_sec=20,
            tool_timeout_sec=300,
        )
    elif assistant == "kiro":
        value.update(timeout=300000, disabled=False)
    else:
        value["type"] = "stdio"
    return value


def _agent(assistant, python, paths, kiro_version):
    prompt = PROMPT.replace("modelo Kiro", "modelo da IA escolhida")
    if assistant == "codex":
        return (
            "\n".join(
                k + " = " + json.dumps(v, ensure_ascii=False)
                for k, v in {
                    "name": "documenta-works",
                    "description": DESCRIPTION,
                    "developer_instructions": prompt,
                }.items()
            )
            + "\n"
        )
    if assistant == "claude-code":
        tools = ", ".join("mcp__documenta_works__" + name for name in TOOL_NAMES)
        return f"---\nname: documenta-works\ndescription: {DESCRIPTION}\ntools: {tools}\n---\n\n{prompt}\n"
    return (
        json.dumps(
            render_profile(kiro_version, "v2", python, paths.config / "config.json"),
            ensure_ascii=False,
            indent=2,
        )
        + "\n"
    )


OWNED_RUNTIME_MARKER = ".documenta-owned"


def _runtimes_root(paths):
    base = paths.data.parent if paths.platform == "windows" else paths.data
    return base / "runtimes"


def _claim_orphan_codex(before, paths):
    """Claim a Codex block with our markers whose runtime no longer exists.

    Returns a synthetic receipt for _merge, or None when there is no entry at all.
    Any other situation raises IntegrationPreserved with the specific reason.
    """
    if before is None:
        return None
    text = before.decode("utf-8-sig")
    try:
        servers = tomllib.loads(text).get("mcp_servers", {})
    except ValueError:
        raise IntegrationPreserved("arquivo de configuração da IA inválido ou ilegível") from None
    current = servers.get("documenta_works") if isinstance(servers, dict) else None
    if current is None:
        return None
    blocks = list(_BLOCK.finditer(text))
    if len(blocks) != 1:
        raise IntegrationPreserved(
            "entrada documenta_works existente sem os marcadores do Documenta Works (entrada pessoal)"
        )
    command = current.get("command") if isinstance(current, dict) else None
    if not isinstance(command, str) or not Path(command).is_absolute():
        raise IntegrationPreserved("bloco existente sem recibo e com comando inválido")
    args = current.get("args") if isinstance(current, dict) else None
    expected_args = _mcp_entry("codex", command, paths)["args"]
    norm_cmd = os.path.normcase(command).replace("\\", "/")
    desktop_owned = (
        args == expected_args
        and (
            norm_cmd == os.path.normcase(sys.executable).replace("\\", "/")
            or norm_cmd.endswith("/documenta works desktop/resources/python/python.exe")
            or norm_cmd.startswith("/opt/documenta-works/")
        )
    )
    if desktop_owned:
        return {"mcpEntry": current, "blockSha": _sha(blocks[0].group().encode())}
    root = _runtimes_root(paths)
    try:
        relative = Path(os.path.normcase(command)).relative_to(os.path.normcase(str(root)))
    except ValueError:
        raise IntegrationPreserved(
            "bloco existente sem recibo, apontando para fora dos runtimes desta instalação"
        ) from None
    if not relative.parts or ".." in relative.parts:
        raise IntegrationPreserved("bloco existente sem recibo e com caminho de runtime inválido")
    runtime = root / Path(command).parts[len(root.parts)]
    marker = runtime / OWNED_RUNTIME_MARKER
    try:
        marked = marker.is_file() and marker.read_text(encoding="utf-8").startswith(
            "documenta-works:"
        )
    except OSError:
        marked = False
    if runtime.exists() and not marked:
        raise IntegrationPreserved(
            "bloco existente sem recibo; runtime existe mas não tem marcador do Documenta Works"
        )
    return {"mcpEntry": current, "blockSha": _sha(blocks[0].group().encode())}


def _merge(assistant, before, entry, owned):
    text = before.decode("utf-8-sig") if before is not None else ""
    try:
        parsed = (
            tomllib.loads(text) if assistant == "codex" else json.loads(text) if text.strip() else {}
        )
    except ValueError:
        raise IntegrationPreserved("arquivo de configuração da IA inválido ou ilegível") from None
    if not isinstance(parsed, dict):
        raise IntegrationPreserved("arquivo de configuração da IA inválido ou ilegível")
    key = "mcp_servers" if assistant == "codex" else "mcpServers"
    servers = parsed.get(key, {})
    if not isinstance(servers, dict):
        raise IntegrationPreserved("seção MCP existente da IA inválida")
    current = servers.get("documenta_works")
    if "documenta_works" in servers and (not owned or current != owned["mcpEntry"]):
        raise IntegrationPreserved((
            "entrada documenta_works existente sem recibo de instalação"
            if not owned
            else "entrada documenta_works alterada desde a instalação"
        ))
    if assistant == "codex":
        pattern = _BLOCK
        blocks = list(pattern.finditer(text))
        if current is not None and (
            len(blocks) != 1
            or not owned
            or _sha(blocks[0].group().encode()) != owned.get("blockSha")
        ):
            raise IntegrationPreserved("bloco do Documenta Works alterado desde a instalação (hash diferente do recibo)")
        if blocks and current is None:
            raise IntegrationPreserved("bloco do Documenta Works inconsistente com a entrada TOML")
        if entry is None:
            return pattern.sub("", text, count=1).encode(), None
        block = (
            BEGIN
            + "\n[mcp_servers.documenta_works]\n"
            + "\n".join(k + " = " + json.dumps(v, ensure_ascii=False) for k, v in entry.items())
            + "\n"
            + END
            + "\n"
        )
        result = (
            pattern.sub(lambda _: block, text, count=1)
            if blocks
            else text + ("\n" if text and not text.endswith("\n") else "") + block
        )
        tomllib.loads(result)
        return result.encode(), _sha(block.encode())
    servers = dict(servers)
    if entry is None:
        servers.pop("documenta_works", None)
    else:
        servers["documenta_works"] = entry
    parsed[key] = servers
    return (json.dumps(parsed, ensure_ascii=False, indent=2) + "\n").encode(), None


def install_global(assistant, paths, python=None, env=None, kiro_version=None):
    python = str(python or sys.executable)
    mcp, agent = locations(assistant, paths, env)
    for target in (mcp, agent, agent.with_suffix(".owned")):
        _safe(target)
    with operation_lock(paths.config / ".global-integrations.lock"):
        registry = _registry(paths)
        owned = registry["integrations"].get(assistant)
        if owned and (owned["mcpPath"] != str(mcp) or owned["agentPath"] != str(agent)):
            raise IntegrationPreserved(
                "diretório global da IA mudou desde a instalação anterior"
            )
        _check_owned(agent)
        if not agent.exists() and agent.with_suffix(".owned").exists():
            raise IntegrationPreserved("marcador de agente órfão sem arquivo do agente")
        before = mcp.read_bytes() if mcp.exists() else None
        if owned and not _valid_entry(assistant, paths, owned):
            raise IntegrationPreserved("recibo de instalação inválido ou não verificado")
        if owned:
            try:
                parsed = (
                    tomllib.loads(before.decode("utf-8-sig"))
                    if before and assistant == "codex"
                    else json.loads(before.decode("utf-8-sig"))
                    if before
                    else {}
                )
            except ValueError:
                raise IntegrationPreserved(
                    "arquivo de configuração da IA inválido ou ilegível"
                ) from None
            key = "mcp_servers" if assistant == "codex" else "mcpServers"
            if parsed.get(key, {}).get("documenta_works") != owned["mcpEntry"]:
                raise IntegrationPreserved(
                    "entrada documenta_works removida ou alterada desde a instalação"
                )
        entry = _mcp_entry(assistant, python, paths)
        claim = _claim_orphan_codex(before, paths) if assistant == "codex" and not owned else None
        after, block_sha = _merge(assistant, before, entry, owned or claim)
        generated = _agent(assistant, python, paths, kiro_version)
        agent_before = agent.read_bytes() if agent.exists() else None
        if owned and agent_before is not None and _sha(agent_before) != owned["agentSha"]:
            raise IntegrationPreserved("arquivo do agente editado desde a instalação")
        marker = agent.with_suffix(".owned")
        marker_before = marker.read_bytes() if marker.exists() else None
        if before == after and agent_before == generated.encode() and owned:
            return {
                "assistant": assistant,
                "scope": "user",
                "status": "prepared",
                "mcpConfig": str(mcp),
                "agentConfig": str(agent),
                "hostSessionVerified": False,
            }
        # Backups stay private/local and are not part of reports or packages.
        if before is not None and before != after:
            _write(
                paths.config / "global-backups" / (assistant + "-" + uuid.uuid4().hex + ".bak"),
                before,
            )
        wrote_mcp = False
        try:
            write_owned_text(agent, generated)
            if (mcp.read_bytes() if mcp.exists() else None) != before:
                raise IntegrationPreserved(
                    "a IA alterou sua configuração durante a instalação; tente novamente"
                )
            if before != after:
                _write(mcp, after)
                wrote_mcp = True
            registry["integrations"][assistant] = {
                "mcpPath": str(mcp),
                "agentPath": str(agent),
                "mcpEntry": entry,
                "blockSha": block_sha,
                "agentSha": _sha(generated.encode()),
            }
            atomic_json(paths.config / "global-integrations.json", registry)
        except Exception:
            if wrote_mcp and mcp.read_bytes() == after:
                _write(mcp, before) if before is not None else mcp.unlink()
            if agent.exists() and agent.read_bytes() == generated.encode():
                _write(agent, agent_before) if agent_before is not None else agent.unlink()
                _write(marker, marker_before) if marker_before is not None else marker.unlink(
                    missing_ok=True
                )
            raise
    return {
        "assistant": assistant,
        "scope": "user",
        "status": "prepared",
        "mcpConfig": str(mcp),
        "agentConfig": str(agent),
        "hostSessionVerified": False,
    }


def _valid_entry(assistant, paths, owned):
    entry = owned.get("mcpEntry", {})
    command = entry.get("command") if isinstance(entry, dict) else None
    if not isinstance(command, str) or not Path(command).is_absolute():
        return False
    if entry.get("args") != _mcp_entry(assistant, command, paths)["args"]:
        return False
    return bool(re.fullmatch(r"[a-f0-9]{64}", str(owned.get("agentSha", ""))))


def registered_mcp(assistant, paths, env=None):
    """Return only a verified owned entry whose Python still exists."""
    try:
        mcp, agent = locations(assistant, paths, env)
        _safe(mcp)
        _safe(agent)
        owned = _registry(paths)["integrations"][assistant]
        if (
            owned["mcpPath"] != str(mcp)
            or owned["agentPath"] != str(agent)
            or not _valid_entry(assistant, paths, owned)
        ):
            raise IntegrationPreserved()
        raw = mcp.read_bytes()
        parsed = (
            tomllib.loads(raw.decode("utf-8-sig"))
            if assistant == "codex"
            else json.loads(raw.decode("utf-8-sig"))
        )
        key = "mcp_servers" if assistant == "codex" else "mcpServers"
        if parsed.get(key, {}).get("documenta_works") != owned["mcpEntry"]:
            raise IntegrationPreserved()
        _merge(assistant, raw, owned["mcpEntry"], owned)
        _check_owned(agent)
        if (
            not agent.is_file()
            or _sha(agent.read_bytes()) != owned["agentSha"]
            or not Path(owned["mcpEntry"]["command"]).is_file()
        ):
            raise IntegrationPreserved()
        return dict(owned["mcpEntry"])
    except (ValueError, OSError, KeyError, TypeError, AttributeError):
        return None


def _parse_servers(assistant, raw):
    parsed = (
        tomllib.loads(raw.decode("utf-8-sig"))
        if assistant == "codex"
        else json.loads(raw.decode("utf-8-sig") or "{}")
    )
    servers = parsed.get("mcp_servers" if assistant == "codex" else "mcpServers", {})
    return servers if isinstance(servers, dict) else {}


def _diagnose_owned(assistant, mcp, agent, owned, raw, paths):
    """Why a receipted integration does not verify: (reason, repairable)."""
    if not _valid_entry(assistant, paths, owned):
        return "recibo de instalação inválido", False
    try:
        if _parse_servers(assistant, raw).get("documenta_works") != owned["mcpEntry"]:
            return "entrada documenta_works alterada desde a instalação", False
        _merge(assistant, raw, owned["mcpEntry"], owned)
        _check_owned(agent)
    except IntegrationPreserved as error:
        return str(error), False
    if agent.is_file() and _sha(agent.read_bytes()) != owned["agentSha"]:
        return "arquivo do agente editado desde a instalação", False
    if not Path(owned["mcpEntry"]["command"]).is_file():
        return "runtime inexistente (Python registrado foi removido)", True
    if not agent.is_file():
        return "arquivo do agente ausente", False
    return "integração não verificada", False


def diagnose_global(assistant, paths, env=None):
    """Single diagnosis shared by auto-install and doctor (read-only).

    state: ok | not_integrated (no Documenta Works entry) | broken (entry exists but
    is unusable). repairable tells whether `auto-install` can fix it by itself.
    Reasons are static strings: no paths, no configuration content.
    """
    if registered_mcp(assistant, paths, env) is not None:
        return {"state": "ok", "reason": "", "repairable": False}
    try:
        mcp, agent = locations(assistant, paths, env)
        _safe(mcp)
        raw = mcp.read_bytes() if mcp.exists() else None
        entry = _parse_servers(assistant, raw).get("documenta_works") if raw else None
    except (ValueError, OSError):
        return {"state": "not_integrated", "reason": "configuração da IA ausente ou ilegível", "repairable": False}
    if entry is None:
        return {"state": "not_integrated", "reason": "sem entrada documenta_works", "repairable": False}
    try:
        owned = _registry(paths)["integrations"].get(assistant)
    except (ValueError, OSError):
        owned = None
    if owned:
        reason, repairable = _diagnose_owned(assistant, mcp, agent, owned, raw, paths)
    elif assistant == "codex":
        try:
            _claim_orphan_codex(raw, paths)
            reason, repairable = "entrada órfã: runtime inexistente (sem recibo, mas com marcadores próprios)", True
        except IntegrationPreserved as error:
            reason, repairable = str(error), False
    else:
        reason, repairable = "entrada documenta_works existente sem recibo de instalação", False
    return {"state": "broken", "reason": reason, "repairable": repairable}


def global_status(assistant, paths, env=None):
    return {
        "assistant": assistant,
        "scope": "user",
        "configured": registered_mcp(assistant, paths, env) is not None,
        "hostSessionVerified": False,
    }


def integration_presence(assistant, paths, probe=None, env=None):
    """Local evidence only: never infer discovery or connection in the host UI."""
    guidance = {
        "codex": (
            "Codex",
            "codex mcp list",
            "Na sessão do Codex, use /mcp e procure documenta_works e as três ferramentas. Reabra a sessão após instalar no mesmo ambiente.",
            "O arquivo TOML define um agente personalizado; sua presença não prova que a sessão atual o descobriu. Peça para usar o agente documenta-works.",
        ),
        "claude-code": (
            "Claude Code",
            "claude mcp list",
            "No Claude Code, use /mcp para conferir documenta_works. Use /agents para conferir documenta-works e reabra a sessão após instalar.",
            "O agente documenta-works e o servidor MCP são componentes separados.",
        ),
        "kiro": (
            "Kiro CLI",
            "",
            "Abra o perfil documenta-works no Kiro e confira a inicialização do MCP e suas três ferramentas. Use a versão e o engine homologados pelo instalador.",
            "O perfil global documenta-works precisa ser selecionado na própria IA.",
        ),
    }
    name, command, instructions, agent_hint = guidance[assistant]
    verified_agent = False
    profile_root = None
    try:
        _, agent = locations(assistant, paths, env)
        profile_root = str(agent.parent.parent)
        _safe(agent)
        own = _registry(paths)["integrations"].get(assistant, {})
        _check_owned(agent)
        verified_agent = bool(
            agent.is_file()
            and own.get("agentPath") == str(agent)
            and _sha(agent.read_bytes()) == own.get("agentSha")
        )
    except (ValueError, OSError, KeyError, TypeError, AttributeError):
        pass
    entry = registered_mcp(assistant, paths, env)
    probe_matches = bool(entry and probe and probe.get("entry") == entry)
    return {
        "assistant": assistant,
        "name": name,
        "installed": entry is not None,
        "agentFileVerified": verified_agent,
        "profileRoot": profile_root,
        "localMcpStatus": ("ok" if probe.get("ok") else "failed")
        if probe_matches
        else "not_tested",
        "localMcpCheckedAt": probe.get("checkedAt") if probe_matches else None,
        "hostSessionVerified": False,
        "verifyCommand": command,
        "hostInstructions": instructions,
        "agentHint": agent_hint,
    }


def remove_globals(paths, env=None):
    removed, preserved, plans = [], [], []
    with operation_lock(paths.config / ".global-integrations.lock"):
        registry = _registry(paths)
        for assistant, owned in list(registry["integrations"].items()):
            try:
                mcp, agent = locations(assistant, paths, env)
                marker = agent.with_suffix(".owned")
                if (
                    owned["mcpPath"] != str(mcp)
                    or owned["agentPath"] != str(agent)
                    or not _valid_entry(assistant, paths, owned)
                ):
                    raise IntegrationPreserved()
                for target in (mcp, agent, marker):
                    _safe(target)
                # Verify every owned artifact before changing shared configuration.
                _check_owned(agent)
                if not agent.is_file() or _sha(agent.read_bytes()) != owned["agentSha"]:
                    raise IntegrationPreserved()
                before = mcp.read_bytes() if mcp.exists() else None
                after, _ = _merge(assistant, before, None, owned)
                plans.append(
                    {
                        "assistant": assistant,
                        "mcp": mcp,
                        "before": before,
                        "after": after,
                        "agent": agent,
                        "agentBefore": agent.read_bytes(),
                        "marker": marker,
                        "markerBefore": marker.read_bytes(),
                    }
                )
            except (ValueError, OSError, KeyError, TypeError, AttributeError):
                preserved.append(assistant + " global pessoal/alterado ou não verificado")
        applied = []
        try:
            for plan in plans:
                mcp, agent, marker = plan["mcp"], plan["agent"], plan["marker"]
                if (
                    (mcp.read_bytes() if mcp.exists() else None) != plan["before"]
                    or agent.read_bytes() != plan["agentBefore"]
                    or marker.read_bytes() != plan["markerBefore"]
                ):
                    raise IntegrationPreserved("Configuração alterada durante remoção; tente novamente.")
                applied.append(plan)
                if plan["before"] is not None and plan["before"] != plan["after"]:
                    _write(mcp, plan["after"])
                agent.unlink()
                marker.unlink()
                registry["integrations"].pop(plan["assistant"])
                removed.append(plan["assistant"] + " global próprio")
            atomic_json(paths.config / "global-integrations.json", registry)
        except Exception:
            for plan in reversed(applied):
                mcp, agent, marker = plan["mcp"], plan["agent"], plan["marker"]
                if (
                    plan["before"] is not None
                    and mcp.exists()
                    and mcp.read_bytes() == plan["after"]
                ):
                    _write(mcp, plan["before"])
                if not agent.exists():
                    _write(agent, plan["agentBefore"])
                if not marker.exists():
                    _write(marker, plan["markerBefore"])
            raise
    return {"removed": removed, "preserved": preserved}
