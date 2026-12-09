"""Product CLI; safe errors, no default agent and no implicit content access."""

import argparse
import json
import subprocess
import sys
from pathlib import Path
from .paths import resolve_paths, context_key


def open_chat(paths=None):
    from .preflight import inspect_environment
    from .profiles import validate_profile, render_profile
    from .doctor import probe_mcp
    from .config import load_service

    paths = paths or resolve_paths()
    from .config import read_config

    selected = read_config(paths.config / "config.json").get("assistant", "kiro")
    if selected != "kiro":
        print(
            f"Sua IA selecionada é {selected}. Use documenta-works integrate --assistant {selected} para gerar/consultar o guia e abrir o workspace na sua IA existente. Chat não iniciado automaticamente: sessão desse provedor ainda não homologada."
        )
        return 1
    report = inspect_environment()
    if report["blockers"]:
        raise ValueError("Kiro incompatível; chat não iniciado.")
    config = paths.config / "config.json"
    context = read_config(config)
    if context.get("integration_scope") == "user":
        from .global_integration import locations, global_status

        if not global_status("kiro", paths)["configured"]:
            raise ValueError("Perfil global alterado; chat bloqueado.")
        profile = locations("kiro", paths)[1]
    else:
        profile = paths.config / "workspace/.kiro/agents/documenta-works.json"
    if json.loads(profile.read_text(encoding="utf-8")) != render_profile(
        report["kiro_version"], "v2", Path(sys.executable), config
    ):
        raise ValueError("Perfil alterado; chat não iniciado.")
    validate_profile(
        profile, scope="user" if context.get("integration_scope") == "user" else "workspace"
    )
    if not probe_mcp(config=config)["ok"]:
        raise ValueError("MCP indisponível; chat não iniciado.")
    if load_service(config).status().get("status") != "ok":
        raise ValueError("Acesso não validado; chat não iniciado.")
    print(
        "O Kiro poderá enviar sua pergunta e os resultados validados ao modelo, consumindo créditos."
    )
    return subprocess.call(
        [
            "kiro-cli",
            "chat",
            "--agent",
            "documenta-works",
            "--agent-engine",
            "v2",
            "--require-mcp-startup",
        ],
        cwd=paths.home
        if context.get("integration_scope") == "user"
        else paths.config / "workspace",
    )


def main(argv=None):
    parser = argparse.ArgumentParser(
        prog="documenta-works",
        description="Agente de busca individual por metadados; sem alterações no Drive.",
    )
    sub = parser.add_subparsers(dest="command", required=True)
    for name in ("setup", "configure", "chat", "sync"):
        command = sub.add_parser(name)
        if name in {"setup", "configure"}:
            command.add_argument(
                "--assistant", choices=["kiro", "codex", "claude-code", "claude-desktop"]
            )
    sub.add_parser("assistants")
    sub.add_parser("prepare-model", help="Baixar/preparar explicitamente o modelo público de embeddings locais; não lê Google Docs.")
    semantic_index = sub.add_parser("index-context", help="Preparar/continuar índice semântico local cifrado; lê Google Docs autorizados.")
    semantic_index.add_argument("--max-documents", type=int, default=100)
    check = sub.add_parser(
        "check-assistant",
        help="Verificar a IA escolhida antes do login Google, incluindo alternativas WSL para Codex Windows.",
    )
    check.add_argument("--assistant", required=True, choices=["codex", "claude-code", "kiro"])
    reopen = sub.add_parser("open", help="Retomar a tela com sua configuração salva.")
    reopen.add_argument("--no-browser", action="store_true")
    chat_web = sub.add_parser("chat-web", help="Abrir chat local no navegador usando Kiro via ACP.")
    chat_web.add_argument("--no-browser", action="store_true")
    web = sub.add_parser("setup-web", help="Abrir configuração visual local no navegador.")
    web.add_argument("--no-browser", action="store_true")
    web.add_argument("--resume", action="store_true", help="Retomar a tela com o estado salvo.")
    web.add_argument("--context", type=Path)
    web.add_argument("--consume-context", action="store_true")
    oauth_import = sub.add_parser(
        "import-oauth", help="Importar configuração Desktop aprovada, sem tokens de usuário."
    )
    oauth_import.add_argument("--file", required=True, type=Path)
    sub.add_parser(
        "prune-records", help="Remover somente registros concluídos com mais de 30 dias."
    )
    record = sub.add_parser(
        "record-request", help="Registrar ação do agente sem texto ou dados sensíveis."
    )
    from .request_audit import OPERATIONS, OUTCOMES

    record.add_argument("--operation", required=True, choices=sorted(OPERATIONS))
    record.add_argument("--outcome", required=True, choices=sorted(OUTCOMES))
    sub.add_parser(
        "auto-install",
        help="Instalar agente e MCP globais nas IAs detectadas, sem iniciar sessões.",
    )
    cleanup = sub.add_parser(
        "cleanup-runtimes",
        help="Remover runtimes antigos desta instalação (mantém o atual e o anterior).",
    )
    cleanup.add_argument("--dry-run", action="store_true", help="Só listar o que seria removido.")
    integrate = sub.add_parser("integrate")
    integrate.add_argument(
        "--assistant", required=True, choices=["codex", "claude-code", "claude-desktop"]
    )
    doctor = sub.add_parser("doctor")
    doctor.add_argument("--online", action="store_true")
    update = sub.add_parser("update")
    for flag in ("package", "manifest", "signature", "trusted-key"):
        update.add_argument("--" + flag, type=Path)
    uninstall = sub.add_parser("uninstall")
    uninstall.add_argument("--yes", action="store_true")
    args = parser.parse_args(argv)
    paths = resolve_paths()
    try:
        if args.command == "prepare-model":
            from .local_embeddings import prepare_local_model

            prepare_local_model(paths.data / "models")
            print("Modelo multilíngue local preparado. Nenhum documento Google foi consultado.")
            return 0
        if args.command == "index-context":
            from .config import load_service

            result = load_service(paths.config / "config.json").prepare_context_index(args.max_documents)
            print(json.dumps(result, ensure_ascii=False))
            return 0 if result["status"] in {"complete", "partial"} else 1
        if args.command == "check-assistant":
            from .preflight import inspect_environment
            from .browser_setup import quiet_run

            report = inspect_environment(assistant=args.assistant, runner=quiet_run)
            print(json.dumps(report, ensure_ascii=False, indent=2))
            return 1 if report["blockers"] else 0
        if args.command in {"open", "chat-web"}:
            from .browser_setup import main as setup_web

            return setup_web(["--resume", "--chat"] + (["--no-browser"] if args.no_browser else []))
        if args.command == "setup-web":
            from .browser_setup import main as setup_web

            options = ["--no-browser"] if args.no_browser else []
            if args.resume:
                options += ["--resume"]
            if args.context:
                options += ["--context", str(args.context)]
            if args.consume_context:
                options += ["--consume-context"]
            return setup_web(options)
        if args.command == "import-oauth":
            from .oauth_provision import import_client

            print(json.dumps(import_client(args.file, paths), ensure_ascii=False))
            return 0
        if args.command == "prune-records":
            from .request_audit import RequestJournal

            result = RequestJournal().prune()
            print(json.dumps(result))
            return 1 if result["failed"] else 0
        if args.command == "record-request":
            from .request_audit import RequestJournal

            journal = RequestJournal()
            ticket = journal.begin(args.operation, "agent")
            request_id = journal.finish(ticket, args.outcome)
            print(json.dumps({"recorded": True, "requestId": request_id, "selfReported": True}))
            return 0
        if args.command == "cleanup-runtimes":
            from .runtime_cleanup import cleanup_runtimes

            print(json.dumps(cleanup_runtimes(paths, args.dry_run), ensure_ascii=False, indent=2))
            return 0
        if args.command == "auto-install":
            from .assistants import auto_integrate

            result = auto_integrate(paths)
            try:
                from .shortcuts import install_shortcuts

                result["shortcut"] = install_shortcuts(paths)
            except (ValueError, OSError, RuntimeError):
                result["shortcut_error"] = "Atalho pessoal/alterado ou indisponível; preservado."
            print(json.dumps(result, ensure_ascii=False, indent=2))
            from .assistants import integration_pending

            pending = integration_pending(result)
            if pending:
                print(
                    "Integração pendente (código 2). Confira as IAs detectadas e os erros acima. Workspaces já preparados foram preservados."
                )
            else:
                for warning in result.get("warnings", {}).values():
                    print("Aviso: " + warning)
                print(
                    "Agente e MCP instalados globalmente para seu usuário. Abra qualquer projeto na sua IA e confira a conexão; aprovações continuam no aplicativo."
                )
            print("Login Google e inventário exigem setup; nenhum aplicativo de IA foi baixado.")
            return 2 if pending else 0
        if args.command in {"setup", "configure"}:
            from .wizard import run_setup

            return run_setup(paths=paths, assistant=args.assistant)
        if args.command == "assistants":
            from .assistants import detect_assistants

            print(json.dumps(detect_assistants(), ensure_ascii=False, indent=2))
            print(
                "Detecção local de CLIs; Claude Desktop é uma opção guiada, sem detecção/homologação automática."
            )
            return 0
        if args.command == "integrate":
            from .assistants import prepare_integration
            from .config import read_config
            from .paths import atomic_json

            result = prepare_integration(args.assistant, paths, Path(sys.executable))
            config_path = paths.config / "config.json"
            if config_path.exists():
                current = read_config(config_path)
                current.update(
                    assistant=args.assistant,
                    assistant_status="prepared",
                    integration_scope=result.get("scope", "workspace"),
                )
                atomic_json(config_path, current)
            print(json.dumps(result, ensure_ascii=False, indent=2))
            if result.get("guide"):
                print(Path(result["guide"]).read_text(encoding="utf-8"))
            else:
                print(
                    "Agente e MCP instalados no escopo do usuário. Abra qualquer projeto, confira o MCP e peça para usar documenta-works. Nenhuma sessão paga iniciada."
                )
            return 0
        if args.command == "doctor":
            from .doctor import run_doctor

            if args.online:
                print(
                    "Diagnóstico online: consulta somente identidade e metadados da raiz no Drive; não chama modelo."
                )
            result = run_doctor(paths, args.online)
            print(json.dumps(result, ensure_ascii=False, indent=2))
            return 0 if result["ok"] else 1
        if args.command == "chat":
            return open_chat(paths)
        if args.command == "sync":
            from .config import load_service, read_config
            from .sync import sync_inventory

            config = read_config(paths.config / "config.json")
            service = load_service(paths.config / "config.json")
            result = sync_inventory(
                service.api,
                config,
                paths.data / "contexts" / context_key(config["account_id"], config["root_id"]),
            )
            print(json.dumps(result, ensure_ascii=False))
            return 0 if result["status"] == "complete" else 1
        if args.command == "update":
            if not all((args.package, args.manifest, args.signature, args.trusted_key)):
                print(
                    "Atualização exige pacote e manifesto assinados, assinatura e chave pública confiável fornecida separadamente pela TI (--package --manifest --signature --trusted-key). Nada alterado."
                )
                return 1
            from .bootstrap import install_update

            install_update(args.package, args.manifest, args.signature, args.trusted_key, paths)
            print("Release verificada e ativada. Versão anterior preservada. Execute doctor.")
            return 0
        if args.command == "uninstall":
            if (
                not args.yes
                and input(
                    "Remover somente integrações próprias? Inventários e credenciais serão preservados. [s/N]: "
                ).lower()
                != "s"
            ):
                return 130
            from .bootstrap import uninstall_owned

            print(json.dumps(uninstall_owned(paths), ensure_ascii=False))
            return 0
    except (KeyboardInterrupt, EOFError):
        print("Cancelado.")
        return 130
    except Exception:
        print(
            "Operação não concluída; chat não iniciado. Execute documenta-works doctor ou setup. Configuração, cofre, rede e permissões precisam estar válidos; nenhum detalhe sensível foi exibido."
        )
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
