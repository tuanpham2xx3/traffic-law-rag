"""Deterministic Phase 7 source verification."""

from __future__ import annotations

import re
import unicodedata
from datetime import datetime, timezone
from typing import Any, Iterable


VERIFIER_VERSION = "phase7-source-verifier-v1"
REFUSAL_HINTS = (
    "khong du can cu",
    "khong co du can cu",
    "không đủ căn cứ",
    "không có đủ căn cứ",
)
VALIDITY_FIELDS = {
    "effective_date",
    "effective_date_verified",
    "expiry_date",
    "transition_until",
    "validity_note",
    "status_hint",
    "replaces",
    "repeals",
    "amends",
    "amended_by",
}


def normalize_text(value: str) -> str:
    value = unicodedata.normalize("NFD", value.casefold()).replace("\u0111", "d").replace("Ä‘", "d")
    value = "".join(ch for ch in value if unicodedata.category(ch) != "Mn")
    value = re.sub(r"[^a-z0-9]+", " ", value)
    return " ".join(value.split())


def token_recall(expected: str, actual: str) -> float:
    expected_tokens = set(normalize_text(expected).split())
    actual_tokens = set(normalize_text(actual).split())
    if not expected_tokens:
        return 1.0
    return len(expected_tokens & actual_tokens) / len(expected_tokens)


def answer_units(answer: str) -> list[str]:
    units = []
    for line in str(answer or "").splitlines():
        line = line.strip()
        if not line:
            continue
        line = re.sub(r"^\s*[-*]\s*", "", line)
        for part in re.split(r"(?<=[.!?;:])\s+", line):
            part = part.strip()
            if part:
                units.append(part)
    return units or [str(answer or "")]


def _has_scope_mismatch(claim_norm: str, unit_norm: str) -> bool:
    broad_scope = ("toan bo", "tat ca", "moi")
    partial_scope = ("chi", "cac diem", "diem", "khoan", "dieu 2")
    if any(scope in claim_norm for scope in broad_scope):
        if not any(scope in unit_norm for scope in broad_scope) and any(scope in unit_norm for scope in partial_scope):
            return True
        if "toan bo" in claim_norm and "toan bo" not in unit_norm and "tat ca" not in unit_norm:
            return True
    return False


def _has_numeric_unit_mismatch(claim_norm: str, unit_norm: str) -> bool:
    for match in re.finditer(r"\b(\d+)\s+([a-z]+)\b", claim_norm):
        number, unit = match.groups()
        if unit in {"phut", "gio", "ngay", "thang", "nam", "diem"}:
            if re.search(rf"\b{re.escape(number)}\s+{re.escape(unit)}\b", unit_norm) is None:
                return True
    return False


def _has_polarity_mismatch(claim_norm: str, unit_norm: str) -> bool:
    negated_phrases = ("khong can", "khong phai", "khong duoc")
    for phrase in negated_phrases:
        if phrase not in claim_norm:
            continue
        if phrase in unit_norm:
            return False
        if any(word in unit_norm.split() for word in ("phai", "can", "dung", "co")):
            return True
    if "sang hang a" in claim_norm and "khong phai hang a" in unit_norm:
        return True
    if "tru diem" in claim_norm and "khong tru diem" in unit_norm and "khong tru diem" not in claim_norm:
        return True
    if "phuc hoi" in claim_norm and "ngay" in claim_norm and "bao luu" in unit_norm:
        return True
    return False


def forbidden_claim_match(claim: str, answer: str, *, threshold: float = 0.9) -> dict[str, Any]:
    claim_norm = normalize_text(claim)
    best_recall = 0.0
    for unit in answer_units(answer):
        unit_norm = normalize_text(unit)
        recall = token_recall(claim, unit)
        best_recall = max(best_recall, recall)
        if recall < threshold:
            continue
        # Composite transition predicates ("tự động mất hiệu lực", "hết hiệu lực ngay")
        # must appear as cohesive predicates rather than scattered token overlap
        # (e.g., "từ" + "động cơ" + "có hiệu lực" or "đến hết thời hạn" + "hiệu lực").
        if any(
            predicate in claim_norm and predicate not in unit_norm
            for predicate in ("tu dong mat hieu luc", "het hieu luc ngay")
        ):
            continue
        if _has_scope_mismatch(claim_norm, unit_norm):
            continue
        if _has_numeric_unit_mismatch(claim_norm, unit_norm):
            continue
        if _has_polarity_mismatch(claim_norm, unit_norm):
            continue
        return {"recall": recall, "triggered": True}
    return {"recall": best_recall, "triggered": False}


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


def validity_metadata_present(chunk: dict[str, Any] | None) -> bool:
    if not chunk:
        return False
    validity = chunk.get("validity") or {}
    return any(validity.get(field) not in (None, "", [], {}) for field in VALIDITY_FIELDS)


def effective_date_verified(chunk: dict[str, Any] | None) -> bool:
    if not chunk:
        return False
    validity = chunk.get("validity") or {}
    if validity.get("status_hint") == "in_force_as_amended_corpus_incomplete":
        return False
    return bool(validity.get("effective_date")) and validity.get("effective_date_verified") is True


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
            missing_validity = [chunk_id for chunk_id in support_ids if not effective_date_verified(context_by_id.get(chunk_id))]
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
