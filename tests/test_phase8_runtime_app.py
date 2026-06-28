from traffic_rag.runtime.gemini import GeminiRuntime, GeminiRuntimeConfig, MockGeminiProvider
from traffic_eval.gates.phase8_runtime_app import RuntimeAppConfig, create_app
from traffic_rag.runtime.cache import sha256_text


class StubRetriever:
    def __init__(self):
        self.config = type(
            "Config",
            (),
            {
                "variant": "bm25_safe_router",
                "top_k": 1,
                "candidate_k": 50,
                "config_version": "stub-retriever-v1",
            },
        )()

    def retrieve(self, query, *, request_id=None):
        return {
            "request_id": request_id,
            "retriever_variant": self.config.variant,
            "config_version": self.config.config_version,
            "top_k": 1,
            "candidate_k": None,
            "latency_ms": 0.0,
            "query_sha256": sha256_text(query),
            "retrieved_chunk_ids": [],
            "retrieved_doc_ids": [],
            "ranked_chunks": [],
            "filters": {},
            "error": None,
            "fallback": None,
        }


def _app(provider):
    return create_app(
        config=RuntimeAppConfig(enable_source_verification=False, model_id="mock-model"),
        retriever=StubRetriever(),
        gemini=GeminiRuntime(
            GeminiRuntimeConfig(provider="mock", model_id="mock-model", api_keys=("mock-key",), max_retries_per_key=1),
            provider=provider,
        ),
        provenance=None,
    )


def test_health_exposes_function_based_runtime_components():
    app = _app(MockGeminiProvider())

    result = app.health()

    assert result["ok"] is True
    assert result["components"]["retriever"]["variant"] == "bm25_safe_router"
    assert result["components"]["gemini_runtime"]["provider"] == "mock"
    assert result["components"]["source_verification"]["version"]


def test_answer_schema_is_safe_and_cacheable_without_raw_query():
    query = "raw user query must not leak"
    provider = MockGeminiProvider(responses=[{"answer": "Safe answer", "citations": [], "refused": False}])
    app = _app(provider)

    first = app.answer({"request_id": "req-1", "query": query})
    second = app.answer({"request_id": "req-2", "query": query})

    assert first["ok"] is True
    assert first["status"] == "ok"
    assert first["answer"] == "Safe answer"
    assert first["citations"] == []
    assert first["error"] is None
    assert first["meta"]["query_sha256"] == sha256_text(query)
    assert first["meta"]["cache_hit"] is False
    assert second["meta"]["cache_hit"] is True
    assert query not in str(first)
    assert len(provider.calls) == 1


def test_answer_returns_controlled_error_shape_for_bad_request():
    app = _app(MockGeminiProvider())

    result = app.answer({"request_id": "req-empty", "query": ""})

    assert result["ok"] is False
    assert result["status"] == "error"
    assert result["refused"] is True
    assert result["error"] == {
        "class": "bad_request",
        "message": "query is required",
        "retryable": False,
        "request_id": "req-empty",
    }


def test_gemini_failure_fails_closed_with_controlled_error():
    app = _app(MockGeminiProvider(errors=["rate_limit"]))

    result = app.answer({"request_id": "req-rate", "query": "question"})

    assert result["ok"] is False
    assert result["status"] == "error"
    assert result["answer"] == ""
    assert result["error"]["class"] == "all_keys_exhausted"
    assert result["error"]["retryable"] is True
