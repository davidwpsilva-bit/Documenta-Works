from __future__ import annotations

import json
import re
from typing import Any

from .models import Category, Operation, OrganizationPlan, ReviewState


def _json_candidates(text: str) -> list[str]:
    candidates = re.findall(
        r"```(?:json)?\s*(\{.*?\})\s*```", text, flags=re.DOTALL | re.IGNORECASE
    )
    starts = [index for index, char in enumerate(text) if char == "{"]
    decoder = json.JSONDecoder()
    for start in starts:
        try:
            _, length = decoder.raw_decode(text[start:])
            candidates.append(text[start : start + length])
        except json.JSONDecodeError:
            continue
    return candidates


def parse_plan(text: str) -> OrganizationPlan:
    payload: Any = None
    for candidate in _json_candidates(text):
        try:
            value = json.loads(candidate)
        except json.JSONDecodeError:
            continue
        if isinstance(value, dict) and isinstance(value.get("operations"), list):
            payload = value
            break
    if payload is None:
        raise ValueError("A resposta do agente não contém um plano JSON reconhecível")

    categories: list[Category] = []
    for item in payload.get("categories", []):
        if isinstance(item, dict) and isinstance(item.get("path"), str):
            categories.append(Category(path=item["path"], reason=str(item.get("reason", ""))))

    operations: list[Operation] = []
    for item in payload["operations"]:
        if not isinstance(item, dict):
            continue
        source = item.get("source")
        destination = item.get("destination")
        if not isinstance(source, str) or not isinstance(destination, str):
            continue
        try:
            confidence = float(item.get("confidence", 0))
        except (TypeError, ValueError):
            confidence = -1
        review = str(item.get("status", "")).upper() in {"NEEDS_REVIEW", "NEEDS_INSPECTION"}
        operations.append(
            Operation(
                source=source,
                destination=destination,
                confidence=confidence,
                reason=str(item.get("reason", "Sem justificativa")),
                state=ReviewState.NEEDS_REVIEW if review else ReviewState.READY,
                approved=not review,
            )
        )
    if not operations:
        raise ValueError("O plano não contém operações válidas")
    return OrganizationPlan(categories=categories, operations=operations, raw_response=text)
