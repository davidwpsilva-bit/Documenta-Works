"""Conservative identity reconciliation. Folder names are suggestions, never identity proof."""
from __future__ import annotations

import re
import json
from pathlib import Path
import unicodedata
from collections import defaultdict


def normalize(value: str) -> str:
    text = unicodedata.normalize("NFKD", value.casefold()).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]", "", text)


def reconcile_clients(triskelion: list[dict], tiflux: list[dict], gdrive: list[dict]) -> list[dict]:
    preferences = json.loads((Path(__file__).with_name("panel_data") / "preferred_client_names.json").read_text())
    nodes = [(source, record) for source, records in
             (("triskelion", triskelion), ("tiflux", tiflux), ("gdrive", gdrive)) for record in records]
    parent = list(range(len(nodes)))
    docs = [{r.get("cnpj")} - {None, ""} for _, r in nodes]
    issues = defaultdict(set)

    def find(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    def join(a, b):
        a, b = find(a), find(b)
        if a != b:
            parent[b] = a
            docs[a] |= docs[b]

    by_doc = {}
    tf_ids = {}
    for i, (source, record) in enumerate(nodes):
        if source == "tiflux":
            tf_ids[record["id"]] = i
        doc = record.get("cnpj")
        if doc:
            if doc in by_doc:
                join(i, by_doc[doc])
            else:
                by_doc[doc] = i

    # Assess the entire reference graph before any join: a no-CNPJ record cannot
    # become a bridge between incompatible legal entities, regardless of input order.
    edges = []
    adjacency = defaultdict(set)
    for i, (source, record) in enumerate(nodes):
        if source == "triskelion":
            for ref in record.get("tifluxIds", []):
                if ref in tf_ids:
                    a, b = find(i), find(tf_ids[ref])
                    edges.append((i, tf_ids[ref]))
                    adjacency[a].add(b)
                    adjacency[b].add(a)
    visited, blocked = set(), set()
    for start in adjacency:
        if start in visited:
            continue
        component, todo = set(), [start]
        while todo:
            node = todo.pop()
            if node in component:
                continue
            component.add(node)
            todo.extend(adjacency[node] - component)
        visited |= component
        if len(set().union(*(docs[n] for n in component))) > 1:
            blocked |= component
    for a, b in edges:
        if find(a) in blocked or find(b) in blocked:
            issues[a].add("ID referenciado com CNPJs divergentes; vínculo não aplicado.")
            issues[b].add("ID referenciado com CNPJs divergentes; vínculo não aplicado.")
        else:
            join(a, b)

    groups = defaultdict(list)
    for i in range(len(nodes)):
        groups[find(i)].append(i)
    rows = []
    for indexes in groups.values():
        grouped = {s: [nodes[i][1] for i in indexes if nodes[i][0] == s]
                   for s in ("triskelion", "tiflux", "gdrive")}
        first_source = next(s for s in grouped if grouped[s])
        first = grouped[first_source][0]
        documents = {nodes[i][1].get("cnpj") for i in indexes} - {None, ""}
        notes = sorted(set().union(*(issues[i] for i in indexes)))
        if any(len(grouped[s]) > 1 for s in grouped):
            notes.append("Múltiplos cadastros na mesma fonte para o CNPJ; revisar duplicidade.")
        rows.append({"id": first_source + ":" + first["id"], "name": first["name"],
                     "cnpj": next(iter(documents), ""), **grouped,
                     "coverage": sum(bool(v) for v in grouped.values()),
                     "review": bool(notes), "notes": notes, "candidates": []})

    for row in rows:
        preferred = preferences.get(row["cnpj"])
        if preferred:
            row["name"] = preferred["name"]
            row["nameReference"] = preferred["reference"]

    names = defaultdict(set)
    lookup = {r["id"]: r for r in rows}
    for row in rows:
        for source in ("triskelion", "tiflux", "gdrive"):
            for record in row[source]:
                variants = [record["name"], record.get("social", ""), *record.get("aliases", [])]
                for variant in variants:
                    key = normalize(variant)
                    if key:
                        names[key].add(row["id"])
    for row in rows:
        candidates = set()
        for source in ("triskelion", "tiflux", "gdrive"):
            for record in row[source]:
                for variant in [record["name"], record.get("social", ""), *record.get("aliases", [])]:
                    candidates |= names.get(normalize(variant), set())
        candidates.discard(row["id"])
        # Suggestions must bridge different sources; preserve same-source duplicate folders.
        candidates = {c for c in candidates if any(bool(row[s]) != bool(lookup[c][s])
                      for s in ("triskelion", "tiflux", "gdrive"))}
        if candidates:
            row["review"] = True
            row["notes"].append("Nome/apelido exato normalizado sugere vínculo; confirmar identidade.")
            row["candidates"] = [{"id": c, "name": lookup[c]["name"]}
                                 for c in sorted(candidates)]
        row["status"] = "Revisar" if row["review"] else (
            "Correspondência confirmada" if row["coverage"] > 1 else "Sem correspondência confirmada")
    return sorted(rows, key=lambda r: (normalize(r["name"]), r["id"]))
