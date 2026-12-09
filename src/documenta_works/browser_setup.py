"""Temporary loopback onboarding, no remote API or generic filesystem endpoints."""

import argparse
import json
import os
import secrets
import subprocess
import sys
import threading
import time
from .browser_launcher import open_browser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlsplit

from .folder_names import NameCache, is_placeholder
from .paths import resolve_paths, context_key, atomic_json
from . import __version__
from .request_audit import RequestJournal
from .error_reports import SETTINGS_FILE, notify_error, report_account, reports_enabled


OAUTH_GUIDANCE = {
    "scope_mismatch": "Na tela do Google, marque TODAS as caixinhas de permissão (ver arquivos do Drive, Docs, Planilhas, Apresentações) antes de clicar em Continuar/Permitir.",
    "cancelled_or_invalid_callback": "A janela do Google foi fechada ou a permissão foi negada. Tente de novo e clique em Permitir.",
    "account_mismatch": "Você entrou com uma conta diferente do e-mail informado no passo 2.",
    "no_refresh_token": "O Google não liberou a renovação do acesso. Tente de novo e aceite todas as permissões.",
    "identity_unconfirmed": "Não foi possível confirmar sua conta Google. Tente de novo.",
    "invalid_client_config": "A configuração de acesso do Google está incompleta ou inválida. Revise os passos anteriores.",
    "vault_unavailable": "O cofre seguro do computador (Gerenciador de Credenciais do Windows ou SecretService) está indisponível ou recusou a operação. Tente de novo; se repetir, peça ajuda à TI.",
    "vault_locked": "O cofre seguro do sistema está bloqueado. Desbloqueie o chaveiro da sessão e clique em Conferir acesso novamente; sua credencial salva foi preservada.",
    "token_revoked": "A autorização com o Google expirou ou foi revogada. Reconecte sua conta Google em Configurações.",
    "refresh_tls_error": "Falha SSL/TLS ao renovar o acesso com o Google (possível proxy corporativo). Sua credencial salva foi preservada; confira o proxy ou certificado com a TI e tente novamente.",
    "refresh_timeout": "Tempo esgotado ao renovar o acesso com o Google. Confira sua internet ou VPN e clique em Conferir acesso novamente; sua credencial salva foi preservada.",
    "refresh_network_unavailable": "Sem conexão com o Google para renovar o acesso agora. Confira internet, VPN ou proxy e clique em Conferir acesso novamente; sua credencial salva foi preservada.",
    "browser_cancelled": "O navegador não foi aberto. Tente de novo.",
}
OAUTH_FALLBACK = "A entrada com a conta Google não foi concluída. Escolha a conta de trabalho e termine a autorização na janela do navegador. Se o problema continuar, peça ajuda à TI."


def oauth_help(error):
    return OAUTH_GUIDANCE.get(getattr(error, "code", ""), OAUTH_FALLBACK)


class SetupUIError(RuntimeError):
    pass


def quiet_run(args, **kwargs):
    if sys.platform == "win32":
        kwargs.setdefault("creationflags", getattr(subprocess, "CREATE_NO_WINDOW", 0))
    return subprocess.run(args, **kwargs)


class SetupController:
    def __init__(self, paths=None, defaults=None, resume=False):
        self.paths = paths or resolve_paths()
        self.agent_context_provided = bool(defaults)
        self.defaults = dict(defaults or {})
        self.lock = threading.RLock()
        self.busy = False
        self.worker = None
        self.auth = None
        self.api = None
        self.vault = None
        self.reuse_root = False
        self.ready = False
        self.error = False
        self.message = "Conecte sua conta para escolher uma pasta."
        self.command = ""
        self.oauth_url = ""
        self.launch_mode = "cli"
        self.last_collection = {}
        self.diagnostic_checks = []
        self.integration_probes = {}
        self.shared_folders = []
        self.selected_folders = []
        self.folder_names = NameCache()
        self.name_api = None
        self.selection_owner = ""
        self.folder_browser = {
            "folders": [],
            "nextPageToken": None,
            "parent": "root",
            "source": "mine",
            "revision": 0,
        }
        self.sync_progress = {
            "active": False,
            "rootName": "",
            "folders": 0,
            "files": 0,
            "pending": 0,
            "currentFolder": "",
            "recentFolders": [],
        }
        self.semantic_progress = {}
        self.saved_semantic_documents = 0
        self.saved_semantic_pending = 0
        self.saved_semantic_eligible = 0
        self.saved_scope = ""
        self.external_ai_ready = False
        self._refreshing_names = False
        self.resume_mode = resume
        self._read_saved_state()
        self.restore_folder_selection(keep_existing=True)
        try:
            from .preflight import runtime_check

            runtime = runtime_check()
            if not runtime["ok"]:
                self.error = True
                self.message = runtime["message"]
        except Exception:
            pass

    @staticmethod
    def _scope_kind(context):
        if not isinstance(context, dict):
            return ""
        if context.get("root_ids"):
            return "specific"
        return {
            "all_drive": "all",
            "all_shared": "shared",
            "root": "root",
        }.get(context.get("root_id", ""), "specific" if context.get("root_id") else "")

    def ready_for_direct_chat(self):
        from .config import read_config

        try:
            saved = self.paths.config / "config.json"
            pending = self.paths.config / "pending-sync.json"
            if not saved.is_file() or pending.is_file():
                return False
            context = read_config(saved)
            directory = (
                self.paths.data
                / "contexts"
                / context_key(context["account_id"], context["root_id"])
            )
            inv_path = directory / "inventory_latest.json"
            sem_path = directory / "semantic-index.enc"
            if not inv_path.is_file() or not sem_path.is_file() or sem_path.stat().st_size == 0:
                return False
            snapshot = json.loads(inv_path.read_text(encoding="utf-8"))
            return (
                snapshot.get("complete") is True
                and snapshot.get("accountId") == context["account_id"]
                and snapshot.get("rootId") == context["root_id"]
            )
        except (OSError, ValueError, KeyError, TypeError):
            return False

    def _read_saved_state(self):
        from .config import read_config

        try:
            pending = self.paths.config / "pending-sync.json"
            saved = self.paths.config / "config.json"
            context = read_config(saved if saved.is_file() else pending)
            self.saved_scope = self._scope_kind(context)
            ids = context.get("root_ids", [])
            self.selected_folders = [
                {"id": rid, "name": context.get("root_names", {}).get(rid, rid)} for rid in ids
            ]
            self.defaults.setdefault("assistant", context.get("assistant", "codex"))
            if pending.is_file():
                self.message = "Há uma coleta pendente salva. Clique em Retomar coleta para continuar sem refazer as pastas concluídas."
            filename = (
                self.paths.data
                / "contexts"
                / context_key(context["account_id"], context["root_id"])
                / "inventory_latest.json"
            )
            if not filename.exists():
                filename = filename.with_name("candidate.json")
            snapshot = json.loads(filename.read_text(encoding="utf-8"))
            self.last_collection = {
                "collectedAt": snapshot.get("collectedAt"),
                "complete": snapshot.get("complete") is True,
                "accessChecked": False,
            }
            if self.resume_mode and self.api is None and saved.is_file() and not pending.is_file():
                self.message = "Sua configuração está salva. Vamos conferir o acesso às pastas."
        except (ValueError, OSError, KeyError):
            pass

    def _launch_instructions(self, assistant, mode="cli"):
        self.launch_mode = mode
        self.command = {
            "kiro": "kiro-cli chat --agent documenta-works --agent-engine v2 --require-mcp-startup",
            "claude-code": "claude --agent documenta-works",
            "codex": "codex",
        }.get(assistant, "Abra sua IA e use o agente documenta-works.")
        if assistant == "codex" and mode == "desktop":
            self.command = "Abra qualquer projeto no aplicativo Codex e peça: use o agente documenta-works para localizar um documento."

    def mark(self, message):
        with self.lock:
            self.message = message

    def restore_folder_selection(self, account=None, keep_existing=False):
        from .folder_selection import load
        from .drive import DriveError

        try:
            owner, folders = load(self.paths, account)
        except (OSError, ValueError, KeyError, TypeError, DriveError):
            self.mark("Não foi possível ler as pastas escolhidas que estavam salvas. Tente de novo; se continuar, abra 'Ferramentas para a TI' e envie o resultado para a TI.")
            return
        with self.lock:
            same_account = not self.selection_owner or self.selection_owner == owner
            self.selection_owner = owner
            if folders is not None or not keep_existing or not same_account:
                self.selected_folders = [
                    {"id": f["id"], "name": f["name"], "value": f["id"]}
                    for f in folders or []
                ]

    def _with_real_names(self, items):
        """Troca rotulos-padrao ("Pasta por link · id") pelo nome real; falha mantem o rotulo."""
        api = self.api
        if api is None or not isinstance(items, list):
            return items
        from .folder_scope import parse_selection

        resolved = []
        for item in items:
            try:
                if isinstance(item, dict) and is_placeholder(item.get("name")):
                    folder_id = parse_selection([item["value"]])[0][0]
                    name = self.folder_names.resolve(api, folder_id)
                    item = dict(item, name=name) if name else item
            except (ValueError, KeyError, TypeError, IndexError):
                pass
            resolved.append(item)
        return resolved

    def _name_api(self, folder_ids):
        """Cliente para ler nomes: o da sessao ou, sem conexao (ex.: Conversa), um so de leitura com a credencial salva."""
        with self.lock:
            if self.api is not None:
                return self.api
            if self.name_api is not None:
                return self.name_api
        try:
            from .config import read_config
            from .drive import DriveClient
            from .folder_selection import resource_keys
            from .oauth import load_credentials
            from .vault import SecureVault

            config = read_config(self.paths.config / "config.json")
            vault = SecureVault()
            keys = resource_keys(self.paths, config["account_id"], folder_ids, vault)
            api = DriveClient(load_credentials(vault, config["credential_ref"]), resource_keys=keys)
        except Exception:
            return None
        with self.lock:
            self.name_api = api
        return api

    def _refresh_selected_names(self):
        """Resolve nomes de selecoes antigas em segundo plano (nunca bloqueia GET /status)."""
        with self.lock:
            if self.busy or self._refreshing_names:
                return
            pending = [f for f in self.selected_folders if is_placeholder(f["name"])]
            if not pending:
                return
            self._refreshing_names = True

        def resolve_in_background():
            try:
                api = self._name_api([f["id"] for f in pending])
                if api is None:
                    return
                updated = {f["id"]: f["name"] for f in self.folder_names.apply(api, pending)}
                with self.lock:
                    self.selected_folders = [
                        dict(f, name=updated[f["id"]])
                        if is_placeholder(f["name"]) and f["id"] in updated
                        else f
                        for f in self.selected_folders
                    ]
            except Exception:
                pass
            finally:
                with self.lock:
                    self._refreshing_names = False

        threading.Thread(target=resolve_in_background, daemon=True).start()

    def switch_assistant(self, assistant):
        """Switch the active AI assistant without asking for email or re-running Google OAuth."""
        from .assistants import detect_assistants
        from .config import read_config

        labels = {"codex": "Codex", "claude-code": "Claude Code", "kiro": "Kiro"}
        if assistant not in labels:
            raise SetupUIError("Selecione uma ferramenta de IA válida (Codex, Claude Code ou Kiro).")
        with self.lock:
            if self.busy:
                raise SetupUIError("Aguarde a tarefa atual concluir antes de trocar a ferramenta de IA.")
            updated_files = False
            for name in ("config.json", "pending-sync.json"):
                path = self.paths.config / name
                if path.is_file():
                    try:
                        data = read_config(path)
                    except Exception:
                        continue
                    data["assistant"] = assistant
                    atomic_json(path, data)
                    updated_files = True
            if self.auth is not None:
                self.auth["assistant"] = assistant
            self.defaults["assistant"] = assistant
            self._launch_instructions(assistant, mode=self.launch_mode or "cli")
            detected = detect_assistants()
            available = bool(detected.get(assistant))
            self.error = False
            if available:
                self.message = (
                    f"Ferramenta de IA alterada para {labels[assistant]}. "
                    "Sua conta Google e suas pastas foram mantidas sem precisar reconectar."
                )
            else:
                self.message = (
                    f"Ferramenta de IA alterada para {labels[assistant]} (conta Google e pastas mantidas). "
                    f"Atenção: {labels[assistant]} não foi detectado neste computador."
                )
            return {
                "saved": True,
                "assistant": assistant,
                "available": available,
                "persisted": updated_files,
            }

    def save_folder_selection(self, items, owner=None):
        from .folder_selection import account_key, save
        from .drive import DriveError

        items = self._with_real_names(items)
        with self.lock:
            if self.busy:
                raise SetupUIError("Aguarde a etapa atual antes de salvar a seleção.")
            if self.auth is None or self.api is None:
                raise SetupUIError("Conecte sua conta Google antes de salvar pastas.")
            expected = account_key(self.auth["account_id"])
            if owner is not None and owner != expected:
                raise SetupUIError("A conta mudou. Confira a seleção antes de salvar.")
            try:
                self.selection_owner, folders = save(
                    self.paths, self.auth["account_id"], items, self.vault
                )
            except (ValueError, DriveError):
                raise SetupUIError("Use links de pastas do Drive ou IDs válidos, até 100 pastas.") from None
            self.selected_folders = [
                {"id": f["id"], "name": f["name"], "value": f["id"]} for f in folders
            ]
            return {"saved": True}

    def status(self):
        from .desktop_oauth import read_client
        from .assistants import detect_assistants
        from .global_integration import integration_presence
        from .preflight import platform_name

        self._refresh_selected_names()
        try:
            read_client(self.paths.config / "google-oauth-client.json")
            configured_client = True
        except Exception:
            configured_client = False
        with self.lock:
            local_ready = bool(
                self.api is not None
                and self.reuse_root
                and self.last_collection.get("accessChecked")
            )
            pending_sync = (self.paths.config / "pending-sync.json").is_file()
            return {
                "appVersion": __version__,
                "setupDefaults": dict(self.defaults),
                "agentContextProvided": self.agent_context_provided,
                "busy": self.busy,
                "connected": self.api is not None,
                "configured": (self.paths.config / "config.json").is_file(),
                "emailReportsEnabled": reports_enabled(self.paths),
                "pendingSync": pending_sync,
                "oauthReady": configured_client,
                "ready": self.ready,
                "localReady": local_ready,
                "readyForChat": self.ready_for_direct_chat(),
                "savedScope": self.saved_scope,
                "savedAssistant": (self.auth or {}).get("assistant") or self.defaults.get("assistant") or "codex",
                "externalAiReady": self.external_ai_ready,
                "reuseRoot": self.reuse_root,
                "manualInventoryAvailable": bool(
                    local_ready and self._pending_matches_scope(self.auth)
                ),
                "error": self.error,
                "message": self.message,
                "command": self.command,
                "oauthUrl": self.oauth_url,
                "launchMode": self.launch_mode,
                "lastCollection": dict(self.last_collection),
                "diagnosticChecks": list(self.diagnostic_checks),
                "integrationPresence": {
                    name: integration_presence(name, self.paths, self.integration_probes.get(name))
                    for name in ("codex", "claude-code", "kiro")
                },
                "runtimeEnvironment": platform_name(),
                "sharedFolders": list(self.shared_folders),
                "selectedFolders": list(self.selected_folders),
                "selectionOwner": self.selection_owner,
                "folderBrowser": dict(self.folder_browser),
                "syncProgress": dict(self.sync_progress),
                "semanticProgress": self.semantic_progress_status(),
                "savedSemanticDocuments": self.saved_semantic_documents,
                "savedSemanticPending": self.saved_semantic_pending,
                "savedSemanticEligible": self.saved_semantic_eligible,
                "resumeMode": self.resume_mode,
                "assistants": detect_assistants(),
            }

    def remember_mcp_probe(self, assistant, entry, result):
        with self.lock:
            self.integration_probes[assistant] = {
                "entry": dict(entry) if entry else None,
                "ok": bool(result.get("ok")),
                "checkedAt": time.time(),
            }

    def start(self, action, preserve_ready=False, action_name="configure"):
        from .request_audit import SETUP_ACTIONS

        if action_name not in SETUP_ACTIONS:
            raise ValueError("Ação de configuração inválida.")
        with self.lock:
            if self.busy:
                return False
            self.busy, self.error = True, False
            if not preserve_ready:
                self.ready, self.command = False, ""
            self.message = "Preparando esta etapa. Aguarde..."

        def task():
            ticket = None
            journal = RequestJournal(self.paths.logs / "requests")
            outcome = "failed"
            error_code = "none"
            reason = None
            oauth_phase = None
            drive_reason = None
            try:
                ticket = journal.begin("configure", "setup-ui")
                action()
                outcome = "ok"
            except SetupUIError as error:
                error_code = "configuration"
                with self.lock:
                    self.error, self.message = True, str(error)
            except Exception as error:
                from .assistants import IntegrationPreserved
                from .drive import DriveError, drive_error_help
                from .oauth import AuthError, OAuthPhase
                from .request_audit import OAUTH_REASONS
                from .vault import VAULT_HELP, VaultError

                error_code = (
                    "vault"
                    if isinstance(error, VaultError)
                    else "oauth"
                    if isinstance(error, AuthError)
                    else "drive"
                    if isinstance(error, DriveError)
                    else "timeout"
                    if isinstance(error, TimeoutError)
                    else "permission"
                    if isinstance(error, PermissionError)
                    else "network"
                    if isinstance(error, ConnectionError)
                    else "configuration"
                    if isinstance(error, (ValueError, FileNotFoundError))
                    else "unexpected"
                )
                drive_guidance = ""
                if isinstance(error, DriveError):
                    drive_reason, drive_guidance = drive_error_help(error)
                if isinstance(error, AuthError):
                    if error.code in OAUTH_REASONS and error.code != "provider_failure":
                        reason = error.code
                    elif not isinstance(getattr(error, "phase", None), OAuthPhase):
                        reason = "provider_failure"
                with self.lock:
                    self.error = True
                    reference = ticket["record"]["requestId"] if ticket else "indisponível"
                    vault_reason = VAULT_HELP.get(
                        getattr(error, "code", "unavailable"),
                        VAULT_HELP["unavailable"],
                    )
                    help_text = {
                        "vault": f"{vault_reason} Não copie tokens nem use arquivo aberto como alternativa.",
                        "oauth": oauth_help(error),
                        "drive": f"({drive_reason}) {drive_guidance}",
                        "configuration": (
                            f"Configuração da IA preservada: {error}."
                            if isinstance(error, IntegrationPreserved)
                            else "Você pode tentar novamente ou informar esta referência à TI."
                        ),
                    }.get(
                        error_code, "Você pode tentar novamente ou informar esta referência à TI."
                    )
                    if (
                        action_name == "connect"
                        and isinstance(error, AuthError)
                        and isinstance(getattr(error, "phase", None), OAuthPhase)
                    ):
                        oauth_phase = error.phase
                        step = {
                            OAuthPhase.PREPARATION: "preparar a conexão",
                            OAuthPhase.BROWSER: "abrir o Google no navegador",
                            OAuthPhase.CALLBACK_WAIT: "aguardar o retorno do navegador",
                            OAuthPhase.CALLBACK_VALIDATION: "validar o retorno do navegador",
                            OAuthPhase.TOKEN_EXCHANGE: "trocar o código pelo token no Google",
                            OAuthPhase.TOKEN_VALIDATION: "validar as permissões e a renovação do acesso",
                            OAuthPhase.DRIVE_IDENTITY: "consultar a identidade da conta no Google Drive",
                            OAuthPhase.ACCOUNT_MATCH: "conferir se a conta corresponde ao e-mail informado",
                            OAuthPhase.VAULT_WRITE: "salvar a credencial no cofre do sistema",
                            OAuthPhase.CREDENTIAL_LOAD: "carregar a credencial do cofre do sistema",
                        }[oauth_phase]
                        help_text = f"Falha ao {step} ({oauth_phase}). {help_text}"
                    self.message = (
                        f"Não foi possível concluir a etapa {action_name}. "
                        f"Diagnóstico: {error_code}. Referência: {reference}. " + help_text
                    )
            finally:
                if ticket:
                    try:
                        journal.finish(
                            ticket,
                            outcome,
                            diagnostic={
                                "action": action_name,
                                "errorCode": error_code,
                                **({"reason": reason} if reason else {}),
                                **({"oauthPhase": oauth_phase.value} if oauth_phase else {}),
                                **({"driveReason": drive_reason} if drive_reason else {}),
                            },
                        )
                    except Exception:
                        with self.lock:
                            self.error = True
                            self.message = "Falha no registro local. Verifique espaço e permissões antes de continuar."
                else:
                    with self.lock:
                        self.error = True
                        self.message = "Registro local indisponível. Nenhuma ação foi executada."
                with self.lock:
                    self.busy = False
                if outcome == "failed" and action_name != "email-reports":
                    notify_error(self.paths, action_name, error_code)

        self.worker = threading.Thread(target=task, daemon=True)
        self.worker.start()
        return True

    def configure_client(self, config):
        from .oauth_provision import import_client_data

        result = import_client_data(config, self.paths)
        self.mark(result["message"])

    def configure_email_reports(self, enabled):
        from .desktop_oauth import read_client
        from .oauth import AuthError, authenticate
        from .vault import SecureVault

        account = report_account(self.paths)
        destination = self.paths.config / SETTINGS_FILE
        if enabled is False:
            atomic_json(destination, {})
            self.mark("Avisos de erro por e-mail desativados.")
            return
        if enabled is not True or not account:
            raise SetupUIError("Configure a busca com sua conta Google primeiro.")
        client = read_client(self.paths.config / "google-oauth-client.json")
        try:
            auth = authenticate(
                client, SecureVault(), expected_account=account,
                browser=self.show_google_login, error_reports=True,
            )
        except AuthError as error:
            if error.code == "scope_mismatch":
                raise SetupUIError("Autorize o envio de e-mails e a verificação da conta Google.") from None
            raise
        finally:
            with self.lock:
                self.oauth_url = ""
        if not isinstance(auth.get("sender"), str) or "@" not in auth["sender"]:
            raise SetupUIError("O Google não retornou o e-mail da conta autorizada.")
        atomic_json(destination, auth)
        self.mark("Avisos de erro por e-mail ativados.")

    def connect(self, email, assistant):
        from .desktop_oauth import read_client
        from .oauth import authenticate, load_credentials
        from .vault import SecureVault
        from .drive import DriveClient

        if (
            not isinstance(email, str)
            or "@" not in email
            or len(email) > 254
            or any(c.isspace() for c in email)
        ):
            raise SetupUIError("Informe o e-mail da conta que você usará no Google.")
        self.mark(
            "Conferindo sua IA no computador e, quando necessário, no WSL. Nenhum login foi iniciado."
        )
        self.check_assistant(assistant)
        config = read_client(self.paths.config / "google-oauth-client.json")
        vault = SecureVault()
        self.mark(
            "Abrindo o Google. Escolha sua conta e autorize no navegador; estamos aguardando a conclusão."
        )
        try:
            auth = authenticate(
                config, vault, expected_account=email, browser=self.show_google_login
            )
        finally:
            with self.lock:
                self.oauth_url = ""
        api = DriveClient(load_credentials(vault, auth["credential_ref"]))
        shared = []
        if hasattr(api, "shared_folders"):
            try:
                shared = api.shared_folders(limit=50)
            except Exception:
                shared = []
        with self.lock:
            self.auth, self.api, self.vault = auth, api, vault
            self.shared_folders = shared
            self.selected_folders = []
            self.folder_browser = {
                "folders": [],
                "nextPageToken": None,
                "parent": "root",
                "source": "mine",
                "revision": self.folder_browser["revision"] + 1,
            }
            self.reuse_root, self.ready = False, False
            self.message = (
                "Conta conectada. Escolha uma pasta compartilhada na lista ou cole o link da pasta que deseja consultar."
                if shared
                else "Conta conectada. Agora informe a pasta que deseja consultar."
            )
        self.restore_folder_selection(auth["account_id"])

    def show_google_login(self, url):
        parsed = urlsplit(url)
        if (
            parsed.scheme != "https"
            or parsed.hostname != "accounts.google.com"
            or parsed.username
            or parsed.password
            or parsed.fragment
            or parsed.path not in {"/o/oauth2/auth", "/o/oauth2/v2/auth"}
        ):
            raise SetupUIError(
                "O endereço de login Google não foi validado. Confira a configuração da TI."
            )
        with self.lock:
            self.oauth_url = url
            self.message = (
                "Clique em Continuar login no Google. A conta será aberta a partir deste navegador."
            )
        return True

    def check_assistant(self, assistant):
        from .preflight import inspect_environment

        if assistant not in {"kiro", "codex", "claude-code"}:
            raise SetupUIError("Selecione Kiro, Codex ou Claude Code.")
        report = inspect_environment(assistant=assistant, runner=quiet_run)
        if report["blockers"]:
            raise SetupUIError(
                "Não foi possível preparar "
                + {"codex": "o Codex", "claude-code": "o Claude Code", "kiro": "o Kiro"}[assistant]
                + ": "
                + " ".join(report["blockers"])
            )
        return report

    def restore_saved_on_open(self):
        if (
            self.resume_mode and not self.agent_context_provided and not self.error
            and (self.paths.config / "config.json").is_file()
        ):
            self.start(lambda: self.restore(resume_pending=False), action_name="restore")

    def _pending_matches_scope(self, context):
        from .config import read_config

        pending = self.paths.config / "pending-sync.json"
        if not pending.is_file():
            return True
        try:
            saved = read_config(pending)
            return bool(context and all(saved[key] == context[key] for key in ("account_id", "root_id")))
        except (OSError, ValueError, KeyError, AttributeError):
            return False

    def restore(self, *, resume_pending=True):
        from .config import read_config, load_service
        from .vault import SecureVault

        with self.lock:
            self.api, self.ready, self.command = None, False, ""
        pending = self.paths.config / "pending-sync.json"
        resume_collection = resume_pending and pending.is_file()
        config_path = pending if resume_collection else self.paths.config / "config.json"
        if not resume_collection:
            self.mark("Conferindo acesso às pastas da coleta salva...")
        context = read_config(config_path)
        service = load_service(config_path)
        if resume_collection:
            from .drive import DriveError, FOLDER, drive_error_help

            try:
                if service.api.identity() != context["account_id"]:
                    raise DriveError("account_mismatch")
                root = service.api.get(context["root_id"])
                if root.get("mimeType") != FOLDER or root.get("trashed"):
                    raise DriveError("root_unavailable")
            except DriveError as error:
                code, guidance = drive_error_help(error)
                raise SetupUIError(
                    f"Não foi possível validar a coleta pendente ({code}). {guidance} O progresso salvo foi preservado."
                ) from None
            except Exception:
                raise SetupUIError(
                    "Não foi possível validar a coleta pendente. Confira conta, acesso e rede; progresso salvo foi preservado."
                ) from None
            with self.lock:
                self.auth, self.api, self.vault = context, service.api, SecureVault()
                self.reuse_root = True
            self.restore_folder_selection(context["account_id"], keep_existing=True)
            self.mark("Retomando a coleta salva; pastas concluídas serão mantidas.")
            return self.sync("", context.get("assistant", "codex"))
        status = service.status()
        if status.get("status") != "ok":
            drive_reason = status.get("driveReason")
            if drive_reason:
                from .drive import drive_error_help

                code, guidance = drive_error_help(drive_reason)
                raise SetupUIError(
                    f"Não foi possível validar o acesso ao Google Drive ({code}). {guidance}"
                )
            raise SetupUIError(
                "Não foi possível validar a conta e a pasta existentes. Reconecte o Google."
            )
        from .global_integration import registered_mcp
        from .doctor import probe_mcp

        self.mark("Conferindo o conector registrado na sua IA. Nenhuma nova varredura será feita.")
        entry = registered_mcp(context.get("assistant", "codex"), self.paths)
        probe = probe_mcp(command=entry["command"], args=entry["args"]) if entry else {"ok": False}
        self.remember_mcp_probe(context.get("assistant", "codex"), entry, probe)
        global_ready = bool(entry and probe["ok"])
        semantic = status.get("semanticIndex") or {}
        vault = SecureVault()
        with self.lock:
            self.auth, self.api, self.vault = context, service.api, vault
            self.reuse_root = True
            self.saved_scope = self._scope_kind(context)
            self.last_collection = {
                "collectedAt": status.get("collectedAt"),
                "complete": status.get("complete") is True,
                "accessChecked": True,
            }
            self.external_ai_ready = global_ready
            self.ready = global_ready
            self.saved_semantic_documents = semantic.get("documents", 0) if semantic.get("ready") else 0
            self.saved_semantic_pending = int(semantic.get("pendingDocuments") or 0)
            self.saved_semantic_eligible = int(semantic.get("eligibleDocuments") or 0)
            if self.ready:
                self._launch_instructions(
                    context.get("assistant", "codex"), context.get("assistant_mode", "cli")
                )
            self.message = (
                "Acesso conferido. Você pode usar sua busca salva ou atualizar quando quiser."
                if self.ready
                else "Acesso conferido. Você já pode usar a conversa aqui; para usar em outra IA externa, confira Ferramentas para a TI."
            )
            if pending.is_file():
                self.message += " Há uma coleta pendente salva; clique em Retomar coleta para continuar."
            elif status.get("complete") is not True:
                self.message += " Coleta incompleta: a busca cobre apenas os dados já coletados."
        self.restore_folder_selection(context["account_id"], keep_existing=True)

    def diagnose(self, assistant):
        self.mark(
            "Conferindo a instalação da IA e do conector local. Nenhum login ou modelo será iniciado."
        )
        checks = []
        try:
            from .preflight import runtime_check

            checks.append(runtime_check())
        except Exception:
            checks.append(
                {
                    "label": "Dependências do runtime",
                    "ok": False,
                    "message": "Não foi possível verificar as dependências do Python em uso.",
                }
            )
        try:
            from .preflight import inspect_environment

            environment = inspect_environment(assistant=assistant, runner=quiet_run)
            checks.append(
                {
                    "label": "Aplicativo de IA",
                    "ok": not environment["blockers"],
                    "message": " ".join(environment["blockers"]) or "Disponível no ambiente atual.",
                }
            )
        except Exception:
            checks.append(
                {
                    "label": "Aplicativo de IA",
                    "ok": False,
                    "message": "Não foi possível verificar a IA neste processo. Confira o ambiente e o PATH.",
                }
            )
        entry = None
        try:
            from .global_integration import global_status, registered_mcp

            integration = global_status(assistant, self.paths)
            entry = registered_mcp(assistant, self.paths)
            checks.append(
                {
                    "label": "Agente e MCP globais",
                    "ok": integration["configured"],
                    "message": "Arquivos globais verificados."
                    if integration["configured"]
                    else "Use Preparar minha IA; arquivos pessoais ou alterados serão preservados.",
                }
            )
        except Exception:
            checks.append(
                {
                    "label": "Agente e MCP globais",
                    "ok": False,
                    "message": "Não foi possível validar os arquivos globais. Preserve os arquivos existentes e consulte a ajuda da TI.",
                }
            )
        try:
            from .doctor import probe_mcp

            mcp = (
                probe_mcp(command=entry["command"], args=entry["args"])
                if entry
                else {
                    "ok": False,
                    "message": "Runtime registrado na IA ausente ou não verificado; confira a instalação global.",
                }
            )
            checks.append({"label": "Conector local", "ok": mcp["ok"], "message": mcp["message"]})
            self.remember_mcp_probe(assistant, entry, mcp)
        except Exception:
            self.remember_mcp_probe(assistant, entry, {"ok": False})
            checks.append(
                {
                    "label": "Conector local",
                    "ok": False,
                    "message": "Falha ao verificar o processo MCP. Nenhum login ou modelo foi iniciado.",
                }
            )
        try:
            from .vault import diagnose_vault

            vault_info = diagnose_vault(probe=False)
            checks.append(
                {
                    "label": "Cofre seguro",
                    "ok": vault_info["ok"],
                    "message": vault_info["message"],
                }
            )
        except Exception:
            checks.append(
                {
                    "label": "Cofre seguro",
                    "ok": False,
                    "message": "Cofre nativo indisponível neste ambiente. Windows usa WinVault; Linux/WSL precisa de SecretService funcional. Preparar a IA não instala um cofre.",
                }
            )
        with self.lock:
            self.diagnostic_checks = checks
            self.message = "Verificação concluída. A conexão dentro da sua IA ainda deve ser conferida no próprio aplicativo."

    def repair_integration(self, assistant):
        from .assistants import IntegrationPreserved
        from .global_integration import install_global, registered_mcp
        from .preflight import runtime_check, validate_mcp_python
        from .profiles import ProfileError, validate_profile
        from .config import read_config
        from .doctor import probe_mcp

        runtime = runtime_check()
        if not runtime["ok"]:
            raise SetupUIError(runtime["message"])
        report = self.check_assistant(assistant)
        self.mark(
            "Verificando se o assistente está pronto antes de atualizar sua IA..."
        )
        mcp_ready = validate_mcp_python(sys.executable, self.paths.config / "config.json")
        if not mcp_ready["ok"]:
            raise SetupUIError(mcp_ready["message"])
        self.mark(
            "Preparando o agente e o conector globais. Seus outros ajustes da IA serão preservados."
        )
        try:
            result = install_global(assistant, self.paths, kiro_version=report.get("kiro_version"))
            if assistant == "kiro":
                validate_profile(result["agentConfig"], runner=quiet_run, scope="user")
        except IntegrationPreserved as error:
            raise SetupUIError(
                f"A configuração existente da sua IA foi preservada sem alterações: {error}. Revise o arquivo de configuração da IA ou peça ajuda à TI."
            ) from None
        except ProfileError as error:
            raise SetupUIError(f"Não foi possível validar o perfil do Kiro: {error}") from None
        entry = registered_mcp(assistant, self.paths)
        registered_probe = (
            probe_mcp(command=entry["command"], args=entry["args"]) if entry else {"ok": False}
        )
        self.remember_mcp_probe(assistant, entry, registered_probe)
        if not entry or not registered_probe["ok"]:
            raise SetupUIError(
                "O assistente não respondeu ao teste de início. Tente de novo; se continuar, abra 'Ferramentas para a TI' e envie o resultado para a TI."
            )
        filename = self.paths.config / "config.json"
        if filename.exists():
            context = read_config(filename)
            context.update(
                assistant=assistant,
                assistant_mode=report.get("assistant_mode", "cli"),
                integration_scope="user",
                assistant_status="prepared",
            )
            atomic_json(filename, context)
            with self.lock:
                if self.auth:
                    self.auth.update(context)
        self.mark(
            "O assistente foi preparado e testado. Nenhuma conversa foi iniciada."
        )

    def list_shared(self):
        if self.api is None or not hasattr(self.api, "shared_folders"):
            raise SetupUIError("Conecte sua conta Google antes de listar pastas compartilhadas.")
        self.mark("Consultando pastas em 'Compartilhados comigo'...")
        shared = self.api.shared_folders(limit=50)
        with self.lock:
            self.shared_folders = shared
            self.message = (
                f"{len(shared)} pasta(s) encontrada(s) em 'Compartilhados comigo'. Selecione na lista ou cole o link."
                if shared
                else "Nenhuma pasta raiz listada em 'Compartilhados comigo'. Cole o link ou ID da pasta."
            )

    def browse(self, parent="root", source="mine", page_token=None):
        if self.api is None or self.auth is None:
            raise SetupUIError("Conecte sua conta Google antes de escolher pastas.")
        from .drive import DriveError, drive_error_help

        try:
            if self.api.identity() != self.auth["account_id"]:
                raise DriveError("account_mismatch")
            page = self.api.browse_folders(parent=parent, source=source, page_token=page_token)
        except DriveError as error:
            code, guidance = drive_error_help(error)
            raise SetupUIError(f"Não foi possível listar as pastas ({code}). {guidance}") from None
        except (ValueError, TypeError):
            raise SetupUIError(
                "Não foi possível listar as pastas. Confira acesso e rede e tente novamente."
            ) from None
        with self.lock:
            self.folder_browser = dict(
                page, parent=parent, source=source, revision=self.folder_browser["revision"] + 1
            )
            self.message = "Pastas carregadas. Clique para escolher; apenas navegar não muda as pastas escolhidas."

    def semantic_progress_status(self):
        with self.lock:
            p = dict(self.semantic_progress)
            if p:
                now = time.monotonic() if p.get("active") else p.get("finishedAt", time.monotonic())
                p["elapsedSeconds"] = max(0, int(now - p.pop("startedAt")))
                p["secondsSinceUpdate"] = max(0, int(now - p.pop("updatedAt")))
                p.pop("finishedAt", None)
            return p

    def _refresh_semantic_inventory(self, service, progress):
        from .sync import sync_inventory

        progress(dict(phase="refreshing_inventory"))
        result = sync_inventory(
            service.api, service.context, service.index.data_dir, baseline=True,
            progress=lambda _: progress(dict(phase="refreshing_inventory")),
        )
        return result["status"] == "complete"

    def _ensure_local_model(self, progress):
        from .local_embeddings import EmbeddingError, model_ready, prepare_local_model

        model_dir = self.paths.data / "models"
        try:
            if model_ready(model_dir):
                return
            progress(dict(phase="downloading_model"))
            self.mark(
                "Baixando o modelo local de busca inteligente (~120 MB, feito apenas na primeira vez)..."
            )
            prepare_local_model(model_dir)
        except EmbeddingError as error:
            guidance = {
                "model_tls_error": "Falha SSL/TLS ao baixar o modelo local de busca em huggingface.co (possível proxy corporativo). Peça à TI para liberar ou configurar o certificado.",
                "model_timeout": "Tempo esgotado ao baixar o modelo local de busca (huggingface.co). Confira sua internet ou VPN e tente novamente.",
                "model_network_unavailable": "Não foi possível conectar a huggingface.co para baixar o modelo local de busca. Confira internet, VPN ou proxy e tente novamente.",
                "model_unsafe_path": "A pasta de modelos locais usa um link simbólico recusado por segurança. Peça ajuda à TI.",
            }.get(
                error.code,
                f"Não foi possível baixar ou validar o modelo local de busca ({error.code}). Confira internet, acesso a huggingface.co e espaço em disco e tente novamente.",
            )
            raise SetupUIError(guidance) from None

    def prepare_semantic_index(self, automatic=False):
        from .config import load_service
        from .semantic_context import SemanticContext

        with self.lock:
            self.semantic_progress = dict(active=True, phase="starting", startedAt=time.monotonic(),
                                          updatedAt=time.monotonic(), processed=0, total=None)
        def progress(event):
            with self.lock:
                self.semantic_progress.update(event, updatedAt=time.monotonic())
        self.mark("Preparando a busca por assunto no seu computador. Acompanhe o progresso no painel.")
        try:
            service = load_service(self.paths.config / "config.json")
            if isinstance(getattr(service, "semantic", None), SemanticContext):
                self._ensure_local_model(progress)
            result = service.prepare_context_index(100, progress=progress)
            if (
                result.get("status") in {"model_missing", "model_incompatible"}
                or (result.get("failureReasons") or {}).get("model_missing")
            ):
                self._ensure_local_model(progress)
                result = service.prepare_context_index(100, progress=progress)
            # A failed document does not block the rest of the scope. Stop when a
            # whole batch has no successful documents, or the remaining count
            # stops decreasing (for example, a document changing repeatedly).
            batches = 1
            auto_deadline = time.monotonic() + 86400
            previous_pending = None
            refreshed_inventory = False
            while (automatic and result.get("status") == "partial"
                   and batches < 5000 and time.monotonic() < auto_deadline):
                reasons = result.get("failureReasons") or {}
                if not refreshed_inventory and (reasons.get("stale_inventory") or reasons.get("not_found")):
                    refreshed_inventory = True
                    if self._refresh_semantic_inventory(service, progress):
                        previous_pending = None
                        result = service.prepare_context_index(100, progress=progress)
                        batches += 1
                        continue
                pending = result.get("pendingDocuments")
                if (result.get("processed", 0) <= result.get("failures", 0)
                        or (pending is not None and previous_pending is not None
                            and pending >= previous_pending)):
                    break
                previous_pending = pending
                progress(dict(phase="continuing", batch=batches + 1,
                              **{k: result[k] for k in ("indexedDocuments", "pendingDocuments", "failures", "failureReasons") if k in result}))
                result = service.prepare_context_index(100, progress=progress)
                batches += 1
            status = result.get("status")
            progress({k: result[k] for k in ("processed", "indexedDocuments", "pendingDocuments", "failures", "failureReasons") if k in result})
            if status == "docs_api_disabled":
                raise SetupUIError("O Google Docs está bloqueado para este aplicativo. Peça à TI para liberar o acesso e tente de novo.")
            if status in {"sheets_api_disabled", "slides_api_disabled", "content_authorization_required", "semantic_index_limit"}:
                raise SetupUIError(result.get("message") or "Não foi possível continuar a preparação do índice semântico.")
            if status == "access_unverified" and result.get("driveReason"):
                from .drive import drive_error_help

                code, guidance = drive_error_help(result.get("driveReason"))
                raise SetupUIError(f"Falha no Google Drive ({code}): {guidance}")
            if status in {"semantic_index_unavailable", "model_missing", "model_mismatch"}:
                raise SetupUIError(result.get("message") or "Confira o modelo local e tente novamente. O progresso anterior está salvo.")
            if status == "semantic_index_locked":
                raise SetupUIError("A preparação da busca já está em andamento em outra janela, ou foi interrompida antes. Feche o Documenta Works, abra de novo e tente outra vez. Se continuar, peça ajuda à TI.")
            if status not in {"complete", "partial"}:
                raise SetupUIError("Não foi possível preparar a busca por assunto. Tente de novo; se continuar, abra 'Ferramentas para a TI' e envie o resultado para a TI.")
            progress(dict(phase=status))
            with self.lock:
                if "indexedDocuments" in result:
                    self.saved_semantic_documents = int(result["indexedDocuments"] or 0)
                if "pendingDocuments" in result:
                    self.saved_semantic_pending = int(result["pendingDocuments"] or 0)
                    self.saved_semantic_eligible = self.saved_semantic_documents + self.saved_semantic_pending
                elif status == "complete":
                    self.saved_semantic_pending = 0
                self.message = ("Índice semântico pronto. Abra o chat e pergunte sobre seus documentos."
                                if status == "complete" else
                                "A busca por assunto foi preparada só em parte. Alguns documentos ainda faltam. Tente de novo; se continuar, abra 'Ferramentas para a TI' e envie o resultado para a TI.")
        except Exception:
            progress(dict(phase="error"))
            raise
        finally:
            with self.lock:
                self.semantic_progress.update(active=False, finishedAt=time.monotonic())

    def sync(self, root, assistant, full=False):
        from .drive import parse_root, FOLDER
        from .sync import sync_inventory
        from .assistants import prepare_integration
        from .profiles import validate_profile
        from .doctor import probe_mcp
        from .folder_scope import base_api, parse_selection, selection_id, SelectedFolders

        if self.api is None or self.auth is None:
            raise SetupUIError("Conecte sua conta Google antes de escolher a pasta.")
        reuse_update = bool(not root and self.reuse_root)
        if reuse_update:
            if not self._pending_matches_scope(self.auth):
                raise SetupUIError("Há uma coleta pendente de outras pastas. Use Retomar coleta antes de atualizar este conjunto.")
            root = self.auth.get("root_ids", self.auth["root_id"])
            assistant = self.auth.get("assistant", assistant)
        skip_external_integration = False
        try:
            report = self.check_assistant(assistant)
        except SetupUIError:
            if not reuse_update:
                raise
            skip_external_integration = True
            report = {"blockers": [], "assistant_mode": self.auth.get("assistant_mode", "cli")}
        raw_api = base_api(self.api)
        keys = dict(getattr(raw_api, "resource_keys", {}))
        roots = None
        if isinstance(root, list):
            roots, supplied_keys = parse_selection(root)
            from .folder_selection import resource_keys

            try:
                keys.update(resource_keys(self.paths, self.auth["account_id"], roots, self.vault))
            except (ValueError, OSError):
                pass
            keys.update(supplied_keys)
            rid = selection_id(roots)
        else:
            from .drive import DriveError

            try:
                rid, resource_key = parse_root(root)
            except (ValueError, DriveError):
                raise SetupUIError(
                    "Link ou ID de pasta do Google Drive inválido. Escolha uma pasta na lista ou cole o link completo."
                ) from None
            if resource_key:
                keys[rid] = resource_key
        raw_api.resource_keys = keys
        integration_only = (
            not full and self.auth.get("sync_stage") == "integration" and self.auth.get("root_id") == rid
        )
        context = {k: self.auth[k] for k in ("account_id", "credential_ref")}
        context.update(root_id=rid, schemaVersion=1)
        if roots:
            context["root_ids"] = roots
        api = SelectedFolders(raw_api, context) if roots else raw_api
        if not reuse_update:
            with self.lock:
                self.semantic_progress = {}
                self.saved_semantic_documents = 0
                self.saved_semantic_pending = 0
                self.saved_semantic_eligible = 0
        self.mark("Conferindo acesso à pasta escolhida...")
        if api.identity() != context["account_id"]:
            raise SetupUIError("A conta Google não corresponde à configuração atual.")
        item = api.get(rid)
        if item.get("mimeType") != FOLDER or item.get("trashed"):
            raise SetupUIError("Selecione uma pasta acessível, fora da lixeira.")
        root_name = item.get("name", rid)
        if roots:
            context["root_names"] = {root: api.get(root).get("name", root) for root in roots}
        with self.lock:
            self.sync_progress = {
                "active": True,
                "rootName": root_name,
                "folders": 0,
                "files": 0,
                "pending": 1,
                "currentFolder": root_name,
                "recentFolders": [root_name],
            }
        for selected_id in roots or [rid]:
            if selected_id in keys:
                reference = "resource-" + context_key(context["account_id"], selected_id)
                self.vault.put(reference, keys[selected_id].encode())
                if roots:
                    context.setdefault("resource_key_refs", {})[selected_id] = reference
                else:
                    context["resource_key_ref"] = reference
        directory = self.paths.data / "contexts" / context_key(context["account_id"], rid)
        context["assistant"] = assistant
        atomic_json(self.paths.config / "pending-sync.json", context)
        with self.lock:
            self.auth, self.api, self.reuse_root = context, api, True

        def on_progress(p):
            current_label = p.get("currentFolder") or root_name
            with self.lock:
                recent = list(self.sync_progress.get("recentFolders", []))
                if current_label and (not recent or recent[-1] != current_label):
                    recent.append(current_label)
                    recent = recent[-6:]
                self.sync_progress = {
                    "active": True,
                    "rootName": root_name,
                    "folders": p.get("folders", 0),
                    "files": p.get("files", 0),
                    "pending": p.get("pending", 0),
                    "currentFolder": current_label,
                    "mode": p.get("mode", "full"),
                    "recentFolders": recent,
                }
                if p.get("mode") == "incremental":
                    self.message = "Conferindo alterações desde a última atualização, sem percorrer todas as pastas..."
                elif p.get("mode") == "baseline":
                    self.message = "Preparando a primeira base incremental. Esta coleta estabelece o marcador das próximas atualizações..."
                else:
                    self.message = f"Lendo pasta '{current_label}': {p.get('folders', 0)} pasta(s) e {p.get('files', 0)} arquivo(s) mapeados ({p.get('pending', 0)} na fila)..."

        try:
            result = None
            if integration_only:
                try:
                    snapshot = json.loads((directory / "inventory_latest.json").read_text(encoding="utf-8"))
                    if (
                        snapshot.get("complete") is True
                        and snapshot.get("accountId") == context["account_id"]
                        and snapshot.get("rootId") == rid
                    ):
                        result = {"status": "complete"}
                except (ValueError, OSError):
                    pass
            if integration_only and result is None:
                raise SetupUIError(
                    "Não foi possível usar a lista de documentos já salva. Nada novo foi buscado. Tente de novo ou atualize a lista de documentos."
                )
            if result is None:
                kwargs = {"progress": on_progress, "auto_resume": True}
                if full:
                    kwargs["baseline"] = True
                    kwargs["reset_baseline"] = True
                result = sync_inventory(
                    api,
                    context,
                    directory,
                    **kwargs,
                )
        finally:
            with self.lock:
                self.sync_progress["active"] = False
                self.sync_progress["pending"] = 0
        if result["status"] not in {"complete", "partial"}:
            from .drive import DRIVE_ERROR_GUIDANCE, drive_error_help

            reason = result.get("reason")
            if isinstance(reason, str) and reason in DRIVE_ERROR_GUIDANCE:
                code, guidance = drive_error_help(reason)
                raise SetupUIError(
                    f"Falha no Google Drive ({code}): {guidance} Progresso salvo; a lista anterior continua valendo. Clique em Retomar coleta quando resolver."
                )
            raise SetupUIError(
                "Progresso salvo. Alguns documentos ainda faltam; a lista anterior continua valendo. Clique em Retomar coleta para continuar. Se aparecer limite de acesso ou permissão negada, peça ajuda à TI."
            )
        partial = result["status"] == "partial"
        if partial and {"folder_unavailable", "item_unavailable"}.intersection(result.get("errors", [])):
            notify_error(self.paths, "sync", "drive")
        pending_context = dict(context, sync_stage="collection" if partial else "integration")
        atomic_json(self.paths.config / "pending-sync.json", pending_context)
        with self.lock:
            self.auth = pending_context
        global_ready = False
        if not skip_external_integration:
            from .assistants import IntegrationPreserved
            from .profiles import ProfileError

            self.mark("Preparando a conexão com sua IA...")
            try:
                if assistant == "kiro":
                    from .global_integration import install_global

                    integration = install_global(
                        "kiro", self.paths, sys.executable, kiro_version=report["kiro_version"]
                    )
                    validate_profile(integration["agentConfig"], runner=quiet_run, scope="user")
                    from .assistants import remove_integration_exports

                    remove_integration_exports(self.paths, only={"kiro"})
                else:
                    integration = prepare_integration(assistant, self.paths)
            except IntegrationPreserved as error:
                raise SetupUIError(
                    f"A lista de documentos foi coletada, mas a configuração existente da sua IA foi preservada sem alterações: {error}. Revise o arquivo da IA ou abra 'Ferramentas para a TI'."
                ) from None
            except ProfileError as error:
                raise SetupUIError(
                    f"A lista de documentos foi coletada, mas não foi possível validar o perfil do Kiro: {error}"
                ) from None
            from .global_integration import registered_mcp

            entry = registered_mcp(assistant, self.paths)
            registered_probe = (
                probe_mcp(command=entry["command"], args=entry["args"]) if entry else {"ok": False}
            )
            self.remember_mcp_probe(assistant, entry, registered_probe)
            global_ready = bool(entry and registered_probe["ok"])
            if not global_ready:
                if not reuse_update:
                    raise SetupUIError("O assistente não respondeu. Tente de novo; se continuar, abra 'Ferramentas para a TI' e envie o resultado para a TI.")
        context.update(
            assistant=assistant,
            assistant_status="profile_validated" if assistant == "kiro" else "prepared",
            integration_scope="user",
            assistant_mode=report.get("assistant_mode", "cli"),
        )
        atomic_json(self.paths.config / "config.json", context)
        if not partial:
            (self.paths.config / "pending-sync.json").unlink(missing_ok=True)
        executable = {
            "kiro": "kiro-cli chat --agent documenta-works --agent-engine v2 --require-mcp-startup",
            "codex": "codex",
            "claude-code": "claude --agent documenta-works",
        }[assistant]
        with self.lock:
            self.auth = context
            self.api = api
            self.reuse_root = True
            self.external_ai_ready = global_ready
            self.ready = global_ready
            self.launch_mode = report.get("assistant_mode", "cli")
            if self.ready:
                self.command = (
                    "Abra seu projeto no Codex e peça: use o agente documenta-works para localizar um documento."
                    if self.launch_mode == "desktop"
                    else executable
                )
            self.message = (
                "Sua busca está pronta. Abra sua ferramenta de IA e confirme a conexão quando ela pedir."
                if self.ready
                else "Lista de documentos atualizada. Você já pode usar a conversa aqui; para outra IA externa, confira Ferramentas para a TI."
            )
            self._read_saved_state()
            self.last_collection["accessChecked"] = True
            if partial:
                self.message = (
                    "Sua busca está pronta com a coleta incompleta. Resultados podem estar ausentes; "
                    "o último inventário completo, quando existente, continua em uso. "
                    "Clique em Retomar coleta para continuar."
                )

        if not partial:
            try:
                self.prepare_semantic_index(automatic=True)
            except SetupUIError as error:
                raise SetupUIError(
                    f"A lista de documentos foi atualizada, mas a busca por assunto ainda não ficou pronta: {error}"
                ) from None
            except Exception:
                raise SetupUIError("A lista de documentos foi atualizada, mas a busca por assunto ainda não ficou pronta. Confira o painel e tente de novo pelo botão de preparar a busca na Visão geral.") from None


def make_server(controller, chat_controller=None):
    from .setup_page import PAGE
    from .chat_controller import ChatController, ChatError
    from .chat_page import PAGE as CHAT_PAGE

    chat = chat_controller
    chat_lock = threading.Lock()

    def current_chat():
        nonlocal chat
        with chat_lock:
            if chat is None:
                chat = ChatController(paths=controller.paths)
            return chat

    session = secrets.token_urlsafe(32)

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def reply(self, code, payload, html=False):
            body = payload.encode() if html else json.dumps(payload).encode()
            self.send_response(code)
            self.send_header(
                "Content-Type", "text/html; charset=utf-8" if html else "application/json"
            )
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Referrer-Policy", "no-referrer")
            self.send_header(
                "Content-Security-Policy",
                "default-src 'none'; script-src 'nonce-"
                + session
                + "'; style-src 'nonce-"
                + session
                + "'; connect-src 'self'; img-src 'self' data:; base-uri 'none'; form-action 'none'; frame-ancestors 'none'",
            )
            self.end_headers()
            self.wfile.write(body)

        def valid_host(self):
            return self.headers.get("Host") == f"127.0.0.1:{self.server.server_port}"

        def do_GET(self):
            if not self.valid_host():
                return self.reply(403, {"error": "host"})
            self.server.last_activity = time.monotonic()
            prefix = "/" + session + "/"
            if self.path == prefix:
                return self.reply(200, PAGE.replace("__SESSION__", session), True)
            if self.path == prefix + "status":
                return self.reply(200, controller.status())
            if self.path == prefix + "chat/":
                return self.reply(200, CHAT_PAGE.replace("__SESSION__", session), True)
            if self.path == prefix + "chat/status":
                return self.reply(200, current_chat().status())
            if self.path == prefix + "chat/close-check":
                with chat_lock:
                    active_chat = chat
                if active_chat is None:
                    return self.reply(200, {"hasUnsavedChanges": False, "busy": False})
                return self.reply(200, active_chat.close_check())
            parsed_get = urlsplit(self.path)
            if parsed_get.path == prefix + "chat/documents":
                params = parse_qs(parsed_get.query, keep_blank_values=True, max_num_fields=8)
                query = params.get("q", [""])[0]
                return self.reply(200, current_chat().suggest_documents(query))
            self.reply(404, {"error": "not_found"})

        def do_POST(self):
            origin = f"http://127.0.0.1:{self.server.server_port}"
            if (
                not self.valid_host()
                or self.headers.get("Origin") != origin
                or self.headers.get("X-Documenta-Session") != session
            ):
                return self.reply(403, {"error": "origin"})
            self.server.last_activity = time.monotonic()
            actions = {
                "chat/send",
                "chat/more",
                "chat/cancel",
                "chat/clear",
                "chat/save",
                "chat/load",
                "chat/delete",
                "index",
                "configure",
                "connect",
                "restore",
                "sync",
                "close",
                "diagnose",
                "repair",
                "shared",
                "browse",
                "selection",
                "assistant",
                "email-reports",
            }
            action = self.path.removeprefix("/" + session + "/")
            if self.path != "/" + session + "/" + action or action not in actions:
                return self.reply(404, {"error": "not_found"})
            try:
                length = int(self.headers.get("Content-Length", "0"))
                if (
                    not 0 < length <= 65536
                    or self.headers.get("Content-Type") != "application/json"
                ):
                    return self.reply(400, {"error": "body"})
                data = json.loads(self.rfile.read(length))
                if not isinstance(data, dict):
                    raise ValueError()
            except (ValueError, UnicodeError):
                return self.reply(400, {"error": "body"})
            if action.startswith("chat/"):
                try:
                    target = current_chat()
                    if action == "chat/send":
                        send_kwargs = {}
                        if data.get("fileIds") is not None:
                            send_kwargs["file_ids"] = data.get("fileIds")
                        if data.get("folderIds") is not None:
                            send_kwargs["folder_ids"] = data.get("folderIds")
                        if data.get("mentions") is not None:
                            send_kwargs["mentions"] = data.get("mentions")
                        target.send(data.get("message"), **send_kwargs)
                    elif action == "chat/more":
                        target.load_more(data.get("messageId"))
                    elif action == "chat/cancel":
                        target.cancel()
                    elif action == "chat/clear":
                        target.clear()
                    elif action == "chat/save":
                        summary = target.save_chat(data.get("title"))
                        return self.reply(200, {"saved": True, "chat": summary})
                    elif action == "chat/load":
                        target.load_saved_chat(data.get("chatId"))
                        return self.reply(200, {"loaded": True})
                    elif action == "chat/delete":
                        target.delete_saved_chat(data.get("chatId"))
                        return self.reply(200, {"deleted": True})
                    return self.reply(202, {"accepted": True})
                except ChatError as error:
                    code = 409 if error.code in {"busy", "history_limit", "closed"} else 404 if error.code == "saved_chat_not_found" else 422
                    return self.reply(code, {"error": error.code})
                except Exception:
                    notify_error(controller.paths, "chat", "chat_unavailable")
                    return self.reply(500, {"error": "chat_unavailable"})
            if action == "assistant":
                try:
                    result = controller.switch_assistant(data.get("assistant"))
                except SetupUIError as error:
                    return self.reply(409, {"error": str(error)})
                except Exception:
                    return self.reply(500, {"error": "Não foi possível alterar a ferramenta de IA agora."})
                return self.reply(200, result)
            if action == "selection":
                try:
                    result = controller.save_folder_selection(data.get("folders"), data.get("owner"))
                except SetupUIError as error:
                    return self.reply(409, {"error": str(error)})
                except Exception:
                    return self.reply(500, {"error": "Não foi possível salvar a seleção local. Tente novamente antes de fechar."})
                return self.reply(200, result)
            if action == "close":
                if controller.busy:
                    return self.reply(409, {"error": "busy"})
                try:
                    self.reply(200, {"accepted": True})
                    self.wfile.flush()
                finally:
                    self.server.closed_by_user.set()
                return
            jobs = {
                "index": lambda: controller.prepare_semantic_index(automatic=True),
                "configure": lambda: controller.configure_client(data.get("config")),
                "connect": lambda: controller.connect(data.get("email"), data.get("assistant")),
                "email-reports": lambda: controller.configure_email_reports(data.get("enabled")),
                "restore": controller.restore,
                "sync": lambda: controller.sync(data.get("root", ""), data.get("assistant"), full=bool(data.get("full"))),
                "diagnose": lambda: controller.diagnose(data.get("assistant")),
                "repair": lambda: controller.repair_integration(data.get("assistant")),
                "shared": controller.list_shared,
                "browse": lambda: controller.browse(
                    data.get("parent", "root"), data.get("source", "mine"), data.get("pageToken")
                ),
            }
            if controller.start(
                jobs[action],
                preserve_ready=(
                    action in {"diagnose", "shared", "browse", "index", "email-reports"}
                    or (action == "sync" and not data.get("root"))
                ),
                action_name=action,
            ):
                return self.reply(202, {"accepted": True})
            self.reply(409, {"error": "busy"})

    class LocalServer(ThreadingHTTPServer):
        def server_close(self):
            if chat is not None:
                chat.close()
            super().server_close()

    server = LocalServer(("127.0.0.1", 0), Handler)
    server.session = session
    server.closed_by_user = threading.Event()
    server.last_activity = time.monotonic()
    server.daemon_threads = True
    return server


def preparation_active(controller):
    return bool(controller.semantic_progress.get("active") or controller.sync_progress.get("active"))


def serve_until_idle(server, controller, idle_seconds, clock=time.monotonic):
    """Serve requests; idle limit resets on preparation or HTTP activity (None = stay open)."""
    if idle_seconds is None:
        while not server.closed_by_user.is_set():
            server.handle_request()
        return
    deadline = clock() + idle_seconds
    last_seen = getattr(server, "last_activity", None)
    while not server.closed_by_user.is_set():
        now = clock()
        activity = getattr(server, "last_activity", None)
        if preparation_active(controller) or (activity is not None and activity != last_seen):
            last_seen = activity
            deadline = now + idle_seconds
        elif now >= deadline:
            return
        server.handle_request()


def main(argv=None):
    parser = argparse.ArgumentParser(description="Configuração visual local do Documenta Works")
    parser.add_argument("--no-browser", action="store_true")
    parser.add_argument("--chat", action="store_true", help="Abrir conversa local com Kiro; nenhum prompt é enviado ao abrir.")
    parser.add_argument(
        "--resume",
        action="store_true",
        help="Retomar dados salvos; não autentica nem sincroniza automaticamente.",
    )
    parser.add_argument("--context", help="JSON temporário com os campos já conhecidos pela IA.")
    parser.add_argument(
        "--consume-context",
        action="store_true",
        help="Remover apenas documenta-works-setup.json validado após leitura.",
    )
    args = parser.parse_args(argv)
    if args.consume_context and not args.context:
        parser.error("--consume-context exige --context")
    defaults = {}
    if args.context:
        from .setup_context import load_context

        try:
            defaults = load_context(args.context, consume=args.consume_context)
        except ValueError as error:
            print(str(error), flush=True)
            return 1
    controller = SetupController(defaults=defaults, resume=args.resume)
    server = make_server(controller)
    controller.restore_saved_on_open()
    server.timeout = 0.5
    url = f"http://127.0.0.1:{server.server_port}/{server.session}/"
    if args.chat:
        url += "chat/"
    print("Configuração local: " + url, flush=True)
    print(
        "Mantenha este processo aberto. O chat fica disponível por até 12 horas; Ctrl+C encerra."
        if args.chat else "Mantenha este processo aberto. A página fica disponível por até 30 minutos; Ctrl+C encerra.",
        flush=True,
    )
    if not args.no_browser:
        try:
            if not open_browser(url):
                print("Abra o link acima no navegador deste computador.", flush=True)
        except Exception:
            print(
                "Não foi possível abrir o navegador automaticamente. Use o link acima.", flush=True
            )
    try:
        idle_limit = (
            None
            if os.environ.get("DOCUMENTA_DESKTOP_APP") == "1"
            else (43200 if args.chat else 1800)
        )
        serve_until_idle(server, controller, idle_limit)
    except KeyboardInterrupt:
        return 130
    finally:
        server.server_close()
    return 0 if controller.ready else 130


if __name__ == "__main__":
    raise SystemExit(main())
