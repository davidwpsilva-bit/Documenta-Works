"""Local selection drafts, separate from active scope and credential storage."""

import hashlib
import json
import re

from .folder_scope import parse_selection
from .paths import atomic_json, context_key


def account_key(account):
    if not isinstance(account, str) or not account:
        raise ValueError("Conta inválida.")
    return hashlib.sha256(account.encode()).hexdigest()


def _path(paths, owner):
    if not isinstance(owner, str) or not re.fullmatch(r"[a-f0-9]{64}", owner):
        raise ValueError("Seleção local inválida.")
    target = paths.config / "folder-selections" / (owner + ".json")
    if target.is_symlink() or any(p.is_symlink() for p in target.parents):
        raise ValueError("Caminho de seleção local inválido.")
    return target


def load(paths, account=None):
    pointer = paths.config / "last-folder-selection.json"
    if account is not None:
        owner = account_key(account)
    elif pointer.is_file() and not pointer.is_symlink():
        owner = json.loads(pointer.read_text(encoding="utf-8"))["owner"]
    else:
        return "", None
    path = _path(paths, owner)
    if not path.exists():
        return owner, None
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict) or data.get("schemaVersion") != 1 or data.get("owner") != owner:
        raise ValueError("Seleção local incompatível.")
    folders = data.get("folders")
    if not isinstance(folders, list) or len(folders) > 100:
        raise ValueError("Seleção local inválida.")
    ids = []
    for item in folders:
        if not isinstance(item, dict) or not isinstance(item.get("name"), str):
            raise ValueError("Seleção local inválida.")
        ids.append(item.get("id"))
        if len(item["name"]) > 300:
            raise ValueError("Nome de pasta inválido.")
    if ids and (parse_selection(ids)[0] != sorted(set(ids)) or len(ids) != len(set(ids))):
        raise ValueError("Seleção local inválida.")
    # Never accept a URL or opaque secret field as a persisted folder ID.
    if any(not re.fullmatch(r"[A-Za-z0-9_-]{1,200}", fid) for fid in ids):
        raise ValueError("Seleção local inválida.")
    return owner, folders


def save(paths, account, items, vault):
    if not isinstance(items, list) or len(items) > 100:
        raise ValueError("Selecione até 100 pastas.")
    values, names = [], {}
    for item in items:
        if not isinstance(item, dict) or not isinstance(item.get("value"), str):
            raise ValueError("Seleção inválida.")
        value = item["value"]
        roots, _ = parse_selection([value])
        name = item.get("name", roots[0])
        if not isinstance(name, str) or not name.strip() or len(name) > 300:
            raise ValueError("Nome de pasta inválido.")
        values.append(value)
        names[roots[0]] = name
    roots, keys = parse_selection(values) if values else ([], {})
    owner, old = load(paths, account)
    old = {f["id"]: f for f in old or []}
    folders = []
    for rid in roots:
        item = {"id": rid, "name": names[rid]}
        ref = "folder-selection-resource-" + context_key(account, rid)
        if rid in keys:
            vault.put(ref, keys[rid].encode())
            item["resourceKeyRef"] = ref
        elif old.get(rid, {}).get("resourceKeyRef") == ref:
            item["resourceKeyRef"] = ref
        folders.append(item)
    atomic_json(_path(paths, owner), {"schemaVersion": 1, "owner": owner, "folders": folders})
    atomic_json(paths.config / "last-folder-selection.json", {"owner": owner})
    return owner, folders


def resource_keys(paths, account, roots, vault):
    _, folders = load(paths, account)
    keys = {}
    for item in folders or []:
        rid = item["id"]
        ref = "folder-selection-resource-" + context_key(account, rid)
        if rid in roots and item.get("resourceKeyRef") == ref:
            value = vault.get(ref)
            keys[rid] = value.decode() if isinstance(value, bytes) else value
    return keys
