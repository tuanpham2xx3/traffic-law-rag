"""Read-only independent verifier for authored reranker rows."""
from __future__ import annotations

from typing import Any


def audit_rows(rows: list[dict[str, Any]], chunk_passages: dict[str, str]) -> dict[str, Any]:
    issues = []
    for row in rows:
        reasons = []
        facts = row.get("required_facts") or []
        covered = set()
        for candidate in row.get("candidates") or []:
            cid = candidate.get("chunk_id")
            passage = candidate.get("passage") or ""
            current = chunk_passages.get(cid)
            if current is None:
                reasons.append("candidate_chunk_missing_current_edition")
            elif passage != current:
                reasons.append("candidate_passage_current_edition_mismatch")
            label = candidate.get("label")
            indexes = candidate.get("supported_fact_indexes") or []
            if label == "positive":
                covered.update(indexes)
                if not candidate.get("quotes") or any(q not in passage for q in candidate.get("quotes", [])):
                    reasons.append("positive_quote_not_in_passage")
                if candidate.get("canonical_family") != row.get("canonical_family"):
                    reasons.append("positive_family_mismatch")
            elif label == "negative":
                if indexes or candidate.get("quotes"):
                    reasons.append("negative_claims_fact_support")
                if any(fact.get("quote") and fact["quote"] in passage for fact in facts):
                    reasons.append("negative_contains_required_fact_quote")
            else:
                reasons.append("invalid_candidate_label")
        if set(range(len(facts))) - covered:
            reasons.append("required_fact_not_covered")
        for fact in facts:
            if not fact.get("quote"):
                reasons.append("required_fact_quote_missing")
        if reasons:
            issues.append({"id": row.get("id"), "reasons": sorted(set(reasons))})
    return {"rows": len(rows), "issues": issues, "passed": not issues}
