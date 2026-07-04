from traffic_rag.runtime.gemini import GeminiRuntime, GeminiRuntimeConfig, MockGeminiProvider
from traffic_rag.runtime.retriever import RETRIEVER_BM25_SAFE_ROUTER, RETRIEVER_ROUTED_INTENT_RERANK
from traffic_rag.config import ProductionConfig
from traffic_rag.runtime import ProductionRuntime


class FakeRetriever:
    def __init__(self, variant: str, chunk_id: str = "chunk-1") -> None:
        self.variant = variant
        self.calls = 0
        self.chunks_by_id = {
            chunk_id: {
                "chunk_id": chunk_id,
                "doc_id": "doc-1",
                "title": "Doc 1",
                "text": "noi dung nguon hop le",
                "validity": {
                    "effective_date": "2025-01-01",
                    "effective_date_verified": True,
                    "status_hint": "in_force",
                },
            }
        }

    def retrieve(self, query: str, *, request_id: str | None = None) -> dict:
        self.calls += 1
        chunk_id = next(iter(self.chunks_by_id))
        return {
            "request_id": request_id,
            "retriever_variant": self.variant,
            "retrieved_chunk_ids": [chunk_id],
            "retrieved_doc_ids": ["doc-1"],
            "ranked_chunks": [{"rank": 1, "chunk_id": chunk_id, "doc_id": "doc-1"}],
            "latency_ms": 1.0,
        }


def _runtime(tmp_path, provider, *, api_keys=("key-1", "key-2")):
    config = ProductionConfig(sqlite_path=tmp_path / "runtime.sqlite3", corpus_dir=tmp_path / "corpus")
    safe = FakeRetriever(RETRIEVER_BM25_SAFE_ROUTER)
    runtime = ProductionRuntime(
        config=config,
        retriever=safe,
        gemini=GeminiRuntime(
            GeminiRuntimeConfig(provider="mock", api_keys=api_keys, max_retries_per_key=1),
            provider=provider,
        ),
        corpus_manifest={"schema_version": "corpus-v1", "required_files": []},
    )
    runtime._retrievers[RETRIEVER_ROUTED_INTENT_RERANK] = FakeRetriever(RETRIEVER_ROUTED_INTENT_RERANK)
    return runtime


def test_p10_13_rule_router_selects_candidate_and_surfaces_key_rotation_without_raw_query(tmp_path):
    query = "Định nghĩa xe cơ giới là gì?"
    provider = MockGeminiProvider(
        responses=[{"answer": "Verified candidate answer", "citations": ["chunk-1"]}],
        errors=["rate_limit"],
    )
    runtime = _runtime(tmp_path, provider)

    result = runtime.answer({"request_id": "req-candidate", "query": query})

    assert result["ok"] is True
    assert result["retriever_variant"] == RETRIEVER_ROUTED_INTENT_RERANK
    assert result["meta"]["route_decision"]["selected_retriever_variant"] == RETRIEVER_ROUTED_INTENT_RERANK
    assert result["meta"]["gemini"]["key_rotation_count"] == 1
    assert result["meta"]["gemini"]["provider_attempts"] == 2
    assert query not in str(result)


def test_p10_13_safety_heavy_route_stays_on_bm25_control(tmp_path):
    provider = MockGeminiProvider(responses=[{"answer": "Verified safe answer", "citations": ["chunk-1"]}])
    runtime = _runtime(tmp_path, provider)

    result = runtime.answer({"request_id": "req-safe", "query": "Văn bản này còn hiệu lực không?"})

    assert result["ok"] is True
    assert result["retriever_variant"] == RETRIEVER_BM25_SAFE_ROUTER
    assert result["meta"]["route_decision"]["selected_retriever_variant"] == RETRIEVER_BM25_SAFE_ROUTER


def test_p10_13_rejected_answer_is_not_cached_and_rollback_metadata_is_recorded(tmp_path):
    provider = MockGeminiProvider(
        responses=[
            {"answer": "Unsafe citation", "citations": ["missing"]},
            {"answer": "Verified after retry", "citations": ["chunk-1"]},
        ]
    )
    runtime = _runtime(tmp_path, provider)

    first = runtime.answer({"request_id": "req-first", "query": "Định nghĩa xe cơ giới là gì?"})
    second = runtime.answer({"request_id": "req-second", "query": "Định nghĩa xe cơ giới là gì?"})

    assert first["ok"] is False
    assert first["answer"] == ""
    assert first["retriever_variant"] == RETRIEVER_BM25_SAFE_ROUTER
    assert first["meta"]["rollback_used"] is True
    assert second["ok"] is True
    assert second["meta"]["cache_hit"] is False
    assert len(provider.calls) == 2


def test_p10_13_all_keys_exhausted_fails_closed_to_bm25_rollback(tmp_path):
    provider = MockGeminiProvider(errors=["rate_limit", "rate_limit"])
    runtime = _runtime(tmp_path, provider, api_keys=("key-1", "key-2"))

    result = runtime.answer({"request_id": "req-exhausted", "query": "Định nghĩa xe cơ giới là gì?"})

    assert result["ok"] is False
    assert result["answer"] == ""
    assert result["error"]["class"] == "all_keys_exhausted"
    assert result["retriever_variant"] == RETRIEVER_BM25_SAFE_ROUTER
    assert result["meta"]["rollback_retriever_variant"] == RETRIEVER_BM25_SAFE_ROUTER
    assert result["meta"]["gemini"]["provider_attempts"] == 2
