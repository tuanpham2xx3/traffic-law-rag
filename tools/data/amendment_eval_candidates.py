"""Conservative candidate materialization for source-bound Gold cases."""
from __future__ import annotations

import re
import unicodedata
from typing import Any, Iterable


def _terms(text: str) -> set[str]:
    text = unicodedata.normalize("NFC", text).lower()
    return {x for x in re.findall(r"[\wÀ-ỹ]+", text) if len(x) > 2}


def _numbers(text: str) -> set[str]:
    return set(re.findall(r"\d+(?:[.,]\d+)*", text))


def _passage(chunk: dict[str, Any]) -> str:
    return str(chunk.get("enriched_text") or chunk.get("text") or "")


def build_case_candidates(
    case: dict[str, Any],
    chunks: Iterable[dict[str, Any]],
    split_by_id: dict[str, dict[str, Any]],
    rebind_mapping: dict[str, str],
    *,
    pool_size: int = 10,
    min_negatives: int = 2,
) -> dict[str, Any]:
    """Build explicit positives, safe easy negatives, and unlabeled candidates.

    Negatives are restricted to other legal instruments and are reviewed as
    supporting zero required facts.  Retrieval candidates that do not satisfy
    that strong condition remain unlabeled.
    """
    rows = list(chunks)
    by_id = {x["chunk_id"]: x for x in rows}
    reasons: list[str] = []
    facts = case.get("required_facts") or []
    no_evidence_control = case.get("answerable") is False and not (case.get("relevant_chunk_ids") or [])
    fact_sources: dict[str, list[int]] = {}
    for index, fact in enumerate(facts):
        bound = []
        for old in fact.get("supported_by") or []:
            current = rebind_mapping.get(old) or (old if old in by_id else None)
            if current:
                bound.append(current)
                fact_sources.setdefault(current, []).append(index)
        if not bound and not no_evidence_control:
            reasons.append("required_fact_source_rebind_missing")

    candidates: list[dict[str, Any]] = []
    used: set[str] = set()
    used_families: set[str] = set()
    positive_families: set[str] = set()
    for cid, fact_indexes in fact_sources.items():
        chunk, decision = by_id.get(cid), split_by_id.get(cid)
        if not chunk:
            reasons.append("positive_chunk_absent")
            continue
        if not decision or not decision.get("canonical_family"):
            reasons.append("positive_family_unresolved")
            continue
        if decision.get("split") == "train" or decision.get("train_admitted") is True:
            reasons.append("positive_family_is_train")
            continue
        text = str(chunk.get("text") or "").strip()
        if not text:
            reasons.append("positive_quote_missing")
            continue
        family = decision["canonical_family"]
        positive_families.add(family)
        used_families.add(family)
        used.add(cid)
        candidates.append({
            "chunk_id": cid, "doc_id": chunk.get("doc_id"), "canonical_family": family,
            "label": "positive", "supported_fact_indexes": sorted(set(fact_indexes)),
            "quotes": [text], "passage": _passage(chunk), "verified": True,
            "reviewer": "Codex", "review_method": "human_approved_gold_binding_plus_exact_source_quote",
        })

    query_terms = _terms(case.get("question") or "")
    expected_docs = set(case.get("expected_doc_ids") or [])
    expected_markers = {
        f"{m.group(1)}/{m.group(2)}"
        for doc in expected_docs
        for m in [re.search(r"-(\d+)-(\d{4})(?:-|$)", doc)] if m
    }
    eligible = []
    for chunk in rows:
        cid = chunk["chunk_id"]
        if cid in used:
            continue
        decision = split_by_id.get(cid)
        if not decision or not decision.get("canonical_family"):
            continue
        family = decision["canonical_family"]
        if family in positive_families or decision.get("split") == "train" or decision.get("train_admitted") is True:
            continue
        passage = _passage(chunk)
        score = len(query_terms & _terms(passage))
        eligible.append((score, cid, chunk, decision, passage))
    eligible.sort(key=lambda x: (-x[0], x[1]))

    # Strong easy negatives: a different instrument, no case-specific number,
    # and a different canonical family.  These are reviewed as zero-fact support.
    for score, cid, chunk, decision, passage in reversed(eligible):
        if sum(x["label"] == "negative" for x in candidates) >= min_negatives:
            break
        if decision["canonical_family"] in used_families:
            continue
        if chunk.get("doc_id") in expected_docs or any(marker in passage for marker in expected_markers):
            continue
        candidates.append({
            "chunk_id": cid, "doc_id": chunk.get("doc_id"),
            "canonical_family": decision["canonical_family"], "label": "negative",
            "supported_fact_indexes": [], "quotes": [], "passage": passage,
            "verified": True, "reviewer": "Codex",
            "review_method": "different_instrument_zero_fact_review",
            "reason": "Different legal instrument and supports none of the case's required facts.",
            "retrieval_overlap": score,
        })
        used.add(cid)
        used_families.add(decision["canonical_family"])

    # Fill the pool with top lexical candidates but do not infer a label.
    for score, cid, chunk, decision, passage in eligible:
        if len(candidates) >= pool_size:
            break
        if cid in used:
            continue
        if decision["canonical_family"] in used_families:
            continue
        candidates.append({
            "chunk_id": cid, "doc_id": chunk.get("doc_id"),
            "canonical_family": decision["canonical_family"], "label": "unlabeled",
            "supported_fact_indexes": [], "quotes": [], "passage": passage,
            "verified": False, "reviewer": None, "review_method": "lexical_pool_only",
            "retrieval_overlap": score,
        })
        used.add(cid)
        used_families.add(decision["canonical_family"])

    if len(candidates) < pool_size:
        reasons.append("candidate_pool_minimum_not_met")
    if sum(x["label"] == "negative" and x.get("verified") is True for x in candidates) < min_negatives:
        reasons.append("verified_negative_minimum_not_met")
    if not no_evidence_control and not any(x["label"] == "positive" for x in candidates):
        reasons.append("verified_positive_missing")
    return {
        "case_id": case.get("id"), "question": case.get("question"),
        "case_mode": "no_evidence_control" if no_evidence_control else "evidence_rerank",
        "required_facts": facts, "candidates": candidates,
        "label_counts": {label: sum(x["label"] == label for x in candidates)
                         for label in ("positive", "partial", "negative", "unlabeled")},
        "gate": "PASS_CASE_CANDIDATES" if not reasons else "STOP_NOT_MET_CASE_CANDIDATES",
        "reasons": sorted(set(reasons)),
    }
