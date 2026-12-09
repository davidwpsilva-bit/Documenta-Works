from pathlib import Path

from smart_folder.scanner import scan_folder
from smart_folder.simple import build_simple_plan


def test_simple_organizer_is_deterministic_and_top_level_only(tmp_path: Path) -> None:
    (tmp_path / "report.pdf").write_bytes(b"pdf")
    (tmp_path / "photo.png").write_bytes(b"png")
    (tmp_path / "existing").mkdir()
    (tmp_path / "existing" / "old.pdf").write_bytes(b"pdf")
    plan = build_simple_plan(scan_folder(tmp_path))
    assert [(op.source, op.destination) for op in plan.operations] == [
        ("photo.png", "Imagens/photo.png"),
        ("report.pdf", "PDFs/report.pdf"),
    ]
