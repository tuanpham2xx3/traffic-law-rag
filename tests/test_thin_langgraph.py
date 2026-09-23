from pathlib import Path

from traffic_rag.orchestration.thin_langgraph import ThinLangGraphRuntime
from traffic_rag.runtime.retriever import (
    RETRIEVER_BM25_SAFE_ROUTER,
    RETRIEVER_BM25_VALIDITY_LOCATION_LOCKED_CANDIDATE,
    RETRIEVER_STRUCTURAL_FRAMEWORK_RRF_CANDIDATE,
)


def _runtime(tmp_path: Path) -> ThinLangGraphRuntime:
    chunks = tmp_path / "chunks.jsonl"
    chunks.write_text(
        '{"chunk_id":"ND-168-2024::dieu_6::0001","doc_id":"ND-168-2024",'
        '"text":"Điều 6 xử phạt xe mô tô vượt đèn đỏ",'
        '"article_id":"dieu_6","source_pages":[1]}\n',
        encoding="utf-8",
    )
    return ThinLangGraphRuntime(chunks, top_k=1, candidate_k=1)


def test_thin_langgraph_routes_natural_scenario_to_rrf(tmp_path):
    result = _runtime(tmp_path).invoke("Tôi đi xe máy vượt đèn đỏ thì bị phạt thế nào?")
    assert result["underlying_retriever"] == RETRIEVER_STRUCTURAL_FRAMEWORK_RRF_CANDIDATE
    assert result["trace"] == ["classify", "retrieve", "finalize"]
    assert result["model_calls"] == 0


def test_thin_langgraph_protects_exact_citation(tmp_path):
    result = _runtime(tmp_path).invoke("Điều 6 Nghị định 168 quy định gì?")
    assert result["selected_retriever"] == RETRIEVER_BM25_VALIDITY_LOCATION_LOCKED_CANDIDATE
    assert result["underlying_retriever"] == RETRIEVER_STRUCTURAL_FRAMEWORK_RRF_CANDIDATE


def test_thin_langgraph_falls_back_for_unknown_input(tmp_path):
    result = _runtime(tmp_path).invoke("abc xyz", in_scope=False)
    assert result["underlying_retriever"] == RETRIEVER_BM25_SAFE_ROUTER
    assert result["fallback_used"] is True


def test_thin_langgraph_keeps_unparsed_legal_query_on_structural_bm25(tmp_path):
    result = _runtime(tmp_path).invoke("Phí đăng kiểm được quy định thế nào?")
    assert result["underlying_retriever"] == RETRIEVER_STRUCTURAL_FRAMEWORK_RRF_CANDIDATE
    assert result["fallback_used"] is False
