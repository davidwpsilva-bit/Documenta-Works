"""Plan first, execute after explicit approval. No deletion or recursive moves."""
import json
import urllib.parse
from datetime import datetime
from pathlib import PurePosixPath

from .client_sources import SourceError, config, request_json

FOLDER = "application/vnd.google-apps.folder"
FIELDS = "id,name,mimeType,parents,version,createdTime,modifiedTime,webViewLink"


class DriveClient:
    def __init__(self):
        from pathlib import Path

        try:
            settings = config()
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
            self.root = settings.get("driveFolderId", "0B8P-Xu51RvM-Zmw5NGhxeEZGcUU")
            self.headers = {"Authorization": "Bearer " + auth["access_token"],
                            "Content-Type": "application/json"}
            if settings.get("driveResourceKey"):
                self.headers["X-Goog-Drive-Resource-Keys"] = self.root + "/" + settings["driveResourceKey"]
        except (OSError, ValueError, KeyError, TypeError):
            raise SourceError("OAuth Google Drive indisponível. Confira as credenciais locais.") from None

    def request(self, path, query=None, body=None, method=None):
        params = {"supportsAllDrives": "true", **(query or {})}
        url = "https://www.googleapis.com/drive/v3/files" + path + "?" + urllib.parse.urlencode(params)
        return request_json(url, self.headers, json.dumps(body).encode() if body is not None else None,
                            method=method)[0]

    def get(self, identity):
        return self.request("/" + urllib.parse.quote(identity, safe=""), {"fields": FIELDS})

    def children(self, parent):
        result, seen, token = [], set(), None
        for _ in range(100):
            query = {"q": "'" + parent.replace("'", "\\'") + "' in parents and trashed = false",
                     "fields": f"nextPageToken,incompleteSearch,files({FIELDS})", "pageSize": 1000,
                     "includeItemsFromAllDrives": "true"}
            if token:
                query["pageToken"] = token
            data = self.request("", query)
            if data.get("incompleteSearch") or not isinstance(data.get("files"), list):
                raise SourceError("Listagem incompleta do Drive. Gere um novo plano.")
            result.extend(data["files"])
            token = data.get("nextPageToken")
            if not token:
                if len({item["id"] for item in result}) != len(result):
                    raise SourceError("IDs repetidos na paginação Drive; plano cancelado.")
                return result
            if token in seen:
                break
            seen.add(token)
        raise SourceError("Paginação Drive não concluída.")

    def create_folder(self, name, parent):
        return self.request("", {"fields": FIELDS},
                            {"name": name, "mimeType": FOLDER, "parents": [parent]}, "POST")

    def move(self, identity, origin, target):
        return self.request("/" + urllib.parse.quote(identity, safe=""),
                            {"addParents": target, "removeParents": origin, "fields": FIELDS}, {}, "PATCH")

    def rename(self, identity, name):
        return self.request("/" + urllib.parse.quote(identity, safe=""),
                            {"fields": FIELDS}, {"name": name}, "PATCH")


def category(item):
    suffix = PurePosixPath(item["name"]).suffix.lower()
    if item["mimeType"] == "application/vnd.google-apps.spreadsheet" or suffix in {".xlsx", ".xls", ".csv", ".ods"}:
        return "Planilhas"
    if suffix == ".pdf":
        return "PDFs"
    if item["mimeType"].startswith("image/"):
        return "Imagens"
    if item["mimeType"] == "application/vnd.google-apps.presentation" or suffix in {".ppt", ".pptx", ".odp"}:
        return "Apresentacoes"
    if item["mimeType"] == "application/vnd.google-apps.document" or suffix in {".doc", ".docx", ".txt", ".odt", ".md"}:
        return "Documentos"
    if suffix in {".zip", ".rar", ".7z", ".tar", ".gz"}:
        return "Compactados"
    return "Outros"


def fingerprint(item):
    return {k: item.get(k) for k in ("id", "name", "parents", "version", "mimeType", "createdTime")}


def build_plan(api, folder_id, canonical_name):
    folder = api.get(folder_id)
    if folder.get("mimeType") != FOLDER or folder.get("parents") != [api.root]:
        raise ValueError("A pasta aceita precisa ser filha direta da raiz de documentação.")
    children = api.children(folder_id)
    plan = {"folderId": folder_id, "folderName": folder["name"], "clientName": canonical_name,
            "root": api.root, "folderBefore": fingerprint(folder), "moves": [],
            "rename": None, "warnings": [], "destinations": {}}
    if canonical_name != folder["name"]:
        if any(c["name"] == canonical_name and c["id"] != folder_id for c in api.children(api.root)):
            plan["warnings"].append("Nome do cliente já existe na raiz; a pasta atual não será renomeada.")
        else:
            plan["rename"] = {"id": folder_id, "before": folder["name"], "after": canonical_name}
    for item in children:
        if item["mimeType"] == FOLDER:
            continue
        if item["mimeType"] == "application/vnd.google-apps.shortcut":
            plan["warnings"].append("Atalho preservado: " + item["name"])
            continue
        try:
            created = datetime.fromisoformat(item["createdTime"])
        except (ValueError, KeyError, TypeError):
            plan["warnings"].append("Arquivo sem data de criação válida preservado: " + item["name"])
            continue
        path = [category(item), str(created.year), f"{created.month:02d}"]
        plan["moves"].append({"id": item["id"], "name": item["name"], "path": path,
                              "before": fingerprint(item)})
    # Read existing target paths now. Duplicate folder/file names never select an arbitrary target.
    cache = {folder_id: children}
    file_targets = set()
    for move in plan["moves"]:
        target = (*move["path"], move["name"])
        if target in file_targets:
            raise ValueError("Arquivos soltos de mesmo nome teriam o mesmo destino. Revise antes de organizar.")
        file_targets.add(target)
        parent, prefix = folder_id, []
        for name in move["path"]:
            prefix.append(name)
            key = "/".join(prefix)
            if key in plan["destinations"]:
                parent = plan["destinations"][key]
                if parent is None:
                    break
                continue
            if parent not in cache:
                cache[parent] = api.children(parent)
            found = [item for item in cache[parent] if item["name"] == name]
            if len(found) > 1 or (found and found[0]["mimeType"] != FOLDER):
                raise ValueError("Destino ambíguo ou ocupado por arquivo: " + key)
            parent = found[0]["id"] if found else None
            plan["destinations"][key] = parent
            if parent is None:
                break
        if parent and any(item["name"] == move["name"] for item in api.children(parent)):
            raise ValueError("Já existe arquivo com o mesmo nome no destino: " + move["name"])
    return plan


def execute_plan(api, plan, on_progress=None):
    if api.root != plan["root"] or fingerprint(api.get(plan["folderId"])) != plan["folderBefore"]:
        raise ValueError("A pasta mudou desde a análise. Gere um novo plano.")
    for move in plan["moves"]:
        if fingerprint(api.get(move["id"])) != move["before"]:
            raise ValueError("Um arquivo mudou desde a análise. Gere um novo plano.")
    current = build_plan(api, plan["folderId"], plan["clientName"])
    if current != {k: v for k, v in plan.items() if k not in {"id", "createdAt", "rowId", "status", "result"}}:
        raise ValueError("O conteúdo ou destino mudou desde a análise. Gere um novo plano.")
    result = {"status": "completed", "created": [], "moved": [], "renamed": [], "error": None}
    try:
        destinations = {}
        for move in plan["moves"]:
            parent, prefix = plan["folderId"], []
            for name in move["path"]:
                prefix.append(name)
                key = "/".join(prefix)
                if key not in destinations:
                    children = api.children(parent)
                    found = [item for item in children if item["name"] == name]
                    if len(found) > 1 or (found and found[0]["mimeType"] != FOLDER):
                        raise ValueError("Destino mudou durante a execução; operação interrompida.")
                    if found:
                        destinations[key] = found[0]["id"]
                    else:
                        made = api.create_folder(name, parent)
                        destinations[key] = made["id"]
                        result["created"].append({"id": made["id"], "parent": parent, "name": name})
                        if on_progress:
                            on_progress(result)
                parent = destinations[key]
            if any(item["name"] == move["name"] for item in api.children(parent)):
                raise ValueError("Arquivo de mesmo nome no destino. Movimento interrompido.")
            if fingerprint(api.get(move["id"])) != move["before"]:
                raise ValueError("Arquivo alterado durante a execução; movimento interrompido.")
            api.move(move["id"], plan["folderId"], parent)
            result["moved"].append({"id": move["id"], "from": plan["folderId"], "to": parent})
            if on_progress:
                on_progress(result)
            if api.get(move["id"]).get("parents") != [parent]:
                raise ValueError("O Drive não confirmou a pasta de destino.")
        if plan["rename"]:
            if any(i["name"] == plan["rename"]["after"] and i["id"] != plan["folderId"]
                   for i in api.children(api.root)):
                raise ValueError("Nome de pasta criado por outra operação; renomeação interrompida.")
            api.rename(plan["folderId"], plan["rename"]["after"])
            result["renamed"].append(plan["rename"])
            if on_progress:
                on_progress(result)
            if api.get(plan["folderId"])["name"] != plan["rename"]["after"]:
                raise ValueError("O Drive não confirmou a renomeação.")
    except Exception:  # noqa: BLE001 - report partial writes without exposing API internals
        result.update(status="partial", error="Execução interrompida. Confira o histórico e gere um novo plano; não reaplique o plano anterior.")
    return result
