"""Schemas for deterministic RF11 legal evidence and citation guards."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any, Literal


EvidenceIntent = Literal[
    "enumerate_violations",
    "legal_location_lookup",
    "point_lookup",
    "scenario_answer",
    "validity_lookup",
    "unknown",
]


@dataclass(frozen=True)
class ResolvedLegalLocation:
    legal_unit_id: str
    doc_id: str | None
    article: str | None
    clause: str | None
    point: str | None
    source: str

    def as_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class EvidenceWarning:
    code: str
    message: str
    detail: dict[str, Any] = field(default_factory=dict)

    def as_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class EvidencePack:
    pack_id: str
    query: str
    intent: EvidenceIntent
    primary_legal_units: list[str]
    expanded_legal_units: list[str]
    required_legal_units: list[str]
    allowed_chunk_ids: list[str]
    pack_context: list[dict[str, Any]]
    warnings: list[EvidenceWarning] = field(default_factory=list)
    pack_fingerprint: str | None = None

    def as_dict(self) -> dict[str, Any]:
        data = asdict(self)
        data["warnings"] = [warning.as_dict() for warning in self.warnings]
        return data


@dataclass
class CitationAuditResult:
    passed: bool
    invented_citations: list[str] = field(default_factory=list)
    legal_unit_id_citations: list[str] = field(default_factory=list)
    uncited_claims: list[str] = field(default_factory=list)
    missing_required_units: list[str] = field(default_factory=list)
    out_of_pack_mentions: list[str] = field(default_factory=list)
    validity_issues: list[str] = field(default_factory=list)
    repair_action: str = "none"
    warnings: list[str] = field(default_factory=list)

    def as_dict(self) -> dict[str, Any]:
        return asdict(self)

