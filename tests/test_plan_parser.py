import pytest

from smart_folder.models import ReviewState
from smart_folder.plan_parser import parse_plan
from smart_folder.safety import validate_plan


def test_extracts_json_from_markdown() -> None:
    response = """Proposta:\n```json\n{"categories": [{"path": "FinOps", "reason": "custos"}], "operations": [{"source": "a.pdf", "destination": "FinOps/a.pdf", "confidence": 0.61, "reason": "ambíguo", "status": "NEEDS_REVIEW"}]}\n```"""
    plan = parse_plan(response)
    assert plan.operations[0].state is ReviewState.NEEDS_REVIEW
    assert not plan.operations[0].approved


def test_rejects_unstructured_answer() -> None:
    with pytest.raises(ValueError, match="não contém"):
        parse_plan("Vou organizar os arquivos depois.")


def test_validation_preserves_explicit_review(tmp_path) -> None:
    (tmp_path / "a.pdf").write_text("a")
    response = '{"operations":[{"source":"a.pdf","destination":"X/a.pdf","confidence":0.95,"reason":"incerto","status":"NEEDS_REVIEW"}]}'
    plan = validate_plan(tmp_path, parse_plan(response))
    assert plan.operations[0].state is ReviewState.NEEDS_REVIEW
    assert not plan.operations[0].approved
