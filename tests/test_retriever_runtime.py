import json

import pytest

from traffic_rag.runtime.retriever import (
    DEFAULT_RETRIEVER_VARIANT,
    RETRIEVER_BM25_VALIDITY_CANDIDATE,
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


def test_config_accepts_validity_candidate_feature_flag():
    config = config_from_env(
        {
            "RETRIEVER_VARIANT": RETRIEVER_BM25_VALIDITY_CANDIDATE,
            "RETRIEVER_BM25_TEXT_MODE": "text_only",
            "RETRIEVER_QUERY_DATE": "2026-06-24",
        }
    )
    assert config.variant == RETRIEVER_BM25_VALIDITY_CANDIDATE
    assert config.bm25_text_mode == "text_only"
    assert config.query_date == "2026-06-24"


def test_config_rejects_unknown_retriever_variant():
    with pytest.raises(ValueError, match="unsupported RETRIEVER_VARIANT"):
        config_from_env({"RETRIEVER_VARIANT": "unsafe_new_thing"})


def test_validity_candidate_uses_text_only_normalized_rerank_and_query_date(tmp_path):
    chunks_path = tmp_path / "chunks.jsonl"
    chunks = [
        {
            "chunk_id": "future",
            "doc_id": "TT-105-2026-BCA",
            "official_symbol": "105/2026/TT-BCA",
            "article_path": {"article": "Dieu 6"},
            "heading_chain": ["Dieu 6. Hieu luc thi hanh"],
            "text": "co hieu luc thi hanh dang ky xe",
            "effective_date": "2026-07-01",
            "effective_date_verified": True,
            "status_hint": "future_effective",
        },
        {
            "chunk_id": "current",
            "doc_id": "TT-79-2024-BCA",
            "official_symbol": "79/2024/TT-BCA",
            "article_path": {"article": "Dieu 38"},
            "heading_chain": ["Dieu 38. Hieu luc thi hanh"],
            "text": "co hieu luc thi hanh dang ky xe",
            "effective_date": "2025-01-01",
            "effective_date_verified": True,
            "status_hint": "in_force",
        },
    ]
    chunks_path.write_text("\n".join(json.dumps(row, ensure_ascii=False) for row in chunks) + "\n", encoding="utf-8")
    retriever = RuntimeRetriever(
        RuntimeRetrieverConfig(
            variant=RETRIEVER_BM25_VALIDITY_CANDIDATE,
            chunks_path=chunks_path,
            top_k=2,
            bm25_text_mode="text_only",
            query_date="2026-06-24",
        )
    )

    result = retriever.retrieve("dang ky xe co hieu luc khi nao", request_id="validity-candidate")

    assert result["retriever_variant"] == RETRIEVER_BM25_VALIDITY_CANDIDATE
    assert result["bm25_text_mode"] == "text_only"
    assert result["filters"]["query_strategy"] == "normalized_rerank"
    assert result["filters"]["query_date"] == "2026-06-24"
    assert result["retrieved_chunk_ids"][0] == "current"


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


def test_helmet_penalty_query_retrieves_nd168_helmet_penalty_chunk():
    retriever = RuntimeRetriever(
        RuntimeRetrieverConfig(
            variant=RETRIEVER_BM25_SAFE_ROUTER,
            top_k=5,
        )
    )

    result = retriever.retrieve(
        "Xe m\u00e1y kh\u00f4ng \u0111\u1ed9i m\u0169 b\u1ea3o hi\u1ec3m b\u1ecb x\u1eed ph\u1ea1t th\u1ebf n\u00e0o?",
        request_id="helmet-penalty",
    )

    assert result["filters"]["query_expanded"] is True
    assert result["retrieved_chunk_ids"][0] == "ND-168-2024::dieu_7::khoan_2::diem_h::0142"


def test_red_light_motorcycle_query_retrieves_signal_penalty_chunk_top3():
    retriever = RuntimeRetriever(
        RuntimeRetrieverConfig(
            variant=RETRIEVER_BM25_SAFE_ROUTER,
            top_k=5,
        )
    )

    result = retriever.retrieve(
        "Vượt đèn đỏ bị phạt bao nhiêu tiền? Xe máy",
        request_id="red-light-motorcycle",
    )

    assert result["filters"]["intent"] == "traffic_light_violation"
    assert "ND-168-2024::dieu_7::khoan_7::diem_c::0164" in result["retrieved_chunk_ids"][:3]


def test_red_light_car_query_retrieves_signal_penalty_chunk_top3():
    retriever = RuntimeRetriever(
        RuntimeRetrieverConfig(
            variant=RETRIEVER_BM25_SAFE_ROUTER,
            top_k=5,
        )
    )

    result = retriever.retrieve(
        "Ô tô vượt đèn đỏ phạt bao nhiêu?",
        request_id="red-light-car",
    )

    assert result["filters"]["intent"] == "traffic_light_violation"
    assert "ND-168-2024::dieu_6::khoan_9::diem_b::0112" in result["retrieved_chunk_ids"][:3]


def test_no_diacritics_red_light_motorcycle_query_retrieves_signal_penalty_chunk_top3():
    retriever = RuntimeRetriever(
        RuntimeRetrieverConfig(
            variant=RETRIEVER_BM25_SAFE_ROUTER,
            top_k=5,
        )
    )

    result = retriever.retrieve(
        "xe may vuot den do phat bao nhieu",
        request_id="red-light-no-diacritics",
    )

    assert result["filters"]["intent"] == "traffic_light_violation"
    assert "ND-168-2024::dieu_7::khoan_7::diem_c::0164" in result["retrieved_chunk_ids"][:3]


def test_overtaking_query_is_not_rerouted_to_traffic_signal():
    retriever = RuntimeRetriever(
        RuntimeRetrieverConfig(
            variant=RETRIEVER_BM25_SAFE_ROUTER,
            top_k=5,
        )
    )

    result = retriever.retrieve(
        "Vượt xe nơi cấm vượt phạt bao nhiêu?",
        request_id="overtaking-not-signal",
    )

    assert result["filters"].get("intent") != "traffic_light_violation"
    assert "ND-168-2024::dieu_7::khoan_7::diem_c::0164" not in result["retrieved_chunk_ids"][:3]
