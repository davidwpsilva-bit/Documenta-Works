"""Persistent, reversible human decisions. API identities are never written back."""
import copy
import hashlib
import json
import os
import tempfile
from datetime import UTC, datetime
from pathlib import Path

SOURCES = ("triskelion", "tiflux", "gdrive")
NAME_NOTE = "Nome/apelido exato normalizado sugere vínculo; confirmar identidade."


def pair_id(left, right):
    return hashlib.sha256(json.dumps(sorted([left, right])).encode()).hexdigest()[:24]


class DecisionStore:
    def __init__(self, path=None):
        self.path = Path(path or Path.home() / ".local/share/smart-folder/link-decisions.json")

    def read(self):
        if not self.path.exists():
            return []
        try:
            data = json.loads(self.path.read_text())
            assert isinstance(data, list)
            for item in data:
                assert item["status"] in {"accepted", "review", "rejected"}
                assert item["id"] == pair_id(item["leftRef"], item["rightRef"])
            return data
        except (OSError, ValueError, AssertionError, KeyError, TypeError):
            raise ValueError("Arquivo de decisões inválido. Restaure a cópia local antes de continuar.") from None

    def save(self, left, right, status):
        if status not in {"accepted", "review", "rejected"} or left == right:
            raise ValueError("Decisão de vínculo inválida.")
        data = self.read()
        identity = pair_id(left, right)
        existing = next((item for item in data if item["id"] == identity), None)
        if existing is None:
            existing = {"id": identity, "leftRef": left, "rightRef": right, "history": []}
            data.append(existing)
        timestamp = datetime.now(UTC).isoformat()
        existing.update(status=status, updatedAt=timestamp)
        existing["history"].append({"status": status, "at": timestamp})
        self.path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        fd, temporary = tempfile.mkstemp(prefix=".decisions-", dir=self.path.parent)
        try:
            with os.fdopen(fd, "w") as out:
                json.dump(data, out, ensure_ascii=False)
                out.flush()
                os.fsync(out.fileno())
            os.replace(temporary, self.path)
        finally:
            if os.path.exists(temporary):
                os.unlink(temporary)


def apply_decisions(base_rows, decisions):
    rows = copy.deepcopy(base_rows)
    by_ref = {f"{s}:{record['id']}": i for i, row in enumerate(rows)
              for s in SOURCES for record in row[s]}
    links = {}
    for row in rows:
        for candidate in row["candidates"]:
            left, right = sorted([row["id"], candidate["id"]])
            links[pair_id(left, right)] = {"id": pair_id(left, right), "leftRef": left,
                                          "rightRef": right, "status": "review", "updatedAt": None}
    for item in decisions:
        links[item["id"]] = {k: v for k, v in item.items() if k != "history"}
    parents = list(range(len(rows)))

    def find(i):
        while parents[i] != i:
            parents[i] = parents[parents[i]]
            i = parents[i]
        return i

    for link in links.values():
        a, b = by_ref.get(link["leftRef"]), by_ref.get(link["rightRef"])
        link["available"] = a is not None and b is not None
        link["left"] = rows[a] if a is not None else None
        link["right"] = rows[b] if b is not None else None
        link["blocked"] = False
        if link["status"] == "accepted" and link["available"]:
            parents[find(b)] = find(a)
    components = {}
    for i in range(len(rows)):
        components.setdefault(find(i), []).append(i)
    blocked = set()
    for link in links.values():
        if link["status"] == "rejected" and link["available"]:
            a, b = by_ref[link["leftRef"]], by_ref[link["rightRef"]]
            if a != b and find(a) == find(b):
                blocked.add(find(a))
    # Invalidated decisions never partially merge a component.
    for link in links.values():
        if link["status"] == "accepted" and (not link["available"] or find(by_ref[link["leftRef"]]) in blocked):
            link["blocked"] = True
            link["status"] = "review"
            link["reason"] = "Cadastro ausente ou vínculo recusado em conflito."
    invalid_indexes = [i for i in range(len(rows)) if find(i) in blocked]
    for i in invalid_indexes:
        parents[i] = i
    groups = {}
    for i in range(len(rows)):
        groups.setdefault(find(i), []).append(i)
    merged, row_map = [], {}
    for indexes in groups.values():
        first = min((rows[i] for i in indexes), key=lambda r: (
            0 if r["triskelion"] else 1 if r["tiflux"] else 2, r["id"]))
        row = {k: copy.deepcopy(v) for k, v in first.items()}
        for s in SOURCES:
            row[s] = [record for i in indexes for record in rows[i][s]]
        row["cnpj"] = next((rows[i]["cnpj"] for i in indexes if rows[i]["cnpj"]), "")
        row["cnpjs"] = sorted({r.get("cnpj") for source in SOURCES for r in row[source] if r.get("cnpj")} | {rows[i]["cnpj"] for i in indexes if rows[i]["cnpj"]})
        row["notes"] = sorted({n for i in indexes for n in rows[i]["notes"] if n != NAME_NOTE})
        row["manualAccepted"] = len(indexes) > 1
        if row["manualAccepted"]:
            row["notes"].append("Vínculo aceito pelo usuário; organização física depende de plano aprovado.")
        if len(row["cnpjs"]) > 1 and row["manualAccepted"]:
            row["notes"].append("Vínculo aceito com CNPJs diferentes: possível filial ou alteração cadastral, conforme decisão humana; identificadores originais preservados.")
        row["coverage"] = sum(bool(row[s]) for s in SOURCES)
        row["candidates"] = []
        merged.append(row)
        for i in indexes:
            row_map[i] = row
    for link in links.values():
        if link["status"] == "review" and link["available"]:
            a, b = row_map[by_ref[link["leftRef"]]], row_map[by_ref[link["rightRef"]]]
            if a is not b:
                for row, other in [(a, b), (b, a)]:
                    if not any(c["id"] == other["id"] for c in row["candidates"]):
                        row["candidates"].append({"id": other["id"], "name": other["name"]})
    for row in merged:
        if row["candidates"]:
            row["notes"].append(NAME_NOTE)
        row["review"] = bool(row["candidates"] or any(
            "Vínculo aceito" not in note for note in row["notes"]))
        row["status"] = "Revisar" if row["review"] else (
            "Vínculo aceito" if row["manualAccepted"] else "Correspondência confirmada"
            if row["coverage"] > 1 else "Sem correspondência confirmada")
    # Return compact baseline endpoints, not merged cyclic object graphs.
    return merged, sorted(links.values(), key=lambda link: (link["status"] != "review", link["id"]))
