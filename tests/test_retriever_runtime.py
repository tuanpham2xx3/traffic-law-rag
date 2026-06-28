import pytest

from traffic_rag.runtime.retriever import (
    DEFAULT_RETRIEVER_VARIANT,
    RETRIEVER_BM25_SAFE_ROUTER,
    RETRIEVER_ROUTED_INTENT_RERANK,
    RuntimeRetriever,
    RuntimeRetrieverConfig,
    config_from_env,
)


def test_config_defaults_to_safe_router_when_flag_absent():
    config = config_from_env({})
    assert config.variant == DEFAULT_RETRIEVER_VARIANT == RETRIEVER_BM25_SAFE_ROUTER


def test_config_accepts_routed_intent_feature_flag():
    config = config_from_env({"RETRIEVER_VARIANT": RETRIEVER_ROUTED_INTENT_RERANK})
    assert config.variant == RETRIEVER_ROUTED_INTENT_RERANK


def test_config_rejects_unknown_retriever_variant():
    with pytest.raises(ValueError, match="unsupported RETRIEVER_VARIANT"):
        config_from_env({"RETRIEVER_VARIANT": "unsafe_new_thing"})


def test_runtime_retriever_returns_observability_without_raw_query():
    query = "Từ 22 giờ đến 05 giờ trong khu đông dân cư có được sử dụng còi không?"
    retriever = RuntimeRetriever(
        RuntimeRetrieverConfig(
            variant=RETRIEVER_ROUTED_INTENT_RERANK,
            top_k=5,
            candidate_k=20,
        )
    )

    result = retriever.retrieve(query, request_id="req-test")

    assert result["request_id"] == "req-test"
    assert result["retriever_variant"] == RETRIEVER_ROUTED_INTENT_RERANK
    assert result["config_version"]
    assert result["latency_ms"] >= 0
    assert len(result["retrieved_chunk_ids"]) <= 5
    assert result["query_sha256"]
    assert query not in str(result)
    assert result["error"] is None
