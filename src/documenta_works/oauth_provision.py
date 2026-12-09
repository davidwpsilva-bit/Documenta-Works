"""Provision public desktop app configuration, never account tokens or vault data."""

import os
from pathlib import Path

from .desktop_oauth import read_client, validate_client
from .paths import atomic_json, resolve_paths


def normalize_path(value):
    value = value.strip()
    if len(value) > 1 and value[0] == value[-1] and value[0] in {'"', "'"}:
        value = value[1:-1]
    return Path(os.path.expandvars(value)).expanduser()


def import_client(filename, paths=None):
    return import_client_data(read_client(normalize_path(str(filename))), paths)


def import_client_data(config, paths=None):
    paths = paths or resolve_paths()
    config = validate_client(config)
    target = paths.config / "google-oauth-client.json"
    if target.is_symlink() or any(p.is_symlink() for p in target.parents):
        raise ValueError("Destino de configuração simbólico recusado.")
    if target.exists():
        previous = read_client(target)
        return {
            "status": "already_configured" if previous == config else "existing_preserved",
            "message": "Configuração OAuth existente preservada; nenhuma conta foi alterada.",
        }
    atomic_json(target, config)
    return {
        "status": "imported",
        "message": "Configuração OAuth corporativa preparada; login individual ainda necessário.",
    }
