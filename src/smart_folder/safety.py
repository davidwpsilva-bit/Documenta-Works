from __future__ import annotations

import os
from pathlib import Path, PurePosixPath

from .models import ExecutionResult, OrganizationPlan, ReviewState


def _safe_relative(value: str) -> PurePosixPath:
    candidate = PurePosixPath(value.replace("\\", "/"))
    if (
        candidate.is_absolute()
        or not candidate.parts
        or any(part in {"", ".", ".."} for part in candidate.parts)
    ):
        raise ValueError("path deve ser relativo, normalizado e sem '..'")
    return candidate


def _resolve_inside(root: Path, relative: str, *, require_exists: bool) -> Path:
    rel = _safe_relative(relative)
    candidate = root.joinpath(*rel.parts)
    resolved = candidate.resolve(strict=require_exists)
    if not resolved.is_relative_to(root):
        raise ValueError("path escapa de allowedRoot")
    return resolved


def validate_plan(root: Path, plan: OrganizationPlan) -> OrganizationPlan:
    root = root.expanduser().resolve(strict=True)
    seen_sources: set[str] = set()
    seen_destinations: set[str] = set()

    for op in plan.operations:
        explicitly_needs_review = op.state is ReviewState.NEEDS_REVIEW or not op.approved
        op.state = ReviewState.READY
        op.issue = None
        try:
            source = _resolve_inside(root, op.source, require_exists=True)
            destination = _resolve_inside(root, op.destination, require_exists=False)
            if not source.is_file() or source.is_symlink():
                raise ValueError("origem não é arquivo regular ou é symlink")
            if source == destination:
                raise ValueError("origem e destino são iguais")
            if op.source in seen_sources:
                raise ValueError("origem duplicada no plano")
            if op.destination in seen_destinations:
                raise ValueError("destino duplicado no plano")
            if destination.exists():
                op.state = ReviewState.CONFLICT
                op.issue = "destino já existe; overwrite bloqueado"
            elif not 0 <= op.confidence <= 1:
                raise ValueError("confidence deve estar entre 0 e 1")
            elif explicitly_needs_review or op.confidence < 0.70:
                op.state = ReviewState.NEEDS_REVIEW
                op.issue = (
                    "revisão solicitada pelo agente"
                    if explicitly_needs_review
                    else "baixa confiança"
                )
                op.approved = False
            seen_sources.add(op.source)
            seen_destinations.add(op.destination)
        except (OSError, ValueError) as exc:
            op.state = ReviewState.INVALID
            op.issue = str(exc)
            op.approved = False
    return plan


def execute_plan(root: Path, plan: OrganizationPlan) -> ExecutionResult:
    root = root.expanduser().resolve(strict=True)
    # Preserve explicit human approvals across the final safety revalidation.
    approved_before_validation = {id(op) for op in plan.operations if op.approved}
    validate_plan(root, plan)
    for op in plan.operations:
        if id(op) in approved_before_validation and op.state is ReviewState.NEEDS_REVIEW:
            op.approved = True
    moved = skipped = conflicts = 0
    errors: list[str] = []

    for op in plan.operations:
        if not op.approved or op.state in {ReviewState.INVALID, ReviewState.CONFLICT}:
            skipped += 1
            conflicts += op.state is ReviewState.CONFLICT
            continue
        try:
            source = _resolve_inside(root, op.source, require_exists=True)
            destination = _resolve_inside(root, op.destination, require_exists=False)
            destination.parent.mkdir(parents=True, exist_ok=True)
            # Recheck after mkdir to narrow the validation/execution race window.
            if destination.exists():
                conflicts += 1
                skipped += 1
                continue
            os.rename(source, destination)
            moved += 1
        except OSError as exc:
            errors.append(f"{op.source}: {exc}")
            skipped += 1

    # Remove only empty directories created by a partially failed plan is intentionally omitted.
    return ExecutionResult(moved=moved, skipped=skipped, conflicts=conflicts, errors=tuple(errors))
