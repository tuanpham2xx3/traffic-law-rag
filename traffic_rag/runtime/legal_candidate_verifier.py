"""Claim-level verifier for the RF15 legal-candidate route."""

from __future__ import annotations

from typing import Any, Mapping

from traffic_rag.runtime.legal_candidate_gate import verify_legal_candidate_answer
from traffic_rag.runtime.legal_candidate_selector import select_claim_aware_evidence
from traffic_rag.runtime.legal_claims import EvidenceClaimPlan, build_evidence_claim_plan


VERIFIER_VERSION = "rf15-claim-aware-verifier-v1"


def _issue(code: str, message: str) -> dict[str, str]:
    return {"code": code, "severity": "error", "message": message}


def verify_claim_aware_answer(
    *,
    query: str,
    answer: str,
    citations: tuple[str, ...] | list[str],
    admitted_chunks: list[dict[str, Any]],
    claim_plan: EvidenceClaimPlan | None = None,
    claim_support: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    """Require every extracted claim to be supported by an admitted citation.

    ``claim_support`` is accepted as an optional provider-side mapping.  When
    it is absent, the deterministic selector derives the mapping from the
    cited chunks.  Any supplied mapping is still checked against the citation
    and admission sets; it cannot grant evidence on its own.
    """

    citation_ids = tuple(dict.fromkeys(str(item) for item in citations if str(item)))
    admitted_by_id = {
        str(chunk.get("chunk_id") or ""): chunk
        for chunk in admitted_chunks
        if isinstance(chunk, dict) and str(chunk.get("chunk_id") or "")
    }
    issues: list[dict[str, str]] = []
    outside = tuple(sorted(set(citation_ids) - set(admitted_by_id)))
    if not citation_ids:
        issues.append(_issue("legal_candidate_citation_missing", "candidate answer has no citation"))
    if outside:
        issues.append(_issue("legal_candidate_citation_outside_admission", "candidate citation was not admitted"))

    plan = claim_plan or build_evidence_claim_plan(query)
    cited_chunks = [admitted_by_id[item] for item in citation_ids if item in admitted_by_id]
    retrieval = {
        "ranked_chunks": [
            {"chunk_id": str(chunk.get("chunk_id") or ""), "rank": index, "score": 1.0}
            for index, chunk in enumerate(cited_chunks, start=1)
        ],
        "error": None,
    }
    selection = select_claim_aware_evidence(
        query,
        retrieval,
        cited_chunks,
        candidate_pool_chunks=cited_chunks,
        claim_plan=plan,
    )
    derived_support = selection.claim_support
    if claim_support is not None:
        normalized_support: dict[str, tuple[str, ...]] = {}
        for claim_id, values in claim_support.items():
            if isinstance(values, str):
                values = (values,)
            if isinstance(values, (list, tuple, set)):
                normalized_support[str(claim_id)] = tuple(str(value) for value in values if str(value))
        unknown_claims = sorted(set(normalized_support) - {claim.claim_id for claim in plan.required_claims})
        if unknown_claims:
            issues.append(_issue("legal_candidate_claim_support_unknown", "provider returned an unknown claim id"))
        for claim_id, chunk_ids in normalized_support.items():
            if any(chunk_id not in citation_ids for chunk_id in chunk_ids):
                issues.append(_issue("legal_candidate_claim_support_outside_citations", "claim support references a non-cited chunk"))
        derived_support = normalized_support

    if plan.disposition != "claims":
        issues.append(_issue("legal_candidate_claim_plan_ambiguous", "required evidence claims could not be decomposed safely"))
    else:
        for claim in plan.required_claims:
            supports = tuple(derived_support.get(claim.claim_id, ()))
            if not supports:
                issues.append(_issue("legal_candidate_claim_citation_missing", f"required claim {claim.claim_id} has no cited evidence"))
            elif claim.claim_id not in selection.covered_claim_ids:
                issues.append(_issue("legal_candidate_claim_evidence_unsupported", f"cited evidence does not support {claim.claim_id}"))

    legacy_report = verify_legal_candidate_answer(
        answer=answer,
        citations=citation_ids,
        admitted_chunks=admitted_chunks,
        query=query,
    )
    issues.extend(legacy_report.get("issues") or [])
    # Stable de-duplication keeps telemetry deterministic when two checks find
    # the same outside or missing-citation condition.
    unique_issues: list[dict[str, str]] = []
    seen: set[tuple[str, str]] = set()
    for item in issues:
        key = (str(item.get("code") or ""), str(item.get("message") or ""))
        if key not in seen:
            seen.add(key)
            unique_issues.append(item)
    passed = bool(answer.strip()) and not unique_issues and selection.passed
    return {
        "verdict": "passed" if passed else "rejected",
        "verifier_version": VERIFIER_VERSION,
        "selection_version": selection.selector_version,
        "claim_plan": plan.as_dict(include_text=False),
        "claim_support": {claim_id: list(chunk_ids) for claim_id, chunk_ids in sorted(derived_support.items())},
        "issues": unique_issues,
        "metrics": {
            **dict(legacy_report.get("metrics") or {}),
            "required_claim_count": len(plan.required_claims),
            "covered_claim_count": len(selection.covered_claim_ids),
            "uncovered_claim_count": len(selection.uncovered_claim_ids),
            "citation_outside_admission_count": len(outside),
        },
    }


__all__ = ["VERIFIER_VERSION", "verify_claim_aware_answer"]
