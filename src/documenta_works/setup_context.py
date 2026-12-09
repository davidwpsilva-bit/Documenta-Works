"""One-use agent hints: form defaults only, no credentials or implicit actions."""

import json
from pathlib import Path
import re
import stat
from urllib.parse import urlsplit

NAME = "documenta-works-setup.json"
ALLOWED = {"schemaVersion", "assistant", "expectedEmail", "driveRoot"}
ERROR = (
    "Contexto de instalação inválido. Use somente IA, e-mail esperado e pasta; nunca credenciais."
)


def load_context(path, consume=False):
    path = Path(path)
    try:
        info = path.lstat()
        if not stat.S_ISREG(info.st_mode) or info.st_size > 8192:
            raise ValueError()
        if consume and (path.name != NAME or info.st_nlink != 1):
            raise ValueError()
        with path.open("rb") as source:
            raw = source.read(8193)
        if len(raw) > 8192:
            raise ValueError()
        data = json.loads(raw.decode("utf-8-sig"))
        if (
            not isinstance(data, dict)
            or set(data) - ALLOWED
            or type(data.get("schemaVersion")) is not int
            or data["schemaVersion"] != 1
        ):
            raise ValueError()
        defaults = {}
        for key in ("assistant", "expectedEmail", "driveRoot"):
            if key not in data:
                continue
            value = data[key]
            if not isinstance(value, str):
                raise ValueError()
            value = value.strip()
            if key == "assistant" and value not in {"codex", "kiro", "claude-code"}:
                raise ValueError()
            if key == "expectedEmail" and (
                len(value) > 254 or not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", value)
            ):
                raise ValueError()
            if key == "driveRoot":
                from .drive import parse_root

                if len(value) > 1024:
                    raise ValueError()
                if value.startswith("https://"):
                    url = urlsplit(value)
                    if url.username or url.password or url.fragment or url.port not in {None, 443}:
                        raise ValueError()
                parse_root(value)
            defaults[key] = value
        if consume:
            path.unlink()
        return defaults
    except Exception:
        raise ValueError(ERROR) from None
