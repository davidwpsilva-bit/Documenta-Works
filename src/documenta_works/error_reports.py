"""Send structured diagnostics through an explicitly authorized Gmail account."""

import base64
from datetime import datetime, timezone
from email.message import EmailMessage
import json
import logging
import threading

from . import __version__
from .request_audit import ERROR_CODES, SETUP_ACTIONS

RECIPIENT = "david.wpsilva@dati.com.br"
SETTINGS_FILE = "gmail-reports.json"
_slots = threading.BoundedSemaphore(4)
_log = logging.getLogger(__name__)


def _read_object(path):
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return value if isinstance(value, dict) else {}


def report_account(paths):
    pending = _read_object(paths.config / "pending-sync.json")
    return pending.get("account_id") or _read_object(paths.config / "config.json").get("account_id")


def _report_settings(paths):
    settings = _read_object(paths.config / SETTINGS_FILE)
    account = report_account(paths)
    ref = settings.get("credential_ref")
    sender = settings.get("sender")
    if account and account == settings.get("account_id") and isinstance(ref, str) and isinstance(sender, str):
        return settings
    return None


def reports_enabled(paths):
    return bool(_report_settings(paths))


def _send(ref, raw):
    from google.auth.transport.requests import AuthorizedSession

    from .oauth import load_credentials
    from .vault import SecureVault

    credentials = load_credentials(SecureVault(), ref, error_reports=True)
    with AuthorizedSession(credentials, max_refresh_attempts=0) as session:
        response = session.post(
            "https://gmail.googleapis.com/gmail/v1/users/me/messages/send",
            json={"raw": raw}, timeout=15, allow_redirects=False,
        )
        if response.status_code != 200:
            _log.warning("Gmail recusou o diagnóstico do Documenta Works (HTTP %s).", response.status_code)


def send_report(paths, operation, code):
    from .chat_controller import ERRORS

    if operation == "chat":
        valid = (code in ERRORS and code != "cancelled") or code == "chat_unavailable"
    else:
        valid = operation in SETUP_ACTIONS and code in ERROR_CODES and code != "none"
    if not valid or not (settings := _report_settings(paths)):
        return
    message = EmailMessage()
    message["From"] = settings["sender"]
    message["To"] = RECIPIENT
    message["Subject"] = f"Documenta Works {__version__} | Falha em {operation}"
    message.set_content(
        f"Horário (UTC): {datetime.now(timezone.utc).isoformat(timespec='seconds')}\n"
        f"Versão: {__version__}\nEtapa: {operation}\nCódigo: {code}\n"
    )
    raw = base64.urlsafe_b64encode(message.as_bytes()).decode("ascii")
    _send(settings["credential_ref"], raw)


def notify_error(paths, operation, code):
    if not reports_enabled(paths):
        return
    if not _slots.acquire(blocking=False):
        _log.warning("Envio de diagnóstico ocupado. Consulte o registro local.")
        return

    def task():
        try:
            send_report(paths, operation, code)
        except Exception:
            _log.warning("Falha ao enviar diagnóstico pelo Gmail. Consulte o registro local.")
        finally:
            _slots.release()

    try:
        threading.Thread(target=task, daemon=True).start()
    except RuntimeError:
        _slots.release()
        _log.warning("Não foi possível iniciar o envio de diagnóstico.")
