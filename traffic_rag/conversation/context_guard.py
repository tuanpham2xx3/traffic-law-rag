"""RF12 guardrails for context-assisted answers."""

from __future__ import annotations

from dataclasses import dataclass

from .schema import FollowupResolution


@dataclass(frozen=True)
class ContextGuardResult:
    passed: bool
    code: str
    severity: str = "info"

    def as_dict(self) -> dict[str, str | bool]:
        return {"passed": self.passed, "code": self.code, "severity": self.severity}


def _all_chunk_ids(citations: list[str] | tuple[str, ...]) -> bool:
    return all("::" in str(item) for item in citations)


def guard_direct_intake_placement(*, route: str, resolver_ran: bool) -> ContextGuardResult:
    if route in {"smalltalk", "procedure_guidance"} and resolver_ran:
        return ContextGuardResult(False, "direct_intake_entered_legal_resolver", "error")
    return ContextGuardResult(True, "direct_intake_placement_ok")


def guard_context_answer(
    *,
    resolution: FollowupResolution,
    source_verdict: str,
    citations: list[str] | tuple[str, ...],
    used_assistant_text_as_evidence: bool = False,
    citation_audit_ran: bool = False,
) -> ContextGuardResult:
    if not resolution.is_followup:
        return ContextGuardResult(True, "not_followup")
    if used_assistant_text_as_evidence:
        return ContextGuardResult(False, "assistant_text_used_as_legal_evidence", "error")
    if source_verdict == "not_required":
        return ContextGuardResult(False, "legal_followup_not_required", "error")
    if citations and not _all_chunk_ids(citations):
        return ContextGuardResult(False, "non_chunk_id_citation", "error")
    if resolution.resolved and not citation_audit_ran:
        return ContextGuardResult(False, "citation_audit_missing_for_resolved_followup", "error")
    return ContextGuardResult(True, "context_answer_guard_ok")
