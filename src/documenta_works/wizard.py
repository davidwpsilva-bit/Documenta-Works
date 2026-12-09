"""Shared Portuguese terminal wizard. Injectable input/output; no implicit model call."""

import subprocess
import sys
from pathlib import Path
from .paths import resolve_paths, context_key, atomic_json


class SetupError(RuntimeError):
    pass


def run_steps(steps, input_fn=input, output_fn=print):
    index = 0
    while index < len(steps):
        title, action = steps[index]
        output_fn(f"[{index + 1}/{len(steps)}] {title}")
        try:
            answer = input_fn("Enter continuar · v voltar · c cancelar: ").strip().lower()
            if answer in {"c", "cancelar"}:
                output_fn("Cancelado. Estado válido anterior preservado.")
                return 130
            if answer in {"v", "voltar"}:
                index = max(0, index - 1)
                continue
            if answer not in {"", "continuar", "r", "repetir"}:
                continue
            action()
            index += 1
        except (EOFError, KeyboardInterrupt):
            output_fn("Cancelado.")
            return 130
        except SetupError as exc:
            output_fn(str(exc))
        except Exception:
            output_fn(
                "Etapa não concluída. Verifique dependências, configuração, rede e permissões. Repita ou cancele; nenhum detalhe sensível foi exibido."
            )
    return 0


def run_setup(input_fn=input, output_fn=print, paths=None, assistant=None):
    from .preflight import inspect_environment
    from .oauth import authenticate, load_credentials
    from .vault import SecureVault
    from .drive import DriveClient, parse_root, FOLDER
    from .sync import sync_inventory
    from .profiles import validate_profile
    from .doctor import probe_mcp

    paths = paths or resolve_paths()
    from .assistants import ASSISTANTS, detect_assistants, prepare_integration

    state = {"assistant": assistant}
    output_fn(
        "Documenta Works — conecte o Drive à IA que você já usa. Sem ler conteúdo ou alterar documentos. Você mantém seu login e assinatura; a pergunta e os resultados podem ser enviados ao provedor escolhido e consumir créditos."
    )

    def preflight():
        if not state["assistant"]:
            detected = detect_assistants()
            output_fn(
                "IA detectada no terminal: "
                + ", ".join(ASSISTANTS[k] for k, v in detected.items() if v)
                if any(detected.values())
                else "Nenhuma CLI de IA detectada. Nenhuma assinatura será criada."
            )
            compatible = [
                k
                for k, v in detected.items()
                if v and not inspect_environment(assistant=k)["blockers"]
            ]
            default = (
                compatible[0] if compatible else next((k for k, v in detected.items() if v), "kiro")
            )
            if len(compatible) == 1:
                answer = compatible[0]
                output_fn("IA compatível selecionada automaticamente: " + ASSISTANTS[answer])
            else:
                answer = (
                    input_fn(
                        f"Qual IA você já usa? [kiro / codex / claude-code / claude-desktop; Enter={default}]: "
                    )
                    .strip()
                    .lower()
                )
            if answer in {"c", "cancelar"}:
                raise EOFError()
            state["assistant"] = answer or default
        report = inspect_environment(assistant=state["assistant"])
        if report["blockers"]:
            state["assistant"] = None
            raise SetupError(" ".join(report["blockers"]))
        state["report"] = report
        output_fn(
            "Pré-verificação local aprovada. Teste completo Windows/Linux/WSL ainda depende da matriz publicada."
        )

    def components():
        try:
            state["vault"] = SecureVault()
        except Exception:
            raise SetupError(
                "Cofre seguro indisponível. Configure SecretService (Linux/WSL) ou WinVault (Windows); não há armazenamento plaintext."
            )
        for path in (paths.config, paths.data, paths.logs):
            path.mkdir(parents=True, exist_ok=True, mode=0o700)
        output_fn("Runtime isolado e cofre reconhecidos. Nenhum modelo iniciado.")

    def kiro_login():
        if state["assistant"] != "kiro":
            output_fn(
                "Use o login/assinatura existentes em "
                + ASSISTANTS[state["assistant"]]
                + ". O Documenta Works não acessa senha, chave de API ou tokens dessa IA. O guia final mostra como conectar e conferir o MCP; nenhuma conversa será aberta automaticamente."
            )
            return
        status = subprocess.run(["kiro-cli", "whoami"], capture_output=True, text=True, timeout=20)
        if status.returncode:
            output_fn("É necessário login oficial do Kiro. O aplicativo não coleta sua senha.")
            if input_fn("Executar kiro-cli login? [s/N]: ").strip().lower() != "s":
                raise SetupError("Login pendente; repita esta etapa depois.")
            if subprocess.run(["kiro-cli", "login"]).returncode:
                raise SetupError("Login Kiro não concluído.")

    def google():
        from .oauth_provision import read_client, import_client, normalize_path

        output_fn(
            "Permissões somente leitura: metadados do Drive e conteúdo de Google Docs. A restrição às pastas é aplicada pelo Documenta Works, não pelo consentimento OAuth. Trechos consultados são enviados à IA escolhida. Use aplicativo desktop aprovado pela TI."
        )
        filename = paths.config / "google-oauth-client.json"
        if filename.exists() or filename.is_symlink():
            output_fn(
                "Configuração OAuth corporativa encontrada. Você só precisa conectar sua própria conta."
            )
        else:
            chosen = input_fn("Caminho da configuração OAuth desktop aprovada (c cancelar): ")
            if chosen.strip().lower() == "c":
                raise SetupError("Conexão cancelada. Use c no menu para sair.")
            filename = normalize_path(chosen)
        expected = input_fn(
            "Conta Google esperada (e-mail, apenas conferência; não será gravado): "
        ).strip()
        if not expected:
            raise SetupError("Informe a conta esperada para evitar conectar a conta errada.")
        try:
            config = read_client(filename)
            import_client(filename, paths)
            auth = authenticate(config, state["vault"], expected_account=expected)
            state["auth"] = auth
            state["api"] = DriveClient(load_credentials(state["vault"], auth["credential_ref"]))
        except Exception:
            raise SetupError(
                "Google não conectado. Confira aplicativo aprovado, conta, navegador, rede e cofre."
            ) from None

    def root():
        shared = []
        if hasattr(state["api"], "shared_folders"):
            try:
                shared = state["api"].shared_folders(limit=20)
            except Exception:
                shared = []
        output_fn("Opções rápidas: digite 'tudo' (Meu Drive + Compartilhados) ou 'compartilhados' (todos de Compartilhados comigo).")
        if shared:
            output_fn("Pastas recentes em 'Compartilhados comigo':")
            for idx, folder in enumerate(shared, 1):
                output_fn(f"  {idx}) {folder['name']} ({folder['id']})")
        choice = input_fn(
            "Link ou ID da pasta autorizada (ou 'tudo', 'compartilhados', número acima): "
            if shared
            else "Link ou ID da pasta autorizada (ou 'tudo' / 'compartilhados'): "
        ).strip()
        if shared and choice.isdigit() and 1 <= int(choice) <= len(shared):
            choice = shared[int(choice) - 1]["id"]
        rid, key = parse_root(choice)
        if key:
            state["api"].resource_keys = {rid: key}
        item = state["api"].get(rid)
        if item.get("mimeType") != FOLDER or item.get("trashed"):
            raise SetupError("A raiz precisa ser uma pasta acessível, fora da lixeira.")
        context = dict(state["auth"], root_id=rid, schemaVersion=1)
        if key:
            ref = "resource-" + context_key(context["account_id"], rid)
            state["vault"].put(ref, key.encode())
            context["resource_key_ref"] = ref
        state["context"] = context
        state["data_dir"] = paths.data / "contexts" / context_key(context["account_id"], rid)
        output_fn("Pasta autorizada selecionada. Atalhos não serão seguidos.")

    def sync():
        result = sync_inventory(
            state["api"],
            state["context"],
            state["data_dir"],
            progress=lambda p: output_fn(
                f"Pastas lidas: {p['folders']} · arquivos: {p['files']} · pendentes: {p['pending']}"
            ),
        )
        if result["status"] != "complete":
            raise SetupError(
                "Coleta incompleta; contexto anterior continua ativo. Verifique rede/permissões e repita."
            )
        output_fn(f"Inventário completo: {result['files']} arquivo(s). Conteúdo não aberto.")

    def profile():
        if state["assistant"] != "kiro":
            state["integration"] = prepare_integration(
                state["assistant"], paths, Path(sys.executable)
            )
            output_fn(
                "Arquivos e guia preparados, sem alterar configurações pessoais: "
                + state["integration"].get(
                    "guide", state["integration"].get("agentConfig", "integração global")
                )
            )
            return
        from .global_integration import install_global

        result = install_global(
            "kiro", paths, Path(sys.executable), kiro_version=state["report"]["kiro_version"]
        )
        target = Path(result["agentConfig"])
        validate_profile(target, scope="user")
        from .assistants import remove_integration_exports

        remove_integration_exports(paths, only={"kiro"})
        state["profile"] = target

    def mcp():
        from .global_integration import registered_mcp

        entry = (
            registered_mcp(state["assistant"], paths)
            if state["assistant"] != "claude-desktop"
            else None
        )
        result = (
            probe_mcp(command=entry["command"], args=entry["args"])
            if entry
            else probe_mcp(config=paths.config / "config.json")
        )
        if not result["ok"]:
            raise SetupError(result["message"])

    def finish():
        state["context"].update(
            assistant=state["assistant"],
            assistant_status="profile_validated" if state["assistant"] == "kiro" else "prepared",
            integration_scope="workspace" if state["assistant"] == "claude-desktop" else "user",
            assistant_mode=state["report"].get("assistant_mode", "cli"),
        )
        atomic_json(paths.config / "config.json", state["context"])
        output_fn(
            "Drive e MCP preparados. Use: documenta-works doctor --online · documenta-works sync. Exemplo: Onde encontro o kickoff de <cliente da sua pasta>? A busca verifica acesso; não lê conteúdo nem confirma contratos."
        )
        if state["assistant"] == "kiro":
            output_fn("Abra com documenta-works chat (ação explícita; pode consumir créditos).")
        else:
            output_fn(
                "Conclua a conexão na sua IA seguindo "
                + state["integration"].get(
                    "guide", state["integration"].get("agentConfig", "integração global")
                )
                + ". Sessão do provedor ainda não validada; não é uma integração homologada automaticamente."
            )

    return run_steps(
        [
            ("Verificar computador", preflight),
            ("Validar componentes e cofre", components),
            ("Conferir login da IA existente", kiro_login),
            ("Conectar seu Google Drive", google),
            ("Escolher a pasta", root),
            ("Sincronizar inventário", sync),
            ("Configurar e validar agente", profile),
            ("Testar comunicação MCP, sem modelo", mcp),
            ("Concluir e instruções de uso", finish),
        ],
        input_fn,
        output_fn,
    )
