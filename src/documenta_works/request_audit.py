"""Local operational records. Never accepts prompts, identities, results or secrets."""

from datetime import date, datetime, timedelta, timezone
import json
from pathlib import Path
import re
import stat
import time
from uuid import UUID, uuid4

from . import __version__
from .drive import DRIVE_ERROR_GUIDANCE
from .oauth import OAuthPhase
from .paths import atomic_json, resolve_paths

OPERATIONS = {
    "chat_turn",
    "find_documents",
    "list_clients",
    "inventory_status",
    "read_document",
    "search_context",
    "prepare_context_index",
    "install",
    "update",
    "configure",
    "sync",
    "doctor",
    "other",
}
OUTCOMES = {
    "ok",
    "pending",
    "failed",
    "timeout",
    "cancelled",
    "access_unverified",
    "client_not_found",
    "not_found",
    "unknown",
}
RETENTION_DAYS = 30
SETUP_ACTIONS = {
    "index",
    "configure",
    "connect",
    "restore",
    "sync",
    "diagnose",
    "repair",
    "shared",
    "browse",
    "email-reports",
}
ERROR_CODES = {
    "timeout",
    "permission",
    "network",
    "configuration",
    "unexpected",
    "none",
    "oauth",
    "vault",
    "drive",
}
DRIVE_REASONS = set(DRIVE_ERROR_GUIDANCE)
OAUTH_REASONS = {
    "cancelled_or_invalid_callback",
    "scope_mismatch",
    "account_mismatch",
    "no_refresh_token",
    "identity_unconfirmed",
    "invalid_client_config",
    "vault_unavailable",
    "vault_locked",
    "token_revoked",
    "refresh_tls_error",
    "refresh_timeout",
    "refresh_network_unavailable",
    "browser_cancelled",
    "provider_failure",
}


def valid_diagnostic(value):
    if not isinstance(value, dict):
        return False
    allowed = {"action", "errorCode", "reason", "oauthPhase", "driveReason"}
    if not ({"action", "errorCode"} <= set(value) <= allowed):
        return False
    if not isinstance(value["action"], str) or value["action"] not in SETUP_ACTIONS:
        return False
    if not isinstance(value["errorCode"], str) or value["errorCode"] not in ERROR_CODES:
        return False
    if "reason" in value and value["reason"] not in OAUTH_REASONS:
        return False
    if "driveReason" in value and not (
        value["errorCode"] == "drive" and value["driveReason"] in DRIVE_REASONS
    ):
        return False
    if "oauthPhase" in value and not (
        value["action"] == "connect"
        and value["errorCode"] == "oauth"
        and value["oauthPhase"] in tuple(OAuthPhase)
    ):
        return False
    return True


SOURCES = {"mcp", "agent", "setup-ui", "chat-ui"}
RECORD_FIELDS = {
    "schemaVersion",
    "requestId",
    "packageVersion",
    "source",
    "selfReported",
    "operation",
    "state",
    "startedAt",
    "finishedAt",
    "durationMs",
    "outcome",
}
POLICY = """Registro obrigatório: cada chamada MCP gera um JSON operacional local automaticamente. Informe o requestId retornado quando útil. Não copie perguntas, respostas, nomes, caminhos de documentos ou credenciais para logs. Não afirme que uma conversa sem ferramenta foi registrada. Agentes de instalação com permissão de terminal devem usar record-request para pedidos fora do MCP, conforme AGENTS.md do instalador; isso é autorrelato, não comprovação automática. Não habilite shell ou novas ferramentas para contornar permissões."""


class RequestJournal:
    def __init__(self, directory=None):
        self.directory = (
            Path(directory) if directory is not None else resolve_paths().logs / "requests"
        )

    def _check(self, path):
        if path.is_symlink() or any(parent.is_symlink() for parent in path.parents):
            raise ValueError("Diretório de registro simbólico recusado.")

    def _expired(self, path, record, cutoff, now):
        if not isinstance(record, dict):
            return False
        if set(record) not in (RECORD_FIELDS, RECORD_FIELDS | {"diagnostic"}):
            return False
        if "diagnostic" in record and (
            record.get("source") != "setup-ui" or not valid_diagnostic(record["diagnostic"])
        ):
            return False
        if type(record["schemaVersion"]) is not int or record["schemaVersion"] != 1:
            return False
        if (
            record["state"] != "completed"
            or record["operation"] not in OPERATIONS
            or record["outcome"] not in OUTCOMES
        ):
            return False
        if record["source"] not in SOURCES or record["selfReported"] is not (
            record["source"] == "agent"
        ):
            return False
        if not isinstance(record["packageVersion"], str) or not re.fullmatch(
            r"\d+\.\d+\.\d+", record["packageVersion"]
        ):
            return False
        if type(record["durationMs"]) is not int or record["durationMs"] < 0:
            return False
        if str(UUID(record["requestId"])) != path.stem:
            return False
        started = datetime.fromisoformat(record["startedAt"])
        finished = datetime.fromisoformat(record["finishedAt"])
        if started.utcoffset() is None or finished.utcoffset() is None:
            return False
        return (
            started.astimezone(timezone.utc).date().isoformat() == path.parent.name
            and started <= finished <= now
            and finished < cutoff
        )

    def prune(self, now=None):
        """Only completed schema-1 records in this journal, strictly older than 30 days."""
        now = now or datetime.now(timezone.utc)
        if now.utcoffset() is None:
            raise ValueError("Data de retenção deve incluir timezone.")
        now = now.astimezone(timezone.utc)
        cutoff = now - timedelta(days=RETENTION_DAYS)
        result = {"retentionDays": RETENTION_DAYS, "deleted": 0, "preserved": 0, "failed": 0}
        self._check(self.directory)
        if not self.directory.exists():
            return result
        try:
            folders = list(self.directory.iterdir())
        except OSError:
            result["failed"] += 1
            return result
        for folder in folders:
            try:
                if folder.is_symlink() or not folder.is_dir():
                    continue
                day = date.fromisoformat(folder.name)
                if day.isoformat() != folder.name or day > cutoff.date():
                    continue
                for path in folder.iterdir():
                    try:
                        self._check(path)
                        info = path.lstat()
                        if (
                            path.suffix != ".json"
                            or not stat.S_ISREG(info.st_mode)
                            or info.st_nlink != 1
                            or info.st_size > 16384
                        ):
                            result["preserved"] += 1
                            continue
                        record = json.loads(path.read_text(encoding="utf-8"))
                        if not self._expired(path, record, cutoff, now):
                            result["preserved"] += 1
                            continue
                        self._check(path)
                        current = path.lstat()
                        if (info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns) != (
                            current.st_dev,
                            current.st_ino,
                            current.st_size,
                            current.st_mtime_ns,
                        ):
                            result["preserved"] += 1
                            continue
                        path.unlink()
                        result["deleted"] += 1
                    except FileNotFoundError:
                        pass  # Another process may have removed the same expired record.
                    except (ValueError, TypeError, KeyError, AttributeError, UnicodeError):
                        result["preserved"] += 1
                    except OSError:
                        result["failed"] += 1
            except ValueError:
                continue  # Not a journal date directory.
            except OSError:
                result["failed"] += 1
        return result

    def begin(self, operation, source):
        if operation not in OPERATIONS or source not in SOURCES:
            raise ValueError("Tipo de registro inválido.")
        now = datetime.now(timezone.utc)
        self.prune(now)
        record = {
            "schemaVersion": 1,
            "requestId": str(uuid4()),
            "packageVersion": __version__,
            "source": source,
            "selfReported": source == "agent",
            "operation": operation,
            "state": "started",
            "startedAt": now.isoformat(),
        }
        path = self.directory / now.strftime("%Y-%m-%d") / (record["requestId"] + ".json")
        self._check(path)
        if path.exists():
            raise ValueError("Identificador de registro já existe.")
        atomic_json(path, record)
        return {"path": path, "record": record, "clock": time.monotonic()}

    def finish(self, ticket, outcome, diagnostic=None):
        if diagnostic is not None and (
            ticket["record"]["source"] != "setup-ui" or not valid_diagnostic(diagnostic)
        ):
            raise ValueError("Diagnóstico inválido.")
        path = ticket["path"]
        self._check(path)
        record = dict(
            ticket["record"],
            state="completed",
            finishedAt=datetime.now(timezone.utc).isoformat(),
            durationMs=max(0, int((time.monotonic() - ticket["clock"]) * 1000)),
            outcome=outcome if outcome in OUTCOMES else "unknown",
        )
        if diagnostic is not None:
            record["diagnostic"] = dict(diagnostic)
        atomic_json(path, record)
        return record["requestId"]
