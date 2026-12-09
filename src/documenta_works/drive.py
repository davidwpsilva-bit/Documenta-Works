"""Metadata-only Drive v3 adapter. No arbitrary URLs, downloads or mutations."""

import io
import json
import re
import ssl
import threading
import time
from urllib.parse import urlencode, urlparse, parse_qs
from urllib.request import Request, urlopen
from urllib.error import HTTPError, URLError
from .operation_budget import BudgetExceeded, check_budget

FOLDER = "application/vnd.google-apps.folder"
SHORTCUT = "application/vnd.google-apps.shortcut"
ALL_SHARED_ROOT = "all_shared"
ALL_DRIVE_ROOT = "all_drive"
VIRTUAL_ROOTS = {ALL_SHARED_ROOT, ALL_DRIVE_ROOT}
FIELDS = "id,name,mimeType,parents,createdTime,modifiedTime,version,webViewLink,size,trashed,resourceKey,driveId"

DRIVE_ERROR_GUIDANCE = {
    "drive_api_disabled": "A Google Drive API está desativada no projeto Google Cloud da empresa. Peça à TI para ativar a Google Drive API.",
    "token_revoked": "A autorização da sua conta Google expirou ou foi revogada. Reconecte sua conta Google no Passo 2.",
    "authentication_required": "A sessão Google expirou ou precisa ser renovada. Reconecte sua conta Google no Passo 2.",
    "account_mismatch": "A conta Google conectada não corresponde à configuração salva. Reconecte a conta correta.",
    "domain_policy_blocked": "Uma política do Google Workspace bloqueou o acesso deste aplicativo ao Google Drive. Peça liberação à TI.",
    "shared_drive_access_denied": "Sua conta não tem acesso ao Drive Compartilhado selecionado. Confira suas permissões no Google Drive.",
    "insufficient_permissions": "Sua conta Google não tem permissão de leitura nesta pasta ou arquivo (ou a leitura/download está restrita pelo proprietário).",
    "access_denied": "O Google Drive recusou o acesso (HTTP 403). Confira as permissões da pasta e da conta conectada.",
    "not_found": "Pasta ou arquivo não encontrado no Google Drive (pode ter sido removido, movido ou ter perdido o compartilhamento).",
    "root_unavailable": "A pasta escolhida está inacessível ou na lixeira do Google Drive. Revise as pastas na Configuração.",
    "rate_limited": "Limite temporário de requisições da API do Google Drive atingido. Aguarde alguns minutos e tente novamente.",
    "changes_baseline_required": "O marcador incremental do Google Drive expirou. Use Revarrer pastas para criar uma nova base.",
    "drive_timeout": "O Google Drive demorou demais para responder (timeout). Confira sua internet ou VPN e tente novamente.",
    "drive_tls_error": "Falha de certificado SSL/TLS ao conectar ao Google Drive (possível proxy corporativo ou inspeção HTTPS). Acione a TI.",
    "network_unavailable": "Não foi possível conectar ao Google Drive. Confira sua internet, VPN ou proxy e tente novamente.",
    "google_server_error": "O serviço do Google Drive está temporariamente instável (erro 5xx do Google). Tente novamente em alguns minutos.",
    "unexpected_redirect": "Redirecionamento inesperado ao acessar o Google Drive (possível proxy ou portal cativo). Confira sua rede.",
    "incomplete_search": "O Google Drive retornou uma listagem incompleta por carga temporária. Tente novamente em instantes.",
    "outside_scope": "O item está fora das pastas autorizadas na configuração atual.",
    "content_authorization_required": "Reconecte sua conta Google no Passo 2 e marque todas as permissões de leitura de documentos.",
    "api_unavailable": "Erro temporário ou recurso indisponível na API do Google Drive. Tente novamente.",
}


def drive_error_help(error_or_code) -> tuple[str, str]:
    """Return a safe allowlisted (code, guidance) pair without ever echoing raw text."""
    raw = str(error_or_code).strip() if error_or_code is not None else ""
    code = raw if raw in DRIVE_ERROR_GUIDANCE else "api_unavailable"
    return code, DRIVE_ERROR_GUIDANCE[code]


def _parse_google_error_body(exc: HTTPError) -> tuple[set[str], str, str]:
    """Extract only structured Google API error reason/status tokens from an HTTPError."""
    reasons: set[str] = set()
    status = ""
    message_lower = ""
    try:
        body = exc.read(16384) if hasattr(exc, "read") else b""
        if isinstance(body, bytes) and body.strip().startswith(b"{"):
            parsed = json.loads(body.decode("utf-8", errors="replace"))
            err = parsed.get("error") if isinstance(parsed, dict) else None
            if isinstance(err, dict):
                if isinstance(err.get("status"), str):
                    status = err["status"].upper()
                if isinstance(err.get("message"), str):
                    message_lower = err["message"].casefold()
                for item in err.get("errors") or ():
                    if isinstance(item, dict) and isinstance(item.get("reason"), str):
                        reasons.add(item["reason"])
                for detail in err.get("details") or ():
                    if isinstance(detail, dict) and isinstance(detail.get("reason"), str):
                        reasons.add(detail["reason"])
    except Exception:
        pass
    return reasons, status, message_lower


def _classify_http_error(exc: HTTPError) -> str:
    reasons, status, msg = _parse_google_error_body(exc)
    if exc.code == 401:
        if "invalid_grant" in msg or "revoked" in msg:
            return "token_revoked"
        return "authentication_required"
    if exc.code == 403:
        if (
            reasons & {"accessNotConfigured", "SERVICE_DISABLED"}
            or status == "SERVICE_DISABLED"
            or "drive api has not been used" in msg
            or "drive.googleapis.com" in msg and "disabled" in msg
        ):
            return "drive_api_disabled"
        if reasons & {
            "rateLimitExceeded",
            "userRateLimitExceeded",
            "quotaExceeded",
            "sharingRateLimitExceeded",
            "dailyLimitExceeded",
        }:
            return "rate_limited"
        if reasons & {"domainPolicy", "adminPolicyEnforced", "appNotAuthorizedToFile"}:
            return "domain_policy_blocked"
        if reasons & {"teamDriveMembershipRequired", "organizerRoleRequired"}:
            return "shared_drive_access_denied"
        if reasons & {
            "insufficientPermissions",
            "insufficientFilePermissions",
            "cannotDownloadFile",
            "downloadRestricted",
            "cannotCopyFile",
        }:
            return "insufficient_permissions"
        return "access_denied"
    if exc.code == 404:
        return "not_found"
    if exc.code == 410:
        return "changes_baseline_required"
    if exc.code == 429:
        return "rate_limited"
    if exc.code in {500, 502, 503, 504}:
        return "google_server_error"
    return "api_unavailable"


def _classify_transport_error(exc: BaseException) -> str:
    if isinstance(exc, TimeoutError):
        return "drive_timeout"
    if isinstance(exc, ssl.SSLError):
        return "drive_tls_error"
    cause = getattr(exc, "reason", None) or getattr(exc, "__cause__", None) or getattr(exc, "__context__", None)
    if isinstance(cause, TimeoutError):
        return "drive_timeout"
    if isinstance(cause, ssl.SSLError):
        return "drive_tls_error"
    cls_name = type(exc).__name__.casefold()
    if "timeout" in cls_name:
        return "drive_timeout"
    if "ssl" in cls_name:
        return "drive_tls_error"
    return "network_unavailable"


def _classify_auth_error(exc: BaseException) -> str:
    if isinstance(exc, (TimeoutError, ssl.SSLError, ConnectionError, URLError, OSError)):
        return _classify_transport_error(exc)
    cls_name = type(exc).__name__.casefold()
    if "timeout" in cls_name:
        return "drive_timeout"
    if "ssl" in cls_name:
        return "drive_tls_error"
    if "transport" in cls_name or "connection" in cls_name:
        return "network_unavailable"
    msg = str(exc).casefold()
    if "invalid_grant" in msg or "revoked" in msg or "expired" in msg:
        return "token_revoked"
    return "authentication_required"


class DriveError(RuntimeError):
    """Sanitized category only; never propagate HTTP bodies or tokens."""


def parse_root(value):
    value = value.strip()
    key = None
    if value.lower() in {
        "all_shared",
        "shared",
        "compartilhados",
        "compartilhados comigo",
        "tudo compartilhado",
    }:
        return ALL_SHARED_ROOT, None
    if value.lower() in {"all_drive", "all", "tudo", "todo o drive", "permitir tudo", "*"}:
        return ALL_DRIVE_ROOT, None
    if value.startswith("https://"):
        url = urlparse(value)
        if url.hostname != "drive.google.com":
            raise DriveError("invalid_root")
        if url.path.rstrip("/") in {"/drive/shared-with-me", "/drive/u/0/shared-with-me"}:
            return ALL_SHARED_ROOT, None
        if url.path.rstrip("/") in {"/drive", "/drive/my-drive", "/drive/u/0/my-drive"}:
            return ALL_DRIVE_ROOT, None
        match = re.search(r"/folders/([A-Za-z0-9_-]+)", url.path)
        if not match:
            raise DriveError("invalid_root")
        value = match[1]
        key = parse_qs(url.query).get("resourcekey", [None])[0]
    if not re.fullmatch(r"[A-Za-z0-9_-]{1,200}", value):
        raise DriveError("invalid_root")
    if key and not re.fullmatch(r"[A-Za-z0-9_-]{1,200}", key):
        raise DriveError("invalid_resource_key")
    return value, key


def validate_change_token(token):
    if (not isinstance(token, str) or not 1 <= len(token) <= 4096
            or any(ord(c) < 32 for c in token)):
        raise DriveError("invalid_change_token")


class DriveClient:
    def __init__(self, credentials, opener=urlopen, sleep=time.sleep, resource_keys=None):
        self.credentials, self.opener, self.sleep = credentials, opener, sleep
        self.resource_keys = resource_keys or {}
        self._local = threading.local()
        self._cred_lock = threading.Lock()

    def _http_get_bytes(self, url, headers, timeout=20, max_bytes=None):
        """Fetch raw response bytes, reusing per-thread TLS connections when using default opener."""
        if self.opener is not urlopen:
            with self.opener(Request(url, headers=headers), timeout=timeout) as response:
                if hasattr(response, "geturl") and response.geturl() != url:
                    raise DriveError("unexpected_redirect")
                if max_bytes is None:
                    return response.read()
                payload = response.read(max_bytes + 1)
                if len(payload) > max_bytes:
                    raise DriveError("document_too_large")
                return payload

        import requests
        from .oauth import _private_provider_logs

        session = getattr(self._local, "session", None)
        if session is None:
            session = requests.Session()
            self._local.session = session
        try:
            with _private_provider_logs():
                with session.get(
                    url,
                    headers=headers,
                    timeout=timeout,
                    allow_redirects=False,
                    stream=max_bytes is not None,
                ) as response:
                    if 300 <= response.status_code < 400 or response.url != url:
                        raise DriveError("unexpected_redirect")
                    if response.status_code >= 400:
                        if max_bytes is not None:
                            body = b""
                            for chunk in response.iter_content(chunk_size=16384):
                                body += chunk
                                if len(body) >= 16384:
                                    break
                        else:
                            body = response.content[:16384]
                        raise HTTPError(
                            url,
                            response.status_code,
                            "",
                            response.headers,
                            io.BytesIO(body[:16384]),
                        )
                    if max_bytes is None:
                        return response.content
                    chunks, total = [], 0
                    for chunk in response.iter_content(chunk_size=65536):
                        if not chunk:
                            continue
                        total += len(chunk)
                        if total > max_bytes:
                            raise DriveError("document_too_large")
                        chunks.append(chunk)
                    return b"".join(chunks)
        except (DriveError, HTTPError):
            raise
        except requests.exceptions.RequestException as exc:
            kind = _classify_transport_error(exc)
            if kind != "network_unavailable":
                raise DriveError(kind) from None
            raise URLError("network_unavailable") from None

    def _request(self, endpoint, params):
        # Endpoints are built internally, never taken from document metadata.
        for attempt in range(3):
            headers = {}
            try:
                check_budget()
                from google.auth.transport.requests import Request as GoogleRequest
                from .oauth import _private_provider_logs

                with self._cred_lock, _private_provider_logs():
                    self.credentials.before_request(
                        GoogleRequest(),
                        "GET",
                        "https://www.googleapis.com/drive/v3/" + endpoint,
                        headers,
                    )
                check_budget()
                if self.resource_keys:
                    headers["X-Goog-Drive-Resource-Keys"] = ",".join(
                        f"{k}/{v}" for k, v in self.resource_keys.items()
                    )
                url = "https://www.googleapis.com/drive/v3/" + endpoint + "?" + urlencode(params)
                payload = self._http_get_bytes(url, headers, timeout=20)
                value = json.loads(payload)
                check_budget()
                return value
            except (BudgetExceeded, DriveError):
                raise
            except HTTPError as exc:
                classified = _classify_http_error(exc)
                if (exc.code in {429, 500, 502, 503, 504} or classified == "rate_limited") and attempt < 2:
                    self.sleep(2**attempt)
                    continue
                raise DriveError(classified) from None
            except (OSError, URLError, ValueError) as exc:
                raise DriveError(_classify_transport_error(exc)) from None
            except Exception as exc:
                raise DriveError(_classify_auth_error(exc)) from None

    def start_page_token(self, drive_id=None):
        params = {"supportsAllDrives": "true", "fields": "startPageToken"}
        if drive_id is not None:
            parse_root(drive_id)
            params["driveId"] = drive_id
        data = self._request("changes/startPageToken", params)
        token = data.get("startPageToken")
        self._validate_change_token(token)
        return token

    @staticmethod
    def _validate_change_token(token):
        validate_change_token(token)

    def changes(self, page_token, drive_id=None):
        self._validate_change_token(page_token)
        params = {
            "pageToken": page_token, "pageSize": 1000,
            "supportsAllDrives": "true", "includeItemsFromAllDrives": "true",
            "includeRemoved": "true", "includeCorpusRemovals": "true",
            "fields": "nextPageToken,newStartPageToken,changes(changeType,fileId,driveId,removed)",
        }
        if drive_id is not None:
            parse_root(drive_id)
            params["driveId"] = drive_id
        page = self._request("changes", params)
        if not isinstance(page, dict) or not isinstance(page.get("changes"), list):
            raise DriveError("invalid_changes")
        next_token, start_token = page.get("nextPageToken"), page.get("newStartPageToken")
        if bool(next_token) == bool(start_token):
            raise DriveError("invalid_changes")
        self._validate_change_token(next_token or start_token)
        return page

    def identity(self):
        data = self._request("about", {"fields": "user(permissionId)"})
        value = data.get("user", {}).get("permissionId")
        if not value:
            raise DriveError("identity_unavailable")
        return value

    def read_document(self, file_id):
        from .document_content import fetch_document

        return fetch_document(self, file_id)

    def read_spreadsheet(self, file_id):
        from .document_content import fetch_spreadsheet

        return fetch_spreadsheet(self, file_id)

    def read_presentation(self, file_id):
        from .document_content import fetch_presentation

        return fetch_presentation(self, file_id)

    def read_media(self, file_id):
        from .document_content import fetch_media

        return fetch_media(self, file_id)

    def read_csv_page(self, file_id, offset, limit, size):
        from .document_content import fetch_csv_page

        return fetch_csv_page(self, file_id, offset, limit, size)

    def search_content(self, terms, page_token=None):
        """Discover only IDs; callers must intersect inventory and verify body/access."""
        from .document_content import DOC_MIME, DOC_SCOPE

        scopes = getattr(self.credentials, "granted_scopes", None)
        if scopes is None:
            scopes = getattr(self.credentials, "scopes", ())
        if DOC_SCOPE not in (scopes or ()):
            raise DriveError("content_authorization_required")
        if (not isinstance(terms, (list, tuple)) or not 1 <= len(terms) <= 12
            or any(not isinstance(t, str) or not 1 <= len(t) <= 80
                   or any(ord(c) < 32 for c in t) for t in terms)):
            raise DriveError("invalid_query")
        if page_token is not None and (not isinstance(page_token, str) or len(page_token) > 4096):
            raise DriveError("invalid_page_token")
        escaped = [term.replace("\\", "\\\\").replace("'", "\\'") for term in terms]
        query = " and ".join("fullText contains '" + term + "'" for term in escaped)
        params = {"q": f"mimeType = '{DOC_MIME}' and trashed = false and ({query})",
                  "fields": "nextPageToken,incompleteSearch,files(id)", "pageSize": 100,
                  "supportsAllDrives": "true", "includeItemsFromAllDrives": "true"}
        if page_token:
            params["pageToken"] = page_token
        page = self._request("files", params)
        return {"files": [{"id": f["id"]} for f in page.get("files", [])
                          if isinstance(f.get("id"), str) and re.fullmatch(r"[A-Za-z0-9_-]{1,200}", f["id"])],
                "nextPageToken": page.get("nextPageToken"),
                "incompleteSearch": bool(page.get("incompleteSearch"))}

    def get(self, file_id):
        if file_id in VIRTUAL_ROOTS:
            return {
                "id": file_id,
                "name": "Todos os Compartilhados comigo"
                if file_id == ALL_SHARED_ROOT
                else "Todo o Drive acessível (Meu Drive + Compartilhados)",
                "mimeType": FOLDER,
                "trashed": False,
            }
        if not re.fullmatch(r"[A-Za-z0-9_-]{1,200}", file_id):
            raise DriveError("invalid_id")
        return self._request("files/" + file_id, {"fields": FIELDS, "supportsAllDrives": "true"})

    def browse_folders(self, parent="root", source="mine", page_token=None):
        if source not in {"mine", "shared"}:
            raise DriveError("invalid_source")
        if not isinstance(parent, str) or not re.fullmatch(r"[A-Za-z0-9_-]{1,200}", parent):
            raise DriveError("invalid_parent")
        if page_token is not None and (not isinstance(page_token, str) or len(page_token) > 4096):
            raise DriveError("invalid_page_token")
        query = f"mimeType = '{FOLDER}' and trashed = false"
        query += (
            " and sharedWithMe = true"
            if source == "shared" and parent == "root"
            else f" and '{parent}' in parents"
        )
        params = {
            "q": query,
            "fields": "nextPageToken,incompleteSearch,files(id,name,modifiedTime,webViewLink)",
            "orderBy": "name",
            "pageSize": 100,
            "supportsAllDrives": "true",
            "includeItemsFromAllDrives": "true",
        }
        if page_token:
            params["pageToken"] = page_token
        page = self._request("files", params)
        if page.get("incompleteSearch"):
            raise DriveError("incomplete_search")
        return {
            "folders": [
                {"id": item["id"], "name": item.get("name", item["id"])}
                for item in page.get("files", [])
                if isinstance(item.get("id"), str)
                and re.fullmatch(r"[A-Za-z0-9_-]{1,200}", item["id"])
            ],
            "nextPageToken": page.get("nextPageToken"),
        }

    def shared_folders(self, limit=50):
        page_size = max(1, min(int(limit), 100))
        params = {
            "q": f"sharedWithMe = true and mimeType = '{FOLDER}' and trashed = false",
            "fields": "files(id,name,modifiedTime,webViewLink)",
            "orderBy": "sharedWithMeTime desc",
            "pageSize": page_size,
            "supportsAllDrives": "true",
            "includeItemsFromAllDrives": "true",
        }
        page = self._request("files", params)
        return [
            {
                "id": item["id"],
                "name": item.get("name", item["id"]),
                "webViewLink": item.get("webViewLink")
                or f"https://drive.google.com/drive/folders/{item['id']}",
            }
            for item in page.get("files", [])[:limit]
            if isinstance(item.get("id"), str) and re.fullmatch(r"[A-Za-z0-9_-]{1,200}", item["id"])
        ]

    def children(self, parent):
        check_budget()
        parse_root(parent)
        if parent == ALL_DRIVE_ROOT:
            seen_ids = set()
            for sub in ("root", ALL_SHARED_ROOT):
                for item in self.children(sub):
                    if item["id"] not in seen_ids:
                        seen_ids.add(item["id"])
                        yield item
            return
        query = (
            "sharedWithMe = true and trashed = false"
            if parent == ALL_SHARED_ROOT
            else f"'{parent}' in parents and trashed = false"
        )
        token, seen = None, set()
        while True:
            params = {
                "q": query,
                "fields": f"nextPageToken,incompleteSearch,files({FIELDS})",
                "pageSize": 1000,
                "supportsAllDrives": "true",
                "includeItemsFromAllDrives": "true",
            }
            if token:
                params["pageToken"] = token
            page = self._request("files", params)
            if page.get("incompleteSearch"):
                raise DriveError("incomplete_search")
            for item in page.get("files", []):
                # Link-shared descendants can require their own key. Keep it
                # only in memory; never expose it through catalog metadata.
                key = item.pop("resourceKey", None)
                if key and re.fullmatch(r"[A-Za-z0-9_-]{1,200}", str(key)):
                    self.resource_keys[item["id"]] = key
                if parent == ALL_SHARED_ROOT:
                    item = dict(item, parents=[ALL_SHARED_ROOT])
                yield item
            token = page.get("nextPageToken")
            if not token:
                return
            if token in seen:
                raise DriveError("pagination_cycle")
            seen.add(token)
