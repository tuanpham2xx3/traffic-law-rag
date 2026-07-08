"""State model for the RF8 LangGraph-style experiment."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass
class LangGraphState:
    request_id: str
    query_type: str
    route_decision: str
    served_route: str
    served_retriever: str
    scenario_parse: dict[str, Any] = field(default_factory=dict)
    issues: list[dict[str, Any]] = field(default_factory=list)
    issue_evidence: list[dict[str, Any]] = field(default_factory=list)
    validated_citations: list[dict[str, Any]] = field(default_factory=list)
    validity_checks: list[dict[str, Any]] = field(default_factory=list)
    answer_hygiene_result: dict[str, Any] = field(default_factory=dict)
    fallback_used: bool = False
    fallback_reason: str | None = None
    safety_counters: dict[str, int] = field(default_factory=lambda: {
        "unsupported_issue_answer_count": 0,
        "cross_issue_citation_count": 0,
        "hard_reject_violation_count": 0,
        "answer_hygiene_leak_count": 0,
    })
    node_errors: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "request_id": self.request_id,
            "query_type": self.query_type,
            "route_decision": self.route_decision,
            "scenario_parse": self.scenario_parse,
            "issues": self.issues,
            "issue_evidence": self.issue_evidence,
            "validated_citations": self.validated_citations,
            "validity_checks": self.validity_checks,
            "answer_hygiene_result": self.answer_hygiene_result,
            "fallback_used": self.fallback_used,
            "fallback_reason": self.fallback_reason,
            "served_route": self.served_route,
            "served_retriever": self.served_retriever,
            "safety_counters": self.safety_counters,
            "node_errors": self.node_errors,
        }
