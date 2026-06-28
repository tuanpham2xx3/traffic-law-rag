"""Deterministic Phase 8 router candidates.

The router API accepts query text because routing needs runtime input, but the
returned decision is replay-safe: no raw query, prompt, expected citations,
required facts, case id, or labels are emitted.
"""

from __future__ import annotations

import re
from dataclasses import asdict, dataclass
from typing import Any

from traffic_corpus.chunking.bm25 import strip_vietnamese_accents
from traffic_rag.runtime.retriever import RETRIEVER_BM25_SAFE_ROUTER, RETRIEVER_ROUTED_INTENT_RERANK


ROUTER_NO_ROUTER = "no_router"
ROUTER_RULE_ROUTER = "rule_router"
SUPPORTED_ROUTER_VARIANTS = {ROUTER_NO_ROUTER, ROUTER_RULE_ROUTER}
DEFAULT_CONTEXT_BUDGET = 16
EXPANDED_CONTEXT_BUDGET = 20
SAFE_REFUSAL_PATH = "source_verified_answer_or_refusal"
FORBIDDEN_DECISION_FIELDS = {
    "case_id",
    "expected_citations",
    "gold_label",
    "prompt",
    "query",
    "raw_prompt",
    "raw_query",
    "required_facts",
}


@dataclass(frozen=True)
class RouteDecision:
    router_variant: str
    selected_retriever_variant: str
    context_budget: int
    refusal_path: str
    confidence: float
    rationale_code: str
    route: str
    signals: dict[str, Any]
    rollback_allowed: bool = True

    def to_dict(self) -> dict[str, Any]:
        payload = asdict(self)
        forbidden = sorted(set(payload) & FORBIDDEN_DECISION_FIELDS)
        if forbidden:
            raise ValueError(f"unsafe route decision fields: {forbidden}")
        return payload

    def to_trace(self) -> dict[str, Any]:
        payload = self.to_dict()
        payload.pop("refusal_path", None)
        return payload


def normalize_query(query: str) -> str:
    return strip_vietnamese_accents(str(query or "")).casefold()


def _has_any(folded: str, hints: tuple[str, ...]) -> bool:
    return any(hint in folded for hint in hints)


def _article_refs(folded: str) -> list[str]:
    refs = re.findall(r"\b(?:dieu|khoan|diem)\s+\d+[a-z]?\b", folded)
    return sorted(set(refs))


def _rule_signals(query: str) -> dict[str, Any]:
    folded = normalize_query(query)
    temporal = _has_any(
        folded,
        (
            "bai bo",
            "chuyen tiep",
            "con hieu luc",
            "het hieu luc",
            "hieu luc",
            "ngay ap dung",
            "thay the",
        ),
    )
    definition = _has_any(folded, ("bao gom nhung gi", "dinh nghia", "duoc hieu la", "la gi"))
    procedure = _has_any(folded, ("cap lai", "dang ky", "thu hoi", "thu tuc"))
    penalty = _has_any(folded, ("diem giay phep", "muc phat", "phat bao nhieu", "xu phat"))
    comparison = _has_any(folded, (" so sanh ", " khac gi ", " va ")) or folded.startswith("so sanh ")
    article_refs = _article_refs(folded)
    return {
        "article_ref_count": len(article_refs),
        "comparison": comparison,
        "definition": definition,
        "penalty": penalty,
        "procedure": procedure,
        "temporal": temporal,
    }


def no_router_decision() -> RouteDecision:
    return RouteDecision(
        router_variant=ROUTER_NO_ROUTER,
        selected_retriever_variant=RETRIEVER_ROUTED_INTENT_RERANK,
        context_budget=DEFAULT_CONTEXT_BUDGET,
        refusal_path=SAFE_REFUSAL_PATH,
        confidence=1.0,
        rationale_code="direct_candidate_pipeline",
        route="candidate_direct",
        signals={},
    )


def rule_router_decision(query: str) -> RouteDecision:
    signals = _rule_signals(query)
    safety_heavy = bool(signals["temporal"] or signals["comparison"])
    candidate_intent = bool(signals["definition"] or signals["procedure"] or signals["article_ref_count"])
    if safety_heavy:
        return RouteDecision(
            router_variant=ROUTER_RULE_ROUTER,
            selected_retriever_variant=RETRIEVER_BM25_SAFE_ROUTER,
            context_budget=EXPANDED_CONTEXT_BUDGET,
            refusal_path=SAFE_REFUSAL_PATH,
            confidence=0.9,
            rationale_code="safety_heavy_safe_router",
            route="safe_router_expanded_context",
            signals=signals,
        )
    if candidate_intent:
        return RouteDecision(
            router_variant=ROUTER_RULE_ROUTER,
            selected_retriever_variant=RETRIEVER_ROUTED_INTENT_RERANK,
            context_budget=DEFAULT_CONTEXT_BUDGET,
            refusal_path=SAFE_REFUSAL_PATH,
            confidence=0.85,
            rationale_code="bounded_intent_rerank",
            route="candidate_intent_rerank",
            signals=signals,
        )
    return RouteDecision(
        router_variant=ROUTER_RULE_ROUTER,
        selected_retriever_variant=RETRIEVER_BM25_SAFE_ROUTER,
        context_budget=DEFAULT_CONTEXT_BUDGET,
        refusal_path=SAFE_REFUSAL_PATH,
        confidence=0.65 if signals["penalty"] else 0.5,
        rationale_code="no_specific_router_signal",
        route="safe_router_default",
        signals=signals,
    )


def route_query(query: str, *, router_variant: str = ROUTER_NO_ROUTER) -> RouteDecision:
    if router_variant == ROUTER_NO_ROUTER:
        return no_router_decision()
    if router_variant == ROUTER_RULE_ROUTER:
        return rule_router_decision(query)
    raise ValueError(f"unsupported router_variant: {router_variant!r}")


def route_request(payload: dict[str, Any], *, router_variant: str = ROUTER_NO_ROUTER) -> dict[str, Any]:
    """Route a runtime request without using labels or returning raw input."""
    query = str(payload.get("query") or "")
    decision = route_query(query, router_variant=router_variant).to_dict()
    forbidden = sorted(set(decision) & FORBIDDEN_DECISION_FIELDS)
    if forbidden:
        raise ValueError(f"unsafe route decision fields: {forbidden}")
    return decision
