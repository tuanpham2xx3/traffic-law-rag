"""Schemas for deterministic legal unit indexes."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any, Literal


Level = Literal["article", "clause", "point", "section_or_paragraph", "unknown"]
WarningCode = Literal[
    "unparsed_chunk_id",
    "fallback_article_path",
    "location_mismatch",
    "duplicate_location",
    "missing_parent",
    "unknown_level",
]


@dataclass(frozen=True)
class LegalLocation:
    doc_id: str
    article: str | None = None
    clause: str | None = None
    point: str | None = None
    level: Level = "unknown"

    @property
    def legal_unit_id(self) -> str:
        parts = [self.doc_id]
        if self.article:
            parts.append(f"dieu_{self.article}")
        if self.clause:
            parts.append(f"khoan_{self.clause}")
        if self.point:
            parts.append(f"diem_{self.point}")
        return "::".join(parts)

    @property
    def parent_legal_unit_id(self) -> str | None:
        if self.point and self.article and self.clause:
            return "::".join([self.doc_id, f"dieu_{self.article}", f"khoan_{self.clause}"])
        if self.clause and self.article:
            return "::".join([self.doc_id, f"dieu_{self.article}"])
        return None

    def as_dict(self) -> dict[str, Any]:
        return asdict(self) | {
            "legal_unit_id": self.legal_unit_id,
            "parent_legal_unit_id": self.parent_legal_unit_id,
        }


@dataclass
class LegalUnit:
    chunk_id: str
    legal_unit_id: str
    doc_id: str
    level: Level
    article: str | None
    clause: str | None
    point: str | None
    article_path: dict[str, Any] | None = None
    heading_chain: list[str] = field(default_factory=list)
    parent_id: str | None = None
    parent_missing: bool = False
    children_ids: list[str] = field(default_factory=list)
    sibling_ids: list[str] = field(default_factory=list)
    validity: dict[str, Any] | None = None
    status_hint: str | None = None
    effective_date: str | None = None
    original_level: str | None = None

    def as_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class LegalIndexWarning:
    code: WarningCode | str
    chunk_id: str | None
    legal_unit_id: str | None
    message: str
    detail: dict[str, Any] = field(default_factory=dict)

    def as_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class BuildResult:
    unit_index: dict[str, Any]
    parent_child_index: dict[str, Any]
    location_index: dict[str, Any]
    sibling_index: dict[str, Any]
    manifest: dict[str, Any]
    validation_report: dict[str, Any]
    warnings: list[LegalIndexWarning]

