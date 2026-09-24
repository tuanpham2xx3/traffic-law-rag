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
    assert result["trace"] == ["classify", "retrieve", "rerank", "finalize"]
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


def test_thin_langgraph_runs_reranker_as_explicit_node(tmp_path, monkeypatch):
    chunks = tmp_path / "chunks.jsonl"
    chunks.write_text(
        '{"chunk_id":"a","doc_id":"law","text":"first"}\n'
        '{"chunk_id":"b","doc_id":"law","text":"second"}\n',
        encoding="utf-8",
    )

    def fake_run_variant(**kwargs):
        return [
            {"chunk_id": "a", "doc_id": "law", "score": 2.0},
            {"chunk_id": "b", "doc_id": "law", "score": 1.0},
        ], {}

    class ReverseReranker:
        def rerank(self, query, rows, chunks_by_id, *, top_k):
            return list(reversed(rows))[:top_k]

    monkeypatch.setattr("traffic_rag.orchestration.thin_langgraph.run_variant", fake_run_variant)
    runtime = ThinLangGraphRuntime(
        chunks,
        top_k=1,
        candidate_k=2,
        reranker_enabled=True,
        reranker=ReverseReranker(),
    )

    result = runtime.invoke("question")

    assert result["trace"] == ["classify", "retrieve", "rerank", "finalize"]
    assert [row["chunk_id"] for row in result["ranked_rows"]] == ["b"]
    assert result["reranker"]["applied"] is True


def test_thin_langgraph_preserves_retrieval_order_when_reranker_fails(tmp_path, monkeypatch):
    chunks = tmp_path / "chunks.jsonl"
    chunks.write_text(
        '{"chunk_id":"a","doc_id":"law","text":"first"}\n'
        '{"chunk_id":"b","doc_id":"law","text":"second"}\n',
        encoding="utf-8",
    )

    def fake_run_variant(**kwargs):
        return [
            {"chunk_id": "a", "doc_id": "law", "score": 2.0},
            {"chunk_id": "b", "doc_id": "law", "score": 1.0},
        ], {}

    class BrokenReranker:
        def rerank(self, query, rows, chunks_by_id, *, top_k):
            raise RuntimeError("private model detail")

    monkeypatch.setattr("traffic_rag.orchestration.thin_langgraph.run_variant", fake_run_variant)
    result = ThinLangGraphRuntime(
        chunks,
        top_k=1,
        candidate_k=2,
        reranker_enabled=True,
        reranker=BrokenReranker(),
    ).invoke("question")

    assert [row["chunk_id"] for row in result["ranked_rows"]] == ["a"]
    assert result["reranker"]["applied"] is False
    assert result["reranker"]["fallback"] == "RuntimeError"
    assert "private model detail" not in str(result["reranker"])
