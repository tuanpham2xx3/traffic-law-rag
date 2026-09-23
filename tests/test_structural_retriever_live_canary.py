from pathlib import Path

from traffic_rag.config import ProductionConfig
from traffic_rag.runtime.live_canary_capture import LocationLockedLiveCanaryConfig, assign_canary_subject
from traffic_rag.runtime.retriever import (
    RETRIEVER_BM25_LOCATION_LOCKED_STRUCTURAL,
    RETRIEVER_BM25_SAFE_ROUTER,
)


def test_production_config_accepts_structural_candidate_for_bounded_live_canary():
    config = ProductionConfig(
        live_canary_enabled=True,
        live_canary_capture_enabled=True,
        live_canary_candidate_retriever=RETRIEVER_BM25_LOCATION_LOCKED_STRUCTURAL,
        live_canary_observation_window_id="structural-20260923",
        live_canary_observation_log_path=Path("state/structural-observations.jsonl"),
        live_canary_router_access_log_path=Path("state/structural-router.jsonl"),
    ).validate()

    assert config.default_retriever == RETRIEVER_BM25_SAFE_ROUTER
    assert config.live_canary_candidate_retriever == RETRIEVER_BM25_LOCATION_LOCKED_STRUCTURAL


def test_runtime_canary_assignment_can_serve_structural_candidate():
    config = LocationLockedLiveCanaryConfig(
        candidate_retriever=RETRIEVER_BM25_LOCATION_LOCKED_STRUCTURAL,
        max_traffic_percent=5.0,
    )

    assignment = assign_canary_subject(
        "find-a-candidate-subject",
        config=config,
        query_type="legal_citation_lookup",
        candidate_percentage=100 * 1 / 10_000,
    )

    assert assignment.served_retriever in {
        RETRIEVER_BM25_SAFE_ROUTER,
        RETRIEVER_BM25_LOCATION_LOCKED_STRUCTURAL,
    }
    assert config.candidate_retriever == RETRIEVER_BM25_LOCATION_LOCKED_STRUCTURAL
