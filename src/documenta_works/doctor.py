"""Read-only local diagnostics; --online adds explicitly requested Drive reads."""

import asyncio
import sys
from .paths import resolve_paths
from .preflight import inspect_environment, runtime_check
from .config import read_config, load_service


def probe_mcp(python=None, config=None, command=None, args=None):
    async def probe():
        import anyio
        from mcp import ClientSession, StdioServerParameters
        from mcp.client.stdio import stdio_client

        with anyio.fail_after(12):
            params = StdioServerParameters(
                command=str(command or python or sys.executable),
                args=args
                if args is not None
                else [
                    "-I",
                    "-m",
                    "documenta_works.bootstrap",
                    "mcp",
                    "--config",
                    str(config or resolve_paths().config / "config.json"),
                ],
            )
            async with stdio_client(params) as (r, w):
                async with ClientSession(r, w) as session:
                    await session.initialize()
                    tools = (await session.list_tools()).tools
                    if {t.name for t in tools} != {
                        "find_documents",
                        "list_clients",
                        "inventory_status",
                        "read_document",
                        "search_context",
                        "prepare_context_index",
                    }:
                        raise ValueError("Unexpected tools")

    try:
        asyncio.run(probe())
        return {
            "ok": True,
            "message": "MCP stdio: seis ferramentas descobertas (cinco de leitura e preparo de índice local), sem chamar modelo.",
        }
    except ImportError:
        return {
            "ok": False,
            "message": "O Python que executou este diagnóstico não tem anyio/mcp. Abra pelo lançador instalado (documenta-works open), não pelo Python do sistema.",
        }
    except Exception:
        return {
            "ok": False,
            "message": "MCP indisponível ou inesperado. Repare a instalação; chat bloqueado.",
        }


def _integration_findings(paths, detect, support):
    """(blockers, warnings) from the same diagnosis auto-install uses."""
    from .global_integration import diagnose_global
    from .assistants import ASSISTANTS

    blockers, warnings = [], []
    try:
        detected = [name for name, found in detect().items() if found]
    except Exception:
        return blockers, warnings
    for name in detected:
        label = ASSISTANTS.get(name, name)
        try:
            diagnosis = diagnose_global(name, paths)
        except Exception:
            diagnosis = {"state": "not_integrated", "reason": "não foi possível verificar", "repairable": False}
        if diagnosis["state"] == "ok":
            continue
        if diagnosis["state"] == "broken":
            action = (
                "Execute documenta-works auto-install para repará-la."
                if diagnosis["repairable"]
                else "O auto-install não altera isso por segurança: revise ou remova manualmente a entrada documenta_works na configuração da IA e rode auto-install."
            )
            blockers.append(f"Integração quebrada em {label}: {diagnosis['reason']}. {action}")
            continue
        problem = support(name)
        if problem:
            warnings.append(f"{label} detectado, mas não integrado: {problem}. Informativo; não afeta as demais IAs.")
        else:
            warnings.append(f"{label} detectado e ainda sem integração Documenta Works. Informativo; use auto-install se quiser integrá-lo.")
    return blockers, warnings


def _default_support(name):
    if name != "kiro":
        return None
    from .assistants import kiro_support

    return kiro_support()[0]


def run_doctor(paths=None, online=False, detect=None, support=None):
    paths = paths or resolve_paths()
    context = {}
    try:
        context = read_config(paths.config / "config.json")
    except Exception:
        pass
    assistant = context.get("assistant")
    runtime = runtime_check()
    environment = (
        inspect_environment(assistant=assistant)
        if assistant
        else {
            "assistant": None,
            "blockers": [
                "Nenhuma IA selecionada ainda. Abra Documenta Works ou use check-assistant --assistant codex/claude-code/kiro."
            ],
        }
    )
    blockers = list(environment["blockers"])
    if not runtime["ok"]:
        blockers.append(runtime["message"])
    checks = [
        {"name": "runtime_python", "ok": runtime["ok"], "details": runtime["message"]},
        {"name": "ambiente", "ok": not environment["blockers"], "details": environment},
    ]
    try:
        read_config(paths.config / "config.json")
        checks.append({"name": "contexto", "ok": True})
    except Exception:
        blockers.append("Configuração ausente ou inválida. Execute documenta-works setup.")
    if context.get("integration_scope") == "user" and assistant:
        from .global_integration import global_status

        integration = global_status(assistant, paths)
        checks.append(
            {
                "name": "integração_global",
                "ok": integration["configured"],
                "hostSessionVerified": False,
            }
        )
        if not integration["configured"]:
            blockers.append(
                "Agente/MCP global ausente ou alterado. Use Preparar minha IA na tela; dados pessoais serão preservados."
            )
    elif assistant == "kiro":
        profile = paths.config / "workspace/.kiro/agents/documenta-works.json"
        if not profile.is_file():
            blockers.append("Perfil ainda não configurado. Execute setup.")
    elif assistant:
        guide = paths.config / ("workspace-" + assistant) / "GUIA-INSTALACAO.md"
        if not guide.is_file():
            blockers.append(
                "Integração ainda não preparada; execute integrate --assistant " + assistant
            )
        checks.append(
            {
                "name": "integração_ia",
                "ok": guide.is_file(),
                "hostSessionVerified": False,
                "details": "Arquivos/guia apenas. Confirme a conexão dentro da IA; este diagnóstico não chama modelo.",
            }
        )
    if detect is None:
        from .assistants import detect_assistants as detect
    pending, warnings = _integration_findings(paths, detect, support or _default_support)
    checks.append({"name": "integrações", "ok": not pending, "hostSessionVerified": False})
    blockers.extend(pending)
    from .vault import diagnose_vault

    vault_status = diagnose_vault(probe=False)
    checks.append(
        {
            "name": "backend_cofre",
            "ok": vault_status["ok"],
            "code": vault_status["code"],
            "details": vault_status["message"],
        }
    )
    if not vault_status["ok"]:
        blockers.append(vault_status["message"])
    if online:
        status = (
            load_service(paths.config / "config.json").status()
            if not blockers
            else {"status": "access_unverified"}
        )
        drive_reason = status.get("driveReason")
        drive_check = {"name": "acesso_drive", "ok": status.get("status") == "ok"}
        if drive_reason:
            from .drive import drive_error_help

            code, guidance = drive_error_help(drive_reason)
            drive_check["driveReason"] = code
            drive_check["details"] = guidance
        checks.append(drive_check)
        if status.get("status") != "ok":
            if drive_reason:
                blockers.append(f"Google Drive ({drive_check['driveReason']}): {drive_check['details']}")
            else:
                blockers.append("Conta/raiz não validada online. Confira rede e autorização.")
    return {
        "ok": not blockers,
        "checks": checks,
        "blockers": blockers,
        "warnings": warnings,
        "online": online,
    }
