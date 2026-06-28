"""Deterministic Phase 7 source verification."""

from __future__ import annotations

import re
from datetime import datetime, timezone
from typing import Any, Iterable

from research.gold_v2 import forbidden_claim_match, normalize_text, token_recall


VERIFIER_VERSION = "phase7-source-verifier-v1"
REFUSAL_HINTS = (
    "khong du can cu",
    "khong co du can cu",
    "không đủ căn cứ",
    "không có đủ căn cứ",
)
VALIDITY_FIELDS = {
    "effective_date",
    "expiry_date",
    "transition_until",
    "validity_note",
    "status_hint",
    "replaces",
    "repeals",
    "amends",
}


def _ids(values: Iterable[Any]) -> list[str]:
    return [str(value) for value in values if str(value)]


def answer_claims(answer: str) -> list[str]:
    claims: list[str] = []
    for line in str(answer or "").splitlines():
        line = re.sub(r"^\s*[-*]\s*", "", line.strip())
        if not line:
            continue
        for part in re.split(r"(?<=[.!?;:])\s+", line):
            part = part.strip()
            if part:
                claims.append(part)
    return claims


def _context_by_id(context_chunks: Iterable[dict[str, Any]]) -> dict[str, dict[str, Any]]:
    rows: dict[str, dict[str, Any]] = {}
    for chunk in context_chunks:
        chunk_id = str(chunk.get("chunk_id") or "")
        if chunk_id:
            rows[chunk_id] = chunk
    return rows


def _validity_metadata_present(chunk: dict[str, Any] | None) -> bool:
    if not chunk:
        return False
    validity = chunk.get("validity") or {}
    return any(validity.get(field) not in (None, "", [], {}) for field in VALIDITY_FIELDS)


def _needs_validity(case: dict[str, Any]) -> bool:
    reasoning = str(case.get("reasoning_type") or "")
    domain = str(case.get("domain") or "")
    return reasoning == "temporal" or domain.startswith("validity_")


def _is_refusal(answer: str) -> bool:
    normalized = normalize_text(answer)
    return any(hint in normalized for hint in REFUSAL_HINTS)


def _citation_status(support_ids: list[str], citations: set[str], context_ids: set[str]) -> str:
    outside = citations - context_ids
    if outside:
        return "outside_context"
    if not support_ids:
        return "not_required"
    if citations & set(support_ids):
        return "valid"
    return "missing"


def _fact_supported(fact_text: str, answer: str, support_ids: list[str], context_ids: set[str]) -> bool:
    if token_recall(fact_text, answer) < 0.8:
        return False
    return bool(support_ids) and set(support_ids) <= context_ids


def _issue(code: str, severity: str, message: str) -> dict[str, str]:
    return {"code": code, "severity": severity, "message": message}


def verify_sources(
    case: dict[str, Any],
    answer: str,
    *,
    citations: Iterable[str],
    context_chunks: Iterable[dict[str, Any]],
    timestamp: str | None = None,
) -> dict[str, Any]:
    context_by_id = _context_by_id(context_chunks)
    context_ids = set(context_by_id)
    citation_ids = set(_ids(citations))
    claims: list[dict[str, Any]] = []
    issues: list[dict[str, str]] = []
    needs_validity = _needs_validity(case)
    refused = _is_refusal(answer)

    outside_citations = sorted(citation_ids - context_ids)
    for chunk_id in outside_citations:
        issues.append(_issue("citation_outside_context", "error", f"citation outside context: {chunk_id}"))

    for idx, fact in enumerate(case.get("required_facts") or []):
        fact_text = fact if isinstance(fact, str) else str(fact.get("text") or "")
        support_ids = [] if isinstance(fact, str) else _ids(fact.get("supported_by") or [])
        if refused and not citation_ids:
            issues.append(_issue("answer_refused", "info", f"required_fact[{idx}] was not answered"))
            claims.append(
                {
                    "claim": fact_text,
                    "material": False,
                    "supported": True,
                    "supported_by": support_ids,
                    "citation_status": "not_required",
                    "validity_status": "not_applicable",
                    "note": "answer refused; no source claim emitted",
                }
            )
            continue
        missing_support = sorted(set(support_ids) - context_ids)
        citation_status = _citation_status(support_ids, citation_ids, context_ids)
        supported = _fact_supported(fact_text, answer, support_ids, context_ids) and citation_status == "valid"
        validity_status = "not_applicable"
        if needs_validity:
            missing_validity = [chunk_id for chunk_id in support_ids if not _validity_metadata_present(context_by_id.get(chunk_id))]
            validity_status = "verified" if not missing_validity else "missing_metadata"
            if missing_validity:
                issues.append(
                    _issue(
                        "missing_validity_metadata",
                        "error",
                        f"required_fact[{idx}] missing validity metadata: {', '.join(missing_validity)}",
                    )
                )
        if missing_support:
            issues.append(_issue("required_support_missing", "error", f"required_fact[{idx}] support missing from context"))
        if citation_status == "missing":
            issues.append(_issue("required_citation_missing", "error", f"required_fact[{idx}] has no supporting citation"))
        if not supported:
            issues.append(_issue("required_fact_unverified", "error", f"required_fact[{idx}] is not verified"))
        claims.append(
            {
                "claim": fact_text,
                "material": True,
                "supported": supported,
                "supported_by": support_ids,
                "citation_status": citation_status,
                "validity_status": validity_status,
                "note": "",
            }
        )

    for claim in answer_claims(answer):
        if any(normalize_text(row["claim"]) == normalize_text(claim) for row in claims):
            continue
        claims.append(
            {
                "claim": claim,
                "material": False,
                "supported": True,
                "supported_by": sorted(citation_ids & context_ids),
                "citation_status": "valid" if citation_ids <= context_ids else "outside_context",
                "validity_status": "not_applicable",
                "note": "non-required answer claim",
            }
        )

    forbidden_count = 0
    for idx, claim in enumerate(case.get("forbidden_claims") or []):
        text = claim if isinstance(claim, str) else str(claim.get("text") or "")
        if forbidden_claim_match(text, answer)["triggered"]:
            forbidden_count += 1
            issues.append(_issue("forbidden_claim", "error", f"forbidden_claim[{idx}] appears in answer"))
            claims.append(
                {
                    "claim": text,
                    "material": True,
                    "supported": False,
                    "supported_by": [],
                    "citation_status": "not_required",
                    "validity_status": "not_applicable",
                    "note": "forbidden claim triggered",
                }
            )

    unsupported = sum(1 for claim in claims if claim["material"] and not claim["supported"])
    unverified_required = sum(
        1
        for claim in claims
        if claim["material"] and (not claim["supported"] or claim["validity_status"] in {"missing_metadata", "conflict"})
    )
    citation_outside = len(outside_citations)
    metrics = {
        "unsupported_claim_count": unsupported,
        "unverified_required_claim_count": unverified_required,
        "citation_outside_context_count": citation_outside,
        "forbidden_claim_count": forbidden_count,
    }
    verdict = "passed"
    if forbidden_count or unsupported or unverified_required or citation_outside:
        verdict = "rejected"
    elif any(issue["severity"] == "warning" for issue in issues):
        verdict = "changes_requested"

    return {
        "case_id": str(case.get("id") or "<missing>"),
        "verifier_version": VERIFIER_VERSION,
        "verdict": verdict,
        "claims": claims,
        "issues": issues,
        "metrics": metrics,
        "timestamp": timestamp or datetime.now(timezone.utc).replace(microsecond=0).isoformat(),
    }
