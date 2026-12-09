from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path


def append_history(
    history_file: Path, *, root: Path, mode: str, files: int, operations: int, result: str
) -> None:
    history_file.parent.mkdir(parents=True, exist_ok=True)
    record = {
        "timestamp": datetime.now(UTC).isoformat(),
        "root": str(root),
        "mode": mode,
        "files": files,
        "operations": operations,
        "result": result,
    }
    with history_file.open("a", encoding="utf-8") as stream:
        stream.write(json.dumps(record, ensure_ascii=False) + "\n")
