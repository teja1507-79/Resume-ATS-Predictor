"""Typed data structures for resume parsing and ATS analysis."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any


@dataclass
class ParseResult:
    """Result of extracting plain text and layout signals from an uploaded resume."""

    text: str
    filename: str
    file_type: str
    file_size: int
    extraction_method: str
    warnings: list[str] = field(default_factory=list)
    has_tables: bool = False
    page_count_estimate: int = 1

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class CategoryScore:
    """Score breakdown for a single ATS evaluation dimension."""

    key: str
    label: str
    score: int
    max_score: int
    summary: str

    @property
    def percentage(self) -> int:
        if self.max_score <= 0:
            return 0
        return round((self.score / self.max_score) * 100)

    def to_dict(self) -> dict[str, Any]:
        data = asdict(self)
        data["percentage"] = self.percentage
        return data


@dataclass
class ImprovementItem:
    """An actionable recommendation explaining where and how to improve the resume."""

    priority: str  # critical | high | medium | low
    category: str
    title: str
    description: str
    action: str
    evidence: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)
