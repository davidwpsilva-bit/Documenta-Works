"""Native Google OAuth with PKCE and a single-use IPv4 loopback callback.

Only Google credentials JSON enters the vault. Returned metadata contains an
opaque Drive permission ID and a random vault reference, never tokens or email.
External dependencies are imported lazily so local diagnostics work offline.
"""

from __future__ import annotations

import hmac
import json
import logging
import math
import threading
import time
import uuid
from .browser_launcher import open_browser
from .vault import VaultError
from contextlib import contextmanager
from enum import StrEnum
from http.server import BaseHTTPRequestHandler, HTTPServer
from urllib.parse import parse_qs, urlsplit

SCOPE = "https://www.googleapis.com/auth/drive.metadata.readonly"
DOCS_SCOPE = "https://www.googleapis.com/auth/documents.readonly"
SHEETS_SCOPE = "https://www.googleapis.com/auth/spreadsheets.readonly"
SLIDES_SCOPE = "https://www.googleapis.com/auth/presentations.readonly"
LEGACY_CONTENT_SCOPES = (SCOPE, DOCS_SCOPE, SHEETS_SCOPE, SLIDES_SCOPE)
DRIVE_READONLY_SCOPE = "https://www.googleapis.com/auth/drive.readonly"
SCOPES = (*LEGACY_CONTENT_SCOPES, DRIVE_READONLY_SCOPE)
REPORT_SCOPES = (SCOPE, "https://www.googleapis.com/auth/gmail.send")
TOKEN_URI = "https://oauth2.googleapis.com/token"
AUTH_URI = "https://accounts.google.com/o/oauth2/auth"


class OAuthPhase(StrEnum):
    PREPARATION = "preparation"
    BROWSER = "browser"
    CALLBACK_WAIT = "callback_wait"
    CALLBACK_VALIDATION = "callback_validation"
    TOKEN_EXCHANGE = "token_exchange"
    TOKEN_VALIDATION = "token_validation"
    DRIVE_IDENTITY = "drive_identity"
    ACCOUNT_MATCH = "account_match"
    VAULT_WRITE = "vault_write"
    CREDENTIAL_LOAD = "credential_load"


class AuthError(RuntimeError):
    """Sanitized authentication failure: never include provider exception text.

    `code` is a short stable identifier safe for UI guidance and audit logs.
    `phase` identifies the OAuth lifecycle phase where the failure occurred.
    """

    def __init__(
        self,
        message: str = "",
        code: str = "provider_failure",
        *,
        phase: OAuthPhase | None = None,
    ):
        super().__init__(message)
        self.code = code
        self.phase = phase


@contextmanager
def _private_provider_logs():
    # requests-oauthlib logs complete token bodies at DEBUG. Suppress its
    # provider loggers only for this thread and restore filters even on failure.
    # Never change global log levels or suppress another worker's diagnostics.
    owner = threading.get_ident()

    class PrivateFilter(logging.Filter):
        def filter(self, record):
            return record.thread != owner

    names = {
        "requests_oauthlib.oauth2_session",
        "oauthlib.oauth2.rfc6749.clients.base",
        "oauthlib.oauth2.rfc6749.clients.web_application",
        "google.auth.transport.requests",
        "google.oauth2._client",
        "google.oauth2.credentials",
        "google.auth._helpers",
    }
    names.update(
        name
        for name in list(logging.Logger.manager.loggerDict)
        if name.startswith(("requests_oauthlib.", "oauthlib.", "google.auth.", "google.oauth2."))
    )
    loggers = [logging.getLogger(name) for name in names]
    guard = PrivateFilter()
    for logger in loggers:
        logger.addFilter(guard)
    try:
        yield
    finally:
        for logger in loggers:
            logger.removeFilter(guard)


def _validate_client_config(config: dict) -> None:
    from .desktop_oauth import validate_client

    try:
        validate_client(config)
    except ValueError:
        raise AuthError("Configuração OAuth desktop Google inválida.", "invalid_client_config") from None


def _make_flow(config: dict, scopes=SCOPES):
    from google_auth_oauthlib.flow import InstalledAppFlow

    return InstalledAppFlow.from_client_config(
        config, scopes=list(scopes), autogenerate_code_verifier=True
    )


class _CallbackHandler(BaseHTTPRequestHandler):
    """No callback URLs, authorization codes or provider errors in HTTP logs."""

    def log_message(self, *args):
        pass

    def do_GET(self):
        parsed = urlsplit(self.path)
        expected_host = f"127.0.0.1:{self.server.server_port}"
        if (
            parsed.path != "/"
            or parsed.scheme
            or parsed.netloc
            or self.headers.get("Host") != expected_host
        ):
            self.send_error(400, "Invalid callback")
            return
        self.server.callback_query = parsed.query
        payload = b"Authentication received. You may close this window."
        self.send_response(200)
        self.send_header("Content-Type", "text/plain; charset=utf-8")
        self.send_header("Content-Length", str(len(payload)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("Connection", "close")
        self.end_headers()
        self.wfile.write(payload)


class _LoopbackServer:
    def __enter__(self):
        self._server = HTTPServer(("127.0.0.1", 0), _CallbackHandler)
        self._server.callback_query = None
        self.redirect_uri = f"http://127.0.0.1:{self._server.server_port}/"
        return self

    def __exit__(self, *args):
        self._server.server_close()

    def wait(self, timeout: float) -> str:
        deadline = time.monotonic() + timeout
        while self._server.callback_query is None:
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                raise TimeoutError()
            self._server.timeout = min(remaining, 0.5)
            self._server.handle_request()
        return self._server.callback_query


def _state_matches(values: dict, state: str) -> bool:
    received = values.get("state", [""])
    return len(received) == 1 and hmac.compare_digest(received[0], state)


def _callback_code(query: str, state: str) -> str:
    values = parse_qs(query, keep_blank_values=True, max_num_fields=20)
    if values.get("error", [""])[0] == "access_denied" and _state_matches(values, state):
        raise AuthError(
            "Permissão negada ou janela do Google fechada. Tente novamente.",
            "cancelled_or_invalid_callback",
        )
    if (
        any(len(value) != 1 for value in values.values())
        or "error" in values
        or not values.get("code", [""])[0]
        or not hmac.compare_digest(values.get("state", [""])[0], state)
    ):
        raise AuthError("Login cancelado ou callback OAuth inválido. Tente novamente.",
            "cancelled_or_invalid_callback",
        )
    return values["code"][0]


def _read_identity(credentials) -> dict:
    from google.auth.transport.requests import AuthorizedSession

    with AuthorizedSession(credentials) as session:
        response = session.get(
            "https://www.googleapis.com/drive/v3/about",
            params={"fields": "user(permissionId,emailAddress)"},
            timeout=30,
            allow_redirects=False,
        )
        response.raise_for_status()
        return response.json()["user"]


def _check_scopes(credentials, expected=SCOPES) -> None:
    scopes = credentials.scopes
    granted = getattr(credentials, "granted_scopes", None)
    if set(scopes or ()) != set(expected) or (granted is not None and set(granted) != set(expected)):
        raise AuthError("Escopo OAuth incompatível. Reconecte com leitura de documentos Google, PDFs e arquivos Office, sem edição.", "scope_mismatch")


@_private_provider_logs()
def authenticate(
    client_config: dict, vault, expected_account: str | None = None, browser=None, timeout=180,
    *, error_reports=False,
) -> dict:
    """Authenticate without mutating anything except the supplied secure vault.

    expected_account accepts Drive permissionId or the exact authenticated email
    (case-insensitive). UI/config should retain only the returned account_id.
    browser(url) may be injected; an explicit False means cancellation.
    Timeout bounds the callback wait; Google HTTP requests have their own bounds.
    """
    phase = OAuthPhase.PREPARATION
    try:
        _validate_client_config(client_config)
        if (
            vault is None
            or not callable(getattr(vault, "put", None))
            or not callable(getattr(vault, "get", None))
        ):
            raise AuthError(
                "Cofre seguro indisponível. Configure um backend nativo suportado.",
                "vault_unavailable",
                phase=phase,
            )
        if not isinstance(timeout, (int, float)) or not math.isfinite(timeout) or timeout <= 0:
            raise AuthError(
                "Tempo limite de autenticação inválido.", "invalid_client_config", phase=phase
            )
        if expected_account is not None and (
            not isinstance(expected_account, str) or not expected_account.strip()
        ):
            raise AuthError("Conta esperada inválida.", "invalid_client_config", phase=phase)
        flow = _make_flow(client_config, REPORT_SCOPES) if error_reports else _make_flow(client_config)
        with _LoopbackServer() as server:
            flow.redirect_uri = server.redirect_uri
            options = dict(access_type="offline", prompt="consent", include_granted_scopes="false")
            if expected_account and "@" in expected_account:
                options["login_hint"] = expected_account
            url, state = flow.authorization_url(**options)
            phase = OAuthPhase.BROWSER
            opened = (
                browser(url) if browser else open_browser(url, expected_account=expected_account)
            )
            if opened is False:
                raise AuthError(
                    "Login cancelado. Abra o navegador e tente novamente.",
                    "browser_cancelled",
                    phase=phase,
                )
            phase = OAuthPhase.CALLBACK_WAIT
            query = server.wait(timeout)
            phase = OAuthPhase.CALLBACK_VALIDATION
            code = _callback_code(query, state)
            phase = OAuthPhase.TOKEN_EXCHANGE
            try:
                flow.fetch_token(code=code, timeout=30)
            except Warning:
                # oauthlib raises Warning when Google returns different scopes.
                raise AuthError(
                    "Escopo OAuth incompatível. Reconecte com leitura de documentos Google, PDFs e arquivos Office, sem edição.",
                    "scope_mismatch",
                    phase=OAuthPhase.TOKEN_VALIDATION,
                ) from None
        phase = OAuthPhase.TOKEN_VALIDATION
        credentials = flow.credentials
        _check_scopes(credentials, REPORT_SCOPES if error_reports else SCOPES)
        if not credentials.refresh_token:
            raise AuthError(
                "Autorização sem renovação disponível. Reconecte a conta.",
                "no_refresh_token",
                phase=phase,
            )
        phase = OAuthPhase.DRIVE_IDENTITY
        identity = _read_identity(credentials)
        account_id = identity.get("permissionId")
        email = identity.get("emailAddress")
        if not isinstance(account_id, str) or not account_id:
            raise AuthError(
                "Não foi possível confirmar a conta Google.",
                "identity_unconfirmed",
                phase=phase,
            )
        phase = OAuthPhase.ACCOUNT_MATCH
        if expected_account is not None and not (
            expected_account == account_id
            or (isinstance(email, str) and expected_account.casefold() == email.casefold())
        ):
            raise AuthError(
                "A conta autenticada difere da conta esperada. Reconecte a conta correta.",
                "account_mismatch",
                phase=phase,
            )
        phase = OAuthPhase.VAULT_WRITE
        ref = "google-" + uuid.uuid4().hex
        try:
            vault.put(ref, credentials.to_json().encode("utf-8"))
        except VaultError:
            raise AuthError(
                "Não foi possível gravar a credencial no cofre seguro.",
                "vault_unavailable",
                phase=phase,
            ) from None
        result = {"account_id": account_id, "credential_ref": ref}
        if error_reports:
            result["sender"] = email
        return result
    except AuthError as error:
        if error.phase is None:
            error.phase = phase
        raise
    except (Exception, KeyboardInterrupt):  # noqa: BLE001 - sanitize provider failures
        raise AuthError(
            "Não foi possível autenticar. Verifique navegador, rede e cofre; tente novamente.",
            phase=phase,
        ) from None


def _restore_credentials(info: dict):
    from google.oauth2.credentials import Credentials

    # Restore only scopes actually granted; never label an old token with new consent.
    return Credentials.from_authorized_user_info(info, scopes=list(info["scopes"]))


def _refresh_credentials(credentials) -> None:
    from google.auth.transport.requests import Request

    credentials.refresh(Request())


def _classify_refresh_error(exc: Exception) -> tuple[str, str]:
    cls_name = type(exc).__name__.casefold()
    msg = str(exc).casefold()
    if "invalid_grant" in msg or "revoked" in msg:
        return (
            "token_revoked",
            "A autorização Google expirou ou foi revogada. Reconecte sua conta Google.",
        )
    if "ssl" in cls_name or "certificate" in msg or "ssl" in msg or "tls" in msg:
        return (
            "refresh_tls_error",
            "Erro SSL/TLS ao renovar o acesso com o Google (possível proxy corporativo). Sua credencial salva foi preservada.",
        )
    if isinstance(exc, TimeoutError) or "timeout" in cls_name or "timed out" in msg:
        return (
            "refresh_timeout",
            "Tempo esgotado ao renovar o acesso com o Google. Confira internet ou VPN e tente novamente; sua credencial salva foi preservada.",
        )
    if (
        isinstance(exc, ConnectionError)
        or "connection" in cls_name
        or "name or service not known" in msg
        or "getaddrinfo" in msg
        or "temporary failure in name resolution" in msg
        or "failed to establish a new connection" in msg
        or "network" in msg
    ):
        return (
            "refresh_network_unavailable",
            "Sem conexão com o Google para renovar o acesso agora. Confira internet, VPN ou proxy e tente novamente; sua credencial salva foi preservada.",
        )
    return (
        "provider_failure",
        "Credencial indisponível ou inválida. Reconecte sua conta Google.",
    )


@_private_provider_logs()
def load_credentials(vault, ref: str, *, error_reports=False):
    """Return Google credentials, refreshing expired tokens into the same vault.

    Refresh is the only HTTP operation here. The Drive client may use apply(headers)
    or .token. Subsequent refreshes must likewise persist JSON through the vault.
    A failed refresh leaves the last stored authorization unchanged.
    """
    try:
        try:
            raw = vault.get(ref)
        except VaultError as error:
            if error.code == "locked":
                raise AuthError(
                    "O cofre seguro do sistema está bloqueado. Desbloqueie o chaveiro da sessão e tente novamente; sua credencial salva foi preservada.",
                    "vault_locked",
                    phase=OAuthPhase.CREDENTIAL_LOAD,
                ) from None
            if error.code in {
                "unavailable",
                "no_dbus",
                "secretservice_daemon_missing",
                "unsupported_backend",
                "keyring_missing",
            }:
                raise AuthError(
                    "O cofre seguro do sistema está indisponível neste ambiente. Confira o cofre e tente novamente.",
                    "vault_unavailable",
                    phase=OAuthPhase.CREDENTIAL_LOAD,
                ) from None
            raise
        info = json.loads(raw)
        valid_scopes = (
            (set(REPORT_SCOPES),) if error_reports
            else ({SCOPE}, set(LEGACY_CONTENT_SCOPES), set(SCOPES))
        )
        if (
            not isinstance(info, dict)
            or set(info.get("scopes", ())) not in valid_scopes
            or info.get("token_uri", TOKEN_URI) != TOKEN_URI
        ):
            raise ValueError("invalid credential")
        credentials = _restore_credentials(info)
        if getattr(credentials, "expired", False):
            try:
                _refresh_credentials(credentials)
            except Exception as error:  # noqa: BLE001 - sanitize provider failures
                code, message = _classify_refresh_error(error)
                raise AuthError(message, code, phase=OAuthPhase.CREDENTIAL_LOAD) from None
            try:
                vault.put(ref, credentials.to_json().encode("utf-8"))
            except VaultError as error:
                code = "vault_locked" if error.code == "locked" else "vault_unavailable"
                message = (
                    "O cofre seguro do sistema está bloqueado. Desbloqueie o chaveiro da sessão e tente novamente."
                    if code == "vault_locked"
                    else "Não foi possível gravar a credencial renovada no cofre seguro."
                )
                raise AuthError(message, code, phase=OAuthPhase.CREDENTIAL_LOAD) from None
        return credentials
    except AuthError:
        raise
    except (Exception, KeyboardInterrupt):  # noqa: BLE001 - sanitize provider failures
        raise AuthError(
            "Credencial indisponível ou inválida. Reconecte sua conta Google.",
            phase=OAuthPhase.CREDENTIAL_LOAD,
        ) from None
