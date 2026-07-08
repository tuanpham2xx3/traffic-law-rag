import json

from traffic_rag.config import ProductionConfig, load_production_config
from traffic_rag.runtime.langgraph_dispatcher_adapter import dispatch_langgraph_default
from traffic_rag.runtime.retriever import (
    RETRIEVER_BM25_SAFE_ROUTER,
    RETRIEVER_BM25_VALIDITY_LOCATION_LOCKED_CANDIDATE,
    RETRIEVER_FRAMEWORK_SCENARIO_CANDIDATE,
    RETRIEVER_LANGGRAPH_SCENARIO_CANDIDATE,
    RuntimeRetriever,
    RuntimeRetrieverConfig,
    config_from_env,
)


def test_rf8_4_config_accepts_langgraph_as_only_new_production_default():
    assert load_production_config({"TRAFFIC_RAG_DEFAULT_RETRIEVER": RETRIEVER_LANGGRAPH_SCENARIO_CANDIDATE}).default_retriever == RETRIEVER_LANGGRAPH_SCENARIO_CANDIDATE
    assert ProductionConfig(default_retriever=RETRIEVER_LANGGRAPH_SCENARIO_CANDIDATE).validate().default_retriever == RETRIEVER_LANGGRAPH_SCENARIO_CANDIDATE


def test_rf8_4_retriever_registry_accepts_langgraph_candidate(tmp_path):
    config = config_from_env({"RETRIEVER_VARIANT": RETRIEVER_LANGGRAPH_SCENARIO_CANDIDATE})
    assert config.variant == RETRIEVER_LANGGRAPH_SCENARIO_CANDIDATE

    chunks_path = tmp_path / "chunks.jsonl"
    rows = [
        {
            "chunk_id": "scenario-red-light",
            "doc_id": "ND-168-2024",
            "official_symbol": "168/2024/ND-CP",
            "title": "Nghi dinh 168",
            "article_path": {"article": "Dieu 7"},
            "heading_chain": ["Dieu 7"],
            "text": "xe may vuot den do bi phat khong chap hanh hieu lenh den tin hieu giao thong",
        }
    ]
    chunks_path.write_text("\n".join(json.dumps(row, ensure_ascii=False) for row in rows) + "\n", encoding="utf-8")
    retriever = RuntimeRetriever(RuntimeRetrieverConfig(variant=RETRIEVER_LANGGRAPH_SCENARIO_CANDIDATE, chunks_path=chunks_path, top_k=1))

    result = retriever.retrieve("Xe may vuot den do bi phat the nao?", request_id="rf8-4-registry")

    assert result["retriever_variant"] == RETRIEVER_LANGGRAPH_SCENARIO_CANDIDATE
    assert result["filters"]["router"] == RETRIEVER_LANGGRAPH_SCENARIO_CANDIDATE
    assert result["filters"]["langgraph_adapter"]["underlying_retrieval"] == RETRIEVER_FRAMEWORK_SCENARIO_CANDIDATE
    assert result["filters"]["langgraph_adapter"]["graphiti_enabled"] is False


def test_rf8_4_dispatcher_routes_production_matrix():
    scenario = dispatch_langgraph_default("Xe may vuot den do bi phat the nao?")
    exact = dispatch_langgraph_default("diem b khoan 1 Dieu 32 Nghi dinh 168 quy dinh gi")
    validity = dispatch_langgraph_default("Nghi dinh 168 co hieu luc khi nao")
    fallback = dispatch_langgraph_default("Toi mat bang lai xe thi co bi phat khong?")
    primary_rollback = dispatch_langgraph_default("Xe may vuot den do bi phat the nao?", adapter_failure=True)
    emergency = dispatch_langgraph_default("Xe may vuot den do bi phat the nao?", emergency_rollback=True)

    assert scenario.selected_retriever_variant == RETRIEVER_LANGGRAPH_SCENARIO_CANDIDATE
    assert exact.selected_retriever_variant == RETRIEVER_BM25_VALIDITY_LOCATION_LOCKED_CANDIDATE
    assert validity.selected_retriever_variant == RETRIEVER_BM25_VALIDITY_LOCATION_LOCKED_CANDIDATE
    assert fallback.selected_retriever_variant == RETRIEVER_BM25_SAFE_ROUTER
    assert primary_rollback.selected_retriever_variant == RETRIEVER_FRAMEWORK_SCENARIO_CANDIDATE
    assert emergency.selected_retriever_variant == RETRIEVER_BM25_SAFE_ROUTER
    assert all(decision.graphiti_enabled is False for decision in (scenario, exact, validity, fallback, primary_rollback, emergency))
