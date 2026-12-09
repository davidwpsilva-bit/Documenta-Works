from pathlib import Path

from smart_folder.prompt import build_organization_prompt
from smart_folder.scanner import scan_folder


def test_prompt_contains_metadata_not_content(tmp_path: Path) -> None:
    secret_content = "CONTEUDO_QUE_NAO_DEVE_IR"
    (tmp_path / "ticket.pdf").write_text(secret_content)
    prompt = build_organization_prompt(scan_folder(tmp_path))
    assert "ticket.pdf" in prompt
    assert secret_content not in prompt
    assert "não execute ferramentas" in prompt


def test_prompt_excludes_files_already_inside_folders(tmp_path: Path) -> None:
    (tmp_path / "solto.pdf").write_text("demo")
    (tmp_path / "FinOps").mkdir()
    (tmp_path / "FinOps" / "ja-organizado.pdf").write_text("demo")
    prompt = build_organization_prompt(scan_folder(tmp_path))
    assert "solto.pdf" in prompt
    assert "FinOps" in prompt
    assert "ja-organizado.pdf" not in prompt
    assert "somente os arquivos soltos" in prompt
