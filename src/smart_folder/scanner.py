from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path

from .models import FileMetadata, ScanResult


def scan_folder(root: Path) -> ScanResult:
    root = root.expanduser().resolve(strict=True)
    if not root.is_dir():
        raise NotADirectoryError(root)

    files: list[FileMetadata] = []
    directories: list[str] = []
    # A raiz funciona como uma caixa de entrada. O conteúdo de subpastas existentes
    # pertence ao usuário e fica inteiramente fora do escopo da organização.
    for item in sorted(root.iterdir(), key=lambda path: path.name.lower()):
        if item.is_symlink():
            continue
        relative = item.name
        if item.is_dir():
            directories.append(relative)
            continue
        if not item.is_file():
            continue
        stat = item.stat()
        files.append(
            FileMetadata(
                path=relative,
                extension=item.suffix.lower(),
                size=stat.st_size,
                modified_at=datetime.fromtimestamp(stat.st_mtime, UTC).isoformat(),
            )
        )
    return ScanResult(root=root, files=files, directories=directories)
