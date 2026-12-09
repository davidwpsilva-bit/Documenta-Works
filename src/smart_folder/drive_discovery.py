"""Bounded metadata-only discovery and individually approved Drive suggestions."""
import re
import time
import unicodedata
from collections import Counter, deque
from datetime import datetime

from .client_sources import SourceError
from .drive_organizer import FOLDER, category, fingerprint

TYPES = {"PDFs", "Planilhas", "Imagens", "Documentos", "Apresentacoes", "Compactados", "Outros"}


def normalized(value):
    value = unicodedata.normalize("NFKD", value.casefold()).encode("ascii", "ignore").decode()
    return " ".join(re.findall(r"[a-z0-9]+", value))


def organized(path):
    return len(path) >= 3 and path[-3] in TYPES and bool(re.fullmatch(r"\d{4}", path[-2])) \
        and path[-1] in {f"{i:02d}" for i in range(1, 13)}


def target_folder(api, base, path, cache, created=None, progress=None):
    parent = base
    for name in path:
        if parent not in cache:
            cache[parent] = api.children(parent)
        matches = [item for item in cache[parent] if item["name"] == name]
        if len(matches) > 1 or (matches and matches[0]["mimeType"] != FOLDER):
            raise ValueError("Pasta de destino ambígua ou ocupada por arquivo.")
        if matches:
            found = matches[0]
            if created is not None:
                current = api.get(found["id"])
                if current.get("parents") != [parent] or current.get("name") != name \
                        or current.get("mimeType") != FOLDER:
                    raise ValueError("Pasta de destino alterada durante a execução.")
            parent = found["id"]
        elif created is None:
            return None
        else:
            made = api.create_folder(name, parent)
            cache[parent].append(made)
            created.append({"id": made["id"], "parent": parent, "name": name})
            if progress:
                progress()
            parent = made["id"]
    return parent


def scan_loose_files(api, on_progress=None, cancelled=None, *, max_folders=1000, max_files=20000,
                     max_seconds=300, max_depth=20):
    root = api.get(api.root)
    if root.get("mimeType") != FOLDER:
        raise ValueError("A raiz configurada não é uma pasta acessível.")
    root_children = api.children(api.root)
    client_folders = [item for item in root_children if item["mimeType"] == FOLDER and item["name"] not in TYPES]
    cache = {api.root: root_children}
    stats = {"folders": 0, "files": 0, "preservedFolders": 0, "shortcuts": 0, "suggestions": 0}
    plan = {"kind": "discovery", "root": api.root, "folderId": api.root,
            "folderName": root["name"], "clientName": root["name"], "moves": [], "rename": None,
            "warnings": [], "complete": True, "stats": stats, "ancestors": {api.root: fingerprint(root)}}
    queue = deque([(root, [], api.root, root["name"], [api.root])])
    seen, files_seen, started = set(), set(), time.monotonic()

    def stop(message):
        plan["complete"] = False
        plan["warnings"].append(message)

    while queue:
        if cancelled and cancelled():
            stop("Varredura cancelada. Os arquivos já encontrados podem ser selecionados para validação individual.")
            break
        if stats["folders"] >= max_folders or stats["files"] >= max_files or time.monotonic() - started > max_seconds:
            stop("Limite de varredura atingido; resultado parcial. Você pode aprovar os arquivos encontrados após validação individual.")
            break
        folder, path, base, base_name, ancestors = queue.popleft()
        if folder["id"] in seen:
            continue
        seen.add(folder["id"])
        if organized(path):
            stats["preservedFolders"] += 1
            continue
        if len(path) > max_depth:
            stop("Profundidade máxima atingida; resultado parcial.")
            continue
        try:
            if folder["id"] not in cache:
                cache[folder["id"]] = api.children(folder["id"])
            children = cache[folder["id"]]
        except SourceError:
            stop("Não foi possível ler uma subpasta. Confira as permissões antes de executar.")
            continue
        stats["folders"] += 1
        for item in children:
            if item.get("parents") != [folder["id"]]:
                stop("Item com pasta de origem divergente; confira o escopo e refaça a varredura.")
                continue
            if item["mimeType"] == FOLDER:
                plan["ancestors"][item["id"]] = fingerprint(item)
                next_base, next_name = (item["id"], item["name"]) if not path and item["name"] not in TYPES else (base, base_name)
                queue.append((item, path + [item["name"]], next_base, next_name, ancestors + [item["id"]]))
                if len(queue) + stats["folders"] > max_folders * 2:
                    stop("Há mais pastas que o limite seguro de varredura.")
                    queue.clear()
                    break
                continue
            if item["id"] in files_seen:
                continue
            files_seen.add(item["id"])
            stats["files"] += 1
            if stats["files"] > max_files:
                stop("Limite de arquivos atingido; resultado parcial.")
                queue.clear()
                break
            if item["mimeType"] == "application/vnd.google-apps.shortcut":
                stats["shortcuts"] += 1
                continue
            try:
                created = datetime.fromisoformat(item["createdTime"])
            except (KeyError, ValueError, TypeError):
                plan["warnings"].append("Arquivo sem data de criação válida preservado: " + item["name"])
                continue
            target, target_name = base, base_name
            reason = "Tipo do arquivo e data de criação; contexto da pasta de origem preservado."
            review = bool(path and folder["id"] != base)
            if not path:
                text = " " + normalized(item["name"]) + " "
                matches = [f for f in client_folders if len(normalized(f["name"])) >= 4
                           and " " + normalized(f["name"]) + " " in text]
                if len(matches) == 1:
                    target, target_name = matches[0]["id"], matches[0]["name"]
                    reason = "Nome do arquivo contém o nome de uma pasta existente; confirme a associação."
                else:
                    reason = "Sem associação única por nome; sugestão por tipo e data dentro da raiz."
                review = True
            move = {"id": item["id"], "name": item["name"], "before": fingerprint(item),
                    "originParent": folder["id"], "originPath": " / ".join([root["name"], *path]),
                    "targetBaseId": target, "targetBaseName": target_name,
                    "path": [category(item), str(created.year), f"{created.month:02d}"],
                    "reason": reason, "needsReview": review, "blocked": False,
                    "ancestorIds": list(dict.fromkeys(ancestors + [target]))}
            if target not in plan["ancestors"]:
                plan["ancestors"][target] = fingerprint(api.get(target))
            plan["moves"].append(move)
        stats["suggestions"] = len(plan["moves"])
        if on_progress:
            on_progress(dict(stats))
    targets = Counter((m["targetBaseId"], *m["path"], m["name"]) for m in plan["moves"])
    for move in plan["moves"]:
        if (cancelled and cancelled()) or time.monotonic() - started > max_seconds:
            stop("Destinos ainda não verificados serão validados ao aprovar os arquivos selecionados.")
            break
        try:
            key = (move["targetBaseId"], *move["path"], move["name"])
            if targets[key] > 1:
                raise ValueError("Há sugestões com o mesmo nome e destino; revise a duplicidade.")
            destination = target_folder(api, move["targetBaseId"], move["path"], cache)
            if destination:
                if destination not in cache:
                    cache[destination] = api.children(destination)
                if any(item["name"] == move["name"] for item in cache[destination]):
                    raise ValueError("Já existe um arquivo de mesmo nome no destino.")
        except (ValueError, SourceError) as exc:
            move.update(blocked=True, reason=str(exc))
    return plan


def execute_discovery(api, plan, selected_ids, on_progress=None):
    if api.root != plan["root"]:
        raise ValueError("Raiz alterada. Faça uma nova análise.")
    known = {m["id"]: m for m in plan["moves"]}
    if not isinstance(selected_ids, list) or not selected_ids or not all(isinstance(i, str) for i in selected_ids):
        raise ValueError("Selecione ao menos uma sugestão válida.")
    if len(set(selected_ids)) != len(selected_ids) or not set(selected_ids).issubset(known):
        raise ValueError("A seleção não pertence ao plano revisado.")
    selected = [known[identity] for identity in selected_ids]
    if any(m["blocked"] for m in selected):
        raise ValueError("Há sugestões bloqueadas na seleção.")
    targets = [(m["targetBaseId"], *m["path"], m["name"]) for m in selected]
    if len(set(targets)) != len(targets):
        raise ValueError("Os arquivos selecionados têm o mesmo nome e destino. Selecione apenas um ou revise os nomes.")
    checked = set()

    def validate(move):
        for identity in move["ancestorIds"]:
            if identity in checked:
                continue
            current, before = api.get(identity), plan["ancestors"][identity]
            if any(current.get(k) != before.get(k) for k in ("id", "name", "parents", "mimeType")):
                raise ValueError("Uma pasta mudou de nome ou saiu do escopo. Faça outra varredura.")
            checked.add(identity)
        if fingerprint(api.get(move["id"])) != move["before"]:
            raise ValueError("Arquivo alterado desde a varredura. Gere novas sugestões.")

    cache = {}
    for move in selected:
        validate(move)
        destination = target_folder(api, move["targetBaseId"], move["path"], cache)
        if destination and any(i["name"] == move["name"] for i in api.children(destination)):
            raise ValueError("O destino passou a conter arquivo de mesmo nome.")
    result = {"status": "completed", "created": [], "moved": [], "renamed": [], "error": None}

    def progress():
        if on_progress:
            on_progress(result)

    try:
        cache = {}
        for move in selected:
            checked.clear()
            validate(move)
            destination = target_folder(api, move["targetBaseId"], move["path"], cache,
                                        created=result["created"], progress=progress)
            if any(i["name"] == move["name"] for i in api.children(destination)):
                raise ValueError("Colisão de nomes durante a execução.")
            api.move(move["id"], move["originParent"], destination)
            result["moved"].append({"id": move["id"], "from": move["originParent"], "to": destination})
            progress()
            if api.get(move["id"]).get("parents") != [destination]:
                raise ValueError("O Drive não confirmou a movimentação.")
    except Exception:  # noqa: BLE001 - expose partial results, never raw remote errors
        result.update(status="partial", error="Execução interrompida. Confira os movimentos já registrados e faça nova varredura.")
    return result
