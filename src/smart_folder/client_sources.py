"""Read-only API adapters. Secrets stay in memory; only minimal fields leave adapters."""
from __future__ import annotations

import json
import os
import re
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path


class SourceError(Exception):
    """Safe, user-visible failure (never include remote bodies or request headers)."""


def document(value: object) -> str:
    value = re.sub(r"[^A-Za-z0-9]", "", str(value or "")).upper()
    return value if len(value) == 14 else ""


def request_json(url: str, headers: dict, data: bytes | None = None, method=None) -> tuple:
    try:
        request = urllib.request.Request(url, headers=headers, data=data, method=method)
        with urllib.request.urlopen(request, timeout=35) as response:
            return json.load(response), dict(response.headers)
    except urllib.error.HTTPError as exc:
        messages = {401: "Autenticação expirada ou inválida.", 403: "Acesso negado à API.",
                    404: "Recurso não localizado ou fora do escopo.",
                    429: "Limite da API atingido. Aguarde antes de atualizar."}
        raise SourceError(messages.get(exc.code, f"API indisponível (HTTP {exc.code}).")) from None
    except (OSError, ValueError):
        raise SourceError("Falha de rede ou resposta inválida. Tente atualizar novamente.") from None


def fetch_triskelion(key: str, *, get=request_json) -> list[dict]:
    result, seen, cursor = [], set(), None
    for _ in range(100):
        query = {"limite": 2000}
        if cursor:
            query["cursor"] = cursor
        data, _ = get("https://triskelion-core.api.dati.ninja/v1/clientes/?"
                      + urllib.parse.urlencode(query), {"x-api-key": key})
        if not isinstance(data, dict) or not isinstance(data.get("dados"), list):
            raise SourceError("Formato de clientes Triskelion inválido.")
        for item in data["dados"]:
            ref = item.get("referencias") or {}
            result.append({"id": str(item["id"]), "name": item.get("nome") or "Sem nome",
                           "cnpj": document(ref.get("cnpj")),
                           "aliases": [str(x) for x in item.get("apelidos", [])],
                           "tifluxIds": [str(x) for x in ref.get("tiflux_client_ids", [])]})
        page = data.get("paginacao") or {}
        if not page.get("tem_mais"):
            return unique_records(result)
        cursor = page.get("cursor_proximo")
        if not cursor or cursor in seen:
            raise SourceError("Paginação Triskelion incompleta; dados anteriores preservados.")
        seen.add(cursor)
    raise SourceError("Paginação Triskelion excedeu o limite de segurança.")


def fetch_tiflux(token: str, *, get=request_json) -> list[dict]:
    result = []
    for page in range(1, 101):
        data, headers = get(f"https://api.tiflux.com/api/v2/clients?limit=200&offset={page}",
                            {"Authorization": "Bearer " + token})
        if not isinstance(data, list):
            raise SourceError("Formato de clientes Tiflux inválido.")
        for item in data:
            result.append({"id": str(item["id"]), "name": item.get("name") or "Sem nome",
                           "cnpj": document(item.get("social_revenue")),
                           "social": item.get("social") or "", "active": item.get("status")})
        total = next((v for k, v in headers.items() if k.lower() == "x-total-items"), None)
        if total is not None:
            if len(result) >= int(total):
                return unique_records(result)
            if not data:
                raise SourceError("Paginação Tiflux terminou antes do total informado.")
        elif len(data) < 200:
            return unique_records(result)
    raise SourceError("Paginação Tiflux excedeu o limite de segurança.")


def fetch_gdrive(token: str, folder: str, resource_key: str, *, get=request_json) -> list[dict]:
    headers = {"Authorization": "Bearer " + token}
    if resource_key:
        headers["X-Goog-Drive-Resource-Keys"] = folder + "/" + resource_key
    result, seen, cursor = [], set(), None
    for _ in range(100):
        query = {"q": f"'{folder}' in parents and trashed = false "
                      "and mimeType = 'application/vnd.google-apps.folder'",
                 "fields": "nextPageToken,incompleteSearch,files(id,name,createdTime)",
                 "pageSize": 1000, "supportsAllDrives": "true", "includeItemsFromAllDrives": "true"}
        if cursor:
            query["pageToken"] = cursor
        data, _ = get("https://www.googleapis.com/drive/v3/files?"
                      + urllib.parse.urlencode(query), headers)
        if not isinstance(data, dict) or not isinstance(data.get("files"), list):
            raise SourceError("Formato de pastas Google Drive inválido.")
        if data.get("incompleteSearch"):
            raise SourceError("O Google Drive informou uma pesquisa incompleta.")
        for item in data["files"]:
            result.append({"id": str(item["id"]), "name": item.get("name") or "Sem nome",
                           "cnpj": "", "createdAt": item.get("createdTime"),
                           "link": "https://drive.google.com/drive/folders/"
                           + urllib.parse.quote(str(item["id"]), safe="")})
        cursor = data.get("nextPageToken")
        if not cursor:
            return unique_records(result)
        if cursor in seen:
            raise SourceError("Paginação Google Drive incompleta.")
        seen.add(cursor)
    raise SourceError("Paginação Google Drive excedeu o limite de segurança.")


def unique_records(records: list[dict]) -> list[dict]:
    ids = [r["id"] for r in records]
    if len(set(ids)) != len(ids):
        raise SourceError("A API repetiu IDs entre páginas. Atualização descartada; tente novamente.")
    return records


def config() -> dict:
    path = Path.home() / ".config/smart-folder/dashboard.json"
    try:
        return json.loads(path.read_text()) if path.exists() else {}
    except (OSError, ValueError):
        raise SourceError("Configuração local do dashboard inválida.") from None


def load_source(name: str) -> list[dict]:
    """Read protected local credentials. No credential is serialized into dashboard data."""
    try:
        settings = config()
        if name == "triskelion":
            key = os.environ.get("TRISK_KEY")
            if not key:
                path = Path(settings.get("triskelionKeyFile", "/mnt/c/Users/Dati - 104/Desktop/"
                                         "Novo(a) Documento de Texto (2).txt"))
                keys = set(re.findall(r"(?<![A-Za-z0-9])[A-Za-z0-9_-]{20,200}(?![A-Za-z0-9])",
                                      path.read_text(encoding="utf-8-sig")))
                if len(keys) != 1:
                    raise SourceError("Chave Triskelion não identificada no arquivo local configurado.")
                key = keys.pop()
            return fetch_triskelion(key)
        if name == "tiflux":
            token = os.environ.get("TIFLUX_API_TOKEN")
            if not token:
                path = Path(settings.get("tifluxCredentialsFile",
                                         str(Path.home() / ".config/tiflux/credentials.env")))
                for line in path.read_text().splitlines():
                    key, _, value = line.partition("=")
                    if key.strip() == "TIFLUX_API_TOKEN":
                        token = value.strip().strip("\"'")
            if not token:
                raise SourceError("Token Tiflux ausente. Configure a credencial local.")
            return fetch_tiflux(token)
        if name == "gdrive":
            home = Path.home()
            keys = json.loads((home / ".config/mcp-gdrive/gcp-oauth.keys.json").read_text())
            keys = keys.get("installed") or keys.get("web") or {}
            creds = json.loads((home / ".config/mcp-google-drive/credentials.json").read_text())
            body = urllib.parse.urlencode({"client_id": keys["client_id"],
                                          "client_secret": keys["client_secret"],
                                          "refresh_token": creds["refresh_token"],
                                          "grant_type": "refresh_token"}).encode()
            auth, _ = request_json("https://oauth2.googleapis.com/token",
                                   {"Content-Type": "application/x-www-form-urlencoded"}, body)
            folder = settings.get("driveFolderId", "0B8P-Xu51RvM-Zmw5NGhxeEZGcUU")
            if not re.fullmatch(r"[A-Za-z0-9_-]+", folder):
                raise SourceError("ID da pasta raiz inválido na configuração local.")
            return fetch_gdrive(auth["access_token"], folder, settings.get("driveResourceKey", ""))
        raise SourceError("Fonte desconhecida.")
    except SourceError:
        raise
    except (OSError, ValueError, KeyError, TypeError):
        raise SourceError("Credencial/configuração local ausente ou inválida. Confira os arquivos configurados.") from None
