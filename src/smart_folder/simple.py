from __future__ import annotations

from .models import Category, Operation, OrganizationPlan, ScanResult

EXTENSION_GROUPS = {
    ".pdf": "PDFs",
    ".png": "Imagens",
    ".jpg": "Imagens",
    ".jpeg": "Imagens",
    ".gif": "Imagens",
    ".xlsx": "Planilhas",
    ".xls": "Planilhas",
    ".csv": "Planilhas",
    ".docx": "Documentos",
    ".doc": "Documentos",
    ".txt": "Documentos",
    ".pptx": "Apresentacoes",
    ".ppt": "Apresentacoes",
    ".zip": "Compactados",
    ".tar": "Compactados",
    ".gz": "Compactados",
}


def build_simple_plan(scan: ScanResult) -> OrganizationPlan:
    operations: list[Operation] = []
    used_categories: set[str] = set()
    for file in scan.files:
        category = EXTENSION_GROUPS.get(file.extension)
        if category is None or "/" in file.path:
            continue
        used_categories.add(category)
        operations.append(
            Operation(
                source=file.path,
                destination=f"{category}/{file.path}",
                confidence=1.0,
                reason=f"Regra determinística para a extensão {file.extension or '(sem extensão)'}.",
            )
        )
    return OrganizationPlan(
        categories=[
            Category(path=name, reason="Agrupamento por extensão")
            for name in sorted(used_categories)
        ],
        operations=operations,
    )
