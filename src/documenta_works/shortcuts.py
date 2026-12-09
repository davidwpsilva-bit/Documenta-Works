"""Owned, per-user graphical launchers. Installation never launches a process."""

import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

from .paths import atomic_json, operation_lock


OWNER = "documenta-works-shortcuts"
RECEIPT = "shortcuts.json"


def _safe(path):
    path = Path(path)
    if not path.is_absolute() or any(p.is_symlink() for p in (path, *path.parents)):
        raise ValueError("Caminho relativo ou simbólico recusado; arquivos preservados.")
    return path


def _context(paths, home=None, platform=None):
    config = _safe(paths.config)
    platform = platform or getattr(paths, "platform", None)
    home = home if home is not None else getattr(paths, "home", None)
    if home is None:
        if config.name == "documenta-works" and config.parent.name == ".config":
            home = config.parent.parent
            platform = platform or "linux"
        elif config.parts[-4:] == ("AppData", "Local", "DocumentaWorks", "config"):
            home = config.parents[3]
            platform = platform or "windows"
        else:
            raise ValueError("Informe home explicitamente para caminhos personalizados.")
    platform = platform or ("windows" if sys.platform == "win32" else "linux")
    if platform not in {"linux", "wsl", "windows"}:
        raise ValueError("Sistema ainda não suportado.")
    return _safe(home), platform


def _target(home, platform):
    if platform == "windows":
        return (
            home
            / "AppData/Roaming/Microsoft/Windows/Start Menu/Programs/Documenta Works/Abrir Documenta Works.vbs"
        )
    return home / ".local/share/applications/documenta-works.desktop"


def _receipt(path):
    _safe(path)
    if not path.exists():
        return None
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(value, dict) or value.get("owner") != OWNER:
            raise ValueError
        home = _safe(value["home"])
        if value["platform"] not in {"linux", "wsl", "windows"}:
            raise ValueError
        target = _safe(_target(home, value["platform"]))
        if value["shortcut"] != str(target):
            raise ValueError
        return value
    except (KeyError, TypeError, ValueError, OSError):
        raise ValueError("Recibo desconhecido ou alterado; arquivos preservados.") from None


def _owned(target, receipt):
    _safe(target)
    if target.exists() and (
        receipt is None
        or receipt["shortcut"] != str(target)
        or hashlib.sha256(target.read_bytes()).hexdigest() != receipt.get("sha256")
    ):
        raise ValueError("Atalho pessoal ou alterado preservado.")


def _desktop_arg(value):
    # Desktop Exec quoting is parsed after the desktop string escape layer.
    value = str(value).replace("%", "%%")
    value = "".join("\\" + c if c in '\\"`$' else c for c in value)
    return '"' + value.replace("\\", "\\\\") + '"'


def _content(python, platform):
    if platform == "windows":
        windowless = python.with_name("pythonw.exe")
        if windowless.is_file():
            python = windowless
    args = [str(python), "-I", "-m", "documenta_works.bootstrap", "open"]
    if any(any(c in arg for c in "\r\n\x00") for arg in args):
        raise ValueError("Caracteres de controle recusados.")
    if platform == "windows":
        command = subprocess.list2cmdline(args).replace('"', '""')
        return (
            "Option Explicit\r\nDim shell\r\n"
            'Set shell = CreateObject("WScript.Shell")\r\n'
            f'shell.Run "{command}", 0, False\r\n'
        ).encode("utf-16")
    return (
        "[Desktop Entry]\nType=Application\nName=Documenta Works\n"
        "Comment=Abrir Documenta Works\nTerminal=false\nExec="
        + " ".join(_desktop_arg(arg) for arg in args)
        + "\n"
    ).encode("utf-8")


def _write_shortcut(target, content, mode=None):
    _safe(target)
    fd, name = tempfile.mkstemp(prefix=".dw-shortcut-", dir=target.parent)
    try:
        with os.fdopen(fd, "wb") as handle:
            handle.write(content)
            handle.flush()
            os.fsync(handle.fileno())
        if mode is not None:
            os.chmod(name, mode)
        os.replace(name, target)
    finally:
        if os.path.exists(name):
            os.unlink(name)


def install_shortcuts(paths, python=None, home=None, platform=None):
    """Install or update a hash-owned shortcut; return shortcut and receipt paths.

    Unknown files, malformed receipts and symlink paths raise ValueError without
    replacing them. Explicit home/platform override optional paths attributes.
    """
    home, platform = _context(paths, home, platform)
    runtime = Path(python if python is not None else sys.executable)
    if not runtime.is_absolute():
        raise ValueError("Python deve ser um caminho absoluto.")
    content = _content(runtime, platform)
    target = _safe(_target(home, platform))
    receipt_path = _safe(Path(paths.config) / RECEIPT)
    with operation_lock(Path(paths.config) / "shortcuts.lock"):
        receipt = _receipt(receipt_path)
        if receipt and receipt["shortcut"] != str(target):
            raise ValueError("Recibo pertence a outro destino; preservado.")
        _owned(target, receipt)
        target.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        previous = target.read_bytes() if target.exists() else None
        previous_mode = target.stat().st_mode & 0o777 if previous is not None else None
        changed = previous != content
        if changed:
            _write_shortcut(target, content, previous_mode)
        try:
            atomic_json(
                receipt_path,
                {
                    "owner": OWNER,
                    "home": str(home),
                    "platform": platform,
                    "shortcut": str(target),
                    "sha256": hashlib.sha256(content).hexdigest(),
                },
            )
        except (OSError, ValueError):
            # Restore only our just-written bytes; preserve concurrent personal edits.
            if changed:
                _safe(target)
                if target.exists() and target.read_bytes() == content:
                    if previous is None:
                        target.unlink()
                    else:
                        _write_shortcut(target, previous, previous_mode)
            raise
    return {"shortcut": str(target), "receipt": str(receipt_path)}


def remove_shortcuts(paths):
    """Remove only the receipt's unedited shortcut; report preserved artifacts."""
    receipt_path = Path(paths.config) / RECEIPT
    result = {"removed": [], "preserved": []}
    try:
        _safe(receipt_path)
        if not receipt_path.exists():
            return result
        home, platform = _context(paths)
        with operation_lock(Path(paths.config) / "shortcuts.lock"):
            receipt = _receipt(receipt_path)
            if receipt["home"] != str(home) or receipt["platform"] != platform:
                raise ValueError("Recibo pertence a outro contexto; preservado.")
            target = Path(receipt["shortcut"])
            _owned(target, receipt)
            if target.exists():
                target.unlink()
                result["removed"].append(str(target))
            receipt_path.unlink()
    except (ValueError, OSError, RuntimeError):
        result["preserved"].append(str(receipt_path))
    return result
