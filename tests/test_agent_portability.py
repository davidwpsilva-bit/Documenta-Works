import json
import os
import subprocess
import sys
from pathlib import Path

from documenta_works.catalog import DocumentIndex
from documenta_works.paths import resolve_paths, context_key


def test_portable_index_without_associations(tmp_path):
    data = tmp_path / "Usuário Teste á"
    data.mkdir()
    (data / "inventory_latest.json").write_text(
        json.dumps(
            {
                "collectedAt": "2026-11-06T12:00:00Z",
                "complete": True,
                "files": [
                    {
                        "id": "f1",
                        "name": "Kickoff Árvore",
                        "clientFolder": {"id": "p1", "name": "Árvore"},
                        "path": ["Árvore"],
                        "mimeType": "application/pdf",
                    }
                ],
            }
        )
    )
    assert DocumentIndex(data).search("arvore", "kickoff")["total"] == 1


def test_core_import_isolated_without_original_project(tmp_path):
    import shutil

    package = Path(__file__).resolve().parents[1] / "src/documenta_works"
    shutil.copytree(
        package, tmp_path / "documenta_works", ignore=shutil.ignore_patterns("__pycache__")
    )
    proc = subprocess.run(
        [
            sys.executable,
            "-S",
            "-c",
            "from documenta_works.catalog import normalize; assert normalize('Árvore') == 'arvore'",
        ],
        cwd=tmp_path,
        env={"PATH": os.environ["PATH"]},
        capture_output=True,
    )
    assert proc.returncode == 0, proc.stderr


def test_paths_account_root_isolation(tmp_path):
    linux = resolve_paths(tmp_path / "Usuário Teste", "linux")
    windows = resolve_paths(tmp_path / "Usuário Teste", "windows")
    assert linux.data != windows.data
    assert context_key("a", "r") != context_key("b", "r") != context_key("b", "s")
    assert "user@example" not in context_key("user@example", "root")
