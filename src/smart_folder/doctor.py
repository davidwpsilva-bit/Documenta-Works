from __future__ import annotations

import asyncio
import shutil
import sys
from dataclasses import dataclass
from pathlib import Path

from .acp_client import KiroACPClient


@dataclass(frozen=True, slots=True)
class Check:
    name: str
    ok: bool
    detail: str


async def run_doctor(root: Path) -> list[Check]:
    checks = [
        Check("Python", sys.version_info >= (3, 11), sys.version.split()[0]),
        Check(
            "Textual",
            shutil.which("smart-folder") is not None or _has_textual(),
            "import disponível",
        ),
        Check(
            "kiro-cli",
            shutil.which("kiro-cli") is not None,
            shutil.which("kiro-cli") or "não encontrado",
        ),
    ]
    try:
        resolved = root.expanduser().resolve(strict=True)
        writable = resolved.is_dir() and _can_write(resolved)
        checks.append(Check("Diretório", writable, str(resolved)))
    except OSError as exc:
        checks.append(Check("Diretório", False, str(exc)))
        return checks

    if not checks[2].ok:
        return checks
    client = KiroACPClient(resolved)
    try:
        await asyncio.wait_for(client.initialize(), timeout=15)
        checks.append(Check("ACP initialize", True, "protocolo negociado"))
        session_id = await asyncio.wait_for(client.new_session(), timeout=15)
        checks.append(Check("ACP session/new", True, session_id))
    except Exception as exc:  # noqa: BLE001 - diagnóstico agrega falhas externas do processo ACP
        checks.append(Check("ACP", False, f"{type(exc).__name__}: {exc}"))
    finally:
        await client.stop()
    return checks


def _has_textual() -> bool:
    try:
        import textual  # noqa: F401
    except ImportError:
        return False
    return True


def _can_write(root: Path) -> bool:
    # No probe file: doctor remains strictly read-only.
    return root.stat().st_mode & 0o222 != 0
