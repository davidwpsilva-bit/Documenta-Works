"""Per-user paths; no pilot credentials or datasets."""

from dataclasses import dataclass
from pathlib import Path
import hashlib
import sys
import json
import os
import tempfile
from contextlib import contextmanager


@contextmanager
def operation_lock(path):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    try:
        fd = os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
    except FileExistsError:
        raise RuntimeError(
            "Outra operação está em andamento; verifique o lock com a TI se o processo foi interrompido."
        ) from None
    try:
        with os.fdopen(fd, "w") as handle:
            handle.write(str(os.getpid()))
        yield
    finally:
        path.unlink(missing_ok=True)


@dataclass(frozen=True)
class InstallPaths:
    config: Path
    data: Path
    releases: Path
    logs: Path
    launcher: Path
    home: Path | None = None
    platform: str | None = None


def resolve_paths(home=None, platform=None):
    home = Path(home or Path.home())
    platform = platform or ("windows" if sys.platform == "win32" else "linux")
    if platform == "windows":
        base = home / "AppData/Local/DocumentaWorks"
        return InstallPaths(
            base / "config",
            base / "data",
            base / "releases",
            base / "logs",
            base / "bin/documenta-works.cmd",
            home=home,
            platform="windows",
        )
    if platform not in {"linux", "wsl"}:
        raise ValueError("Sistema ainda não suportado.")
    return InstallPaths(
        home / ".config/documenta-works",
        home / ".local/share/documenta-works",
        home / ".local/share/documenta-works/releases",
        home / ".local/state/documenta-works",
        home / ".local/bin/documenta-works",
        home=home,
        platform=platform,
    )


def context_key(account_id, root_id):
    return hashlib.sha256(json.dumps([account_id, root_id]).encode()).hexdigest()


def atomic_json(path, value):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    if path.is_symlink():
        raise ValueError("Destino simbólico recusado.")
    fd, name = tempfile.mkstemp(prefix=".dw-", dir=path.parent)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(value, f, ensure_ascii=False)
            f.flush()
            os.fsync(f.fileno())
        os.replace(name, path)
    finally:
        if os.path.exists(name):
            os.unlink(name)
