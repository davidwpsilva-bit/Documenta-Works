import json
import re
import unicodedata
from pathlib import Path

DATA = Path(__file__).with_name("panel_data")


def norm(v):
    return re.sub(
        r"[^a-z0-9]",
        "",
        unicodedata.normalize("NFD", str(v).lower()).encode("ascii", "ignore").decode(),
    )


def build_analytics(sources):
    baseline = json.loads(
        (DATA / "topicos_clientes_ativos_identificados_2026-10-30.json").read_text()
    )
    base = json.loads((DATA / "base.json").read_text())
    names = {norm(n) for n in base}

    def groups(records):
        out = {}
        for r in records:
            c = re.sub(r"\D", "", r.get("cnpj") or "")
            key = "cnpj:" + c[:8] if len(c) == 14 else "nome:" + norm(r.get("name"))
            out.setdefault(key, []).append(r)
        return out

    tf = groups(sources["tiflux"]["records"])
    tr = groups(sources["triskelion"]["records"])
    identity_path = DATA / "identity_names.json"
    identities = json.loads(identity_path.read_text()) if identity_path.exists() else {}
    for source, data in sources.items():
        for record in data["records"]:
            identities[source + ":" + record["id"]] = record["name"]
    inventory_path = DATA / "inventory_latest.json"
    inventory = json.loads(inventory_path.read_text()) if inventory_path.exists() else None
    if inventory:
        rules = json.loads((DATA / "topicos_documentacao_tecnica_2026-10-30.json").read_text())[
            "temas"
        ]

        def text(v):
            return re.sub(
                r"[^a-z0-9]+",
                " ",
                unicodedata.normalize("NFD", v.lower()).encode("ascii", "ignore").decode(),
            )

        mappings = json.loads((DATA / "folder_associations.json").read_text())
        matched = {}
        revisable = 0
        for f in inventory["files"]:
            folder = f.get("clientFolder")
            if not folder:
                continue
            association = mappings.get(folder["id"], {})
            if association.get("confirmed"):
                matched[f["id"]] = norm(association["name"])
            elif norm(folder["name"]) in names:
                matched[f["id"]] = norm(folder["name"])
            elif association.get("review"):
                revisable += 1
        themes = []
        for rule in rules:
            hits = [f for f in inventory["files"] if re.search(rule["regra"], text(f["name"]))]
            known = [f for f in hits if f["id"] in matched]
            themes.append(
                {
                    "tema": rule["tema"],
                    "totalTema": len(hits),
                    "arquivosEmPastasDeAtivosIdentificados": len(known),
                    "clientesDistintos": len({matched[f["id"]] for f in known}),
                }
            )
        baseline = {
            "universoArquivos": len(inventory["files"]),
            "arquivosEmPastasAtivasIdentificadas": len(matched),
            "clientesDistintos": len(set(matched.values())),
            "arquivosEmPastasRevisaveis": revisable,
            "temas": themes,
            "inventoryDate": inventory["collectedAt"],
            "inventoryComplete": inventory["complete"],
            "inventoryFolders": inventory["folders"],
        }
    return {
        "identityNames": identities,
        "baseline": baseline,
        "referenceClients": len(base),
        "tifluxGroups": len(tf),
        "tifluxActiveGroups": sum(
            any(r.get("active") is True for r in rows) for rows in tf.values()
        ),
        "triskelionGroups": len(tr),
        "triskelionReferenceMatched": sum(
            any(norm(r.get("name")) in names for r in rows) for rows in tr.values()
        ),
        "sources": {
            k: {"status": v["status"], "updatedAt": v["updatedAt"]} for k, v in sources.items()
        },
    }
