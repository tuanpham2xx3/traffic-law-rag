import json

import pytest

from traffic_rag.runtime.router import (
    ROUTER_NO_ROUTER,
    ROUTER_RULE_ROUTER,
    route_query,
    route_request,
)


def test_no_router_is_deterministic_direct_candidate_pipeline():
    first = route_query("Hieu luc cua van ban nay the nao?", router_variant=ROUTER_NO_ROUTER)
    second = route_query("Cau hoi hoan toan khac", router_variant=ROUTER_NO_ROUTER)

    assert first == second
    assert first.selected_retriever_variant == "routed_intent_rerank"
    assert first.route == "candidate_direct"
    assert first.rationale_code == "direct_candidate_pipeline"
    assert first.confidence == 1.0


def test_rule_router_routes_temporal_and_comparison_to_safe_router():
    decision = route_query(
        "So sanh hieu luc va quy dinh chuyen tiep cua van ban",
        router_variant=ROUTER_RULE_ROUTER,
    )

    assert decision.selected_retriever_variant == "bm25_safe_router"
    assert decision.route == "safe_router_expanded_context"
    assert decision.context_budget > 16
    assert decision.signals["temporal"] is True
    assert decision.signals["comparison"] is True


def test_rule_router_routes_bounded_definition_intent_to_candidate():
    decision = route_query("Duong bo duoc dinh nghia la gi?", router_variant=ROUTER_RULE_ROUTER)

    assert decision.selected_retriever_variant == "routed_intent_rerank"
    assert decision.route == "candidate_intent_rerank"
    assert decision.rationale_code == "bounded_intent_rerank"
    assert decision.signals["definition"] is True


def test_route_request_output_is_safe_schema_and_ignores_gold_labels():
    payload = {
        "query": "Thu tuc dang ky xe?",
        "case_id": "gold-case-1",
        "expected_citations": ["secret-citation"],
        "required_facts": ["secret fact"],
        "gold_label": "candidate",
        "prompt": "full prompt must not leak",
    }

    decision = route_request(payload, router_variant=ROUTER_RULE_ROUTER)
    encoded = json.dumps(decision, ensure_ascii=False, sort_keys=True)

    assert decision["selected_retriever_variant"] == "routed_intent_rerank"
    assert "Thu tuc dang ky xe" not in encoded
    assert "gold-case-1" not in encoded
    assert "secret-citation" not in encoded
    assert "secret fact" not in encoded
    assert "full prompt must not leak" not in encoded
    assert not ({"query", "case_id", "expected_citations", "required_facts", "gold_label"} & set(decision))


def test_unknown_router_variant_fails_closed():
    with pytest.raises(ValueError, match="unsupported router_variant"):
        route_query("anything", router_variant="llm_router")
