from __future__ import annotations

from dataclasses import dataclass, field
from enum import StrEnum
from pathlib import Path


class ReviewState(StrEnum):
    READY = "READY"
    NEEDS_REVIEW = "NEEDS_REVIEW"
    CONFLICT = "CONFLICT"
    INVALID = "INVALID"


@dataclass(frozen=True, slots=True)
class FileMetadata:
    path: str
    extension: str
    size: int
    modified_at: str


@dataclass(frozen=True, slots=True)
class Category:
    path: str
    reason: str


@dataclass(slots=True)
class Operation:
    source: str
    destination: str
    confidence: float
    reason: str
    state: ReviewState = ReviewState.READY
    issue: str | None = None
    approved: bool = True


@dataclass(slots=True)
class OrganizationPlan:
    categories: list[Category] = field(default_factory=list)
    operations: list[Operation] = field(default_factory=list)
    raw_response: str | None = None


@dataclass(frozen=True, slots=True)
class ScanResult:
    root: Path
    files: list[FileMetadata]
    directories: list[str]


@dataclass(frozen=True, slots=True)
class ExecutionResult:
    moved: int
    skipped: int
    conflicts: int
    errors: tuple[str, ...] = ()
