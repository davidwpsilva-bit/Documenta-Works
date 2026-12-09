"""Pure stdlib validation shared by the application and corporate package builder."""

import json
from pathlib import Path
import stat

AUTH_URI = "https://accounts.google.com/o/oauth2/auth"
TOKEN_URI = "https://oauth2.googleapis.com/token"
ALLOWED = {
    "client_id",
    "client_secret",
    "project_id",
    "auth_uri",
    "token_uri",
    "auth_provider_x509_cert_url",
    "redirect_uris",
}


def validate_client(config):
    if not isinstance(config, dict) or set(config) != {"installed"}:
        raise ValueError("Use somente a configuração do cliente OAuth Desktop aprovado.")
    client = config["installed"]
    if (
        not isinstance(client, dict)
        or set(client) - ALLOWED
        or not isinstance(client.get("client_id"), str)
        or not client["client_id"]
        or client.get("auth_uri") != AUTH_URI
        or client.get("token_uri") != TOKEN_URI
    ):
        raise ValueError("Configuração OAuth Desktop inválida; tokens de usuário não são aceitos.")
    for key, value in client.items():
        if key == "redirect_uris":
            if not isinstance(value, list) or not all(isinstance(v, str) for v in value):
                raise ValueError("Configuração OAuth Desktop inválida.")
        elif not isinstance(value, str):
            raise ValueError("Configuração OAuth Desktop inválida.")
    return config


def read_client(filename):
    path = Path(filename)
    try:
        if path.is_symlink() or any(p.is_symlink() for p in path.parents):
            raise ValueError("Configuração simbólica recusada.")
        info = path.stat()
        if not stat.S_ISREG(info.st_mode) or info.st_size > 65536:
            raise ValueError("Configuração OAuth maior que o permitido.")
        return validate_client(json.loads(path.read_text(encoding="utf-8-sig")))
    except (OSError, UnicodeError, json.JSONDecodeError):
        raise ValueError(
            "Não foi possível ler a configuração OAuth Desktop; confira o arquivo e o caminho."
        ) from None
