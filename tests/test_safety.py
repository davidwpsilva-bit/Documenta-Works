from pathlib import Path

import pytest

from smart_folder.models import Operation, OrganizationPlan, ReviewState
from smart_folder.safety import execute_plan, validate_plan


def plan(source: str, destination: str) -> OrganizationPlan:
    return OrganizationPlan(operations=[Operation(source, destination, 0.9, "teste")])


@pytest.mark.parametrize("destination", ["../fora.txt", "/tmp/fora.txt", "Pasta/../../fora.txt"])
def test_rejects_escape_paths(tmp_path: Path, destination: str) -> None:
    (tmp_path / "a.txt").write_text("a")
    result = validate_plan(tmp_path, plan("a.txt", destination))
    assert result.operations[0].state is ReviewState.INVALID


def test_rejects_symlink_escape(tmp_path: Path) -> None:
    outside = tmp_path.parent / "outside-smart-folder"
    outside.mkdir(exist_ok=True)
    (outside / "secret.txt").write_text("secret")
    (tmp_path / "link").symlink_to(outside, target_is_directory=True)
    result = validate_plan(tmp_path, plan("link/secret.txt", "Safe/secret.txt"))
    assert result.operations[0].state is ReviewState.INVALID


def test_never_overwrites(tmp_path: Path) -> None:
    (tmp_path / "a.txt").write_text("new")
    (tmp_path / "Docs").mkdir()
    (tmp_path / "Docs" / "a.txt").write_text("old")
    organization = validate_plan(tmp_path, plan("a.txt", "Docs/a.txt"))
    assert organization.operations[0].state is ReviewState.CONFLICT
    result = execute_plan(tmp_path, organization)
    assert result.moved == 0
    assert (tmp_path / "Docs" / "a.txt").read_text() == "old"


def test_moves_only_after_execute(tmp_path: Path) -> None:
    (tmp_path / "a.txt").write_text("a")
    organization = validate_plan(tmp_path, plan("a.txt", "Docs/a.txt"))
    assert (tmp_path / "a.txt").exists()
    result = execute_plan(tmp_path, organization)
    assert result.moved == 1
    assert (tmp_path / "Docs" / "a.txt").read_text() == "a"


def test_moves_needs_review_after_explicit_human_approval(tmp_path: Path) -> None:
    (tmp_path / "ambiguous.pdf").write_text("document")
    operation = Operation(
        "ambiguous.pdf",
        "Review/ambiguous.pdf",
        0.61,
        "classificação ambígua",
        state=ReviewState.NEEDS_REVIEW,
        approved=False,
    )
    organization = validate_plan(tmp_path, OrganizationPlan(operations=[operation]))
    assert organization.operations[0].state is ReviewState.NEEDS_REVIEW
    organization.operations[0].approved = True

    result = execute_plan(tmp_path, organization)

    assert result.moved == 1
    assert (tmp_path / "Review" / "ambiguous.pdf").read_text() == "document"
