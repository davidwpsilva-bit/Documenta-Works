"""Resolve o nome real de pastas adicionadas por link/ID (so metadado `name`, sem conteudo)."""

import re
import time

from .drive import FOLDER

PLACEHOLDER = re.compile(r"^Pasta por (?:link|ID) · ")
RETRY_AFTER_SECONDS = 300


def is_placeholder(name):
    return isinstance(name, str) and bool(PLACEHOLDER.match(name))


def display_name(real_name):
    return f"{real_name.strip()} (pasta)"


def fetch_name(api, folder_id):
    """Nome de exibicao da pasta, ou None se indisponivel (rede, permissao, nao e pasta)."""
    try:
        item = api.get(folder_id)
    except Exception:
        return None
    if not isinstance(item, dict):
        return None
    name = item.get("name")
    if item.get("mimeType") != FOLDER or item.get("trashed") or not isinstance(name, str) or not name.strip():
        return None
    return display_name(name[:280])


class NameCache:
    """Cache em memoria: acerto vale ate fechar o app; falha so e repetida apos um intervalo."""

    def __init__(self, clock=time.monotonic):
        self.names, self.failed_at, self.clock = {}, {}, clock

    def resolve(self, api, folder_id):
        if folder_id in self.names:
            return self.names[folder_id]
        failed = self.failed_at.get(folder_id)
        if failed is not None and self.clock() - failed < RETRY_AFTER_SECONDS:
            return None
        name = fetch_name(api, folder_id)
        if name is None:
            self.failed_at[folder_id] = self.clock()
            return None
        self.names[folder_id] = name
        self.failed_at.pop(folder_id, None)
        return name

    def apply(self, api, folders):
        """Copia de `folders` (dicts com id/name) trocando rotulos-padrao pelo nome real."""
        out = []
        for folder in folders:
            real = self.resolve(api, folder["id"]) if is_placeholder(folder["name"]) else None
            out.append(dict(folder, name=real) if real else dict(folder))
        return out
