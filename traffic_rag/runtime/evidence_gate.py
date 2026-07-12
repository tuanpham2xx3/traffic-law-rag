"""Pre-generation evidence checks for intent-sensitive legal questions."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from traffic_rag.runtime.source_verification import normalize_text
from traffic_rag.query_understanding.legal_evidence_profiles import PROFILES


TRAFFIC_LIGHT_INTENT = "traffic_light_violation"
TRAFFIC_LIGHT_CANONICAL_QUERY = (
    "khong chap hanh hieu lenh cua den tin hieu giao thong "
    "ND-168-2024 phat tien tru diem giay phep lai xe"
)
TRAFFIC_LIGHT_SIGNAL_TERMS = (
    "den tin hieu",
    "tin hieu giao thong",
    "den do",
    "khong chap hanh hieu lenh cua den",
)
TRAFFIC_LIGHT_TARGET_CHUNK_IDS = frozenset(
    chunk_id
    for profile in PROFILES
    if profile.intent == TRAFFIC_LIGHT_INTENT
    for chunk_id in profile.target_chunk_ids
)


@dataclass(frozen=True)
class EvidenceGateResult:
    passed: bool
    reason_code: str
    required_terms: tuple[str, ...]
    matched_chunk_ids: tuple[str, ...]

    def as_dict(self) -> dict[str, Any]:
        return {
            "passed": self.passed,
            "reason_code": self.reason_code,
            "required_terms": list(self.required_terms),
            "matched_chunk_ids": list(self.matched_chunk_ids),
        }


def needs_evidence_gate(retrieval: dict[str, Any]) -> bool:
    filters = retrieval.get("filters") if isinstance(retrieval.get("filters"), dict) else {}
    return str(filters.get("intent") or "") == TRAFFIC_LIGHT_INTENT


def expanded_query_for_gate(query: str, retrieval: dict[str, Any]) -> str:
    filters = retrieval.get("filters") if isinstance(retrieval.get("filters"), dict) else {}
    if str(filters.get("intent") or "") != TRAFFIC_LIGHT_INTENT:
        return query
    return f"{query} {TRAFFIC_LIGHT_CANONICAL_QUERY}"


def evaluate_evidence_gate(retrieval: dict[str, Any], context_chunks: list[dict[str, Any]]) -> EvidenceGateResult:
    if not needs_evidence_gate(retrieval):
        return EvidenceGateResult(True, "not_required", (), ())
    matched = []
    for chunk in context_chunks:
        chunk_id = str(chunk.get("chunk_id") or "")
        if chunk_id in TRAFFIC_LIGHT_TARGET_CHUNK_IDS:
            matched.append(chunk_id)
            continue
        haystack = " ".join(
            str(chunk.get(field) or "")
            for field in ("chunk_id", "doc_id", "title", "text", "content", "excerpt", "enriched_text")
        )
        folded = normalize_text(haystack)
        if any(term in folded for term in TRAFFIC_LIGHT_SIGNAL_TERMS):
            matched.append(chunk_id)
    if matched:
        return EvidenceGateResult(True, "matched_required_signal_evidence", TRAFFIC_LIGHT_SIGNAL_TERMS, tuple(matched))
    return EvidenceGateResult(False, "retrieval_wrong_topic", TRAFFIC_LIGHT_SIGNAL_TERMS, ())
