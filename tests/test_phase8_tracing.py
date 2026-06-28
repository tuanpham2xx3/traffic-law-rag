import json

from traffic_eval.gates.phase8_tracing import build_safe_trace, sha256_text, write_trace_jsonl


def _trace(**overrides):
    data = {
        "request_id": "req-1",
        "query": "Raw user question must not be logged",
        "mode": "shadow",
        "retriever_variant": "bm25_safe_router",
        "router_variant": "rule_router",
        "route_decision": {
            "selected_retriever_variant": "bm25_safe_router",
            "confidence": 0.9,
            "rationale_code": "safety_heavy_safe_router",
            "route": "safe_router_expanded_context",
            "query": "unsafe nested query",
            "signals": {"temporal": True, "raw_query": "nested leak"},
        },
        "model_id": "gemini-test",
        "config_version": "phase8-test",
        "source_fingerprints": {"chunks_sha256": "c" * 64},
        "cache_key": "k" * 64,
        "cache_hit_by_layer": {"answer": False},
        "retrieved_chunk_ids": ["chunk-1", "chunk-1", "chunk-2"],
        "expanded_chunk_ids": ["chunk-3"],
        "citation_ids": ["chunk-1"],
        "source_verdict": "passed",
        "latency_ms_by_stage": {"retrieval": 1.25},
        "provider_error_class": "",
        "fallback": "",
        "rollback_used": False,
        "raw_query": "unsafe raw query",
        "prompt": "unsafe prompt",
        "gemini_api_key": "unsafe-key",
    }
    data.update(overrides)
    return build_safe_trace(**data)


def test_trace_builder_hashes_query_and_redacts_raw_payloads():
    trace = _trace()
    encoded = json.dumps(trace, ensure_ascii=False, sort_keys=True)

    assert trace["query_sha256"] == sha256_text("Raw user question must not be logged")
    assert "Raw user question must not be logged" not in encoded
    assert "unsafe prompt" not in encoded
    assert "unsafe-key" not in encoded
    assert "unsafe nested query" not in encoded
    assert "nested leak" not in encoded
    assert trace["retrieved_chunk_ids"] == ["chunk-1", "chunk-2"]
    assert trace["route_decision"]["rationale_code"] == "safety_heavy_safe_router"


def test_trace_id_can_be_deterministic_or_uuid():
    first = _trace()
    second = _trace()
    third = _trace(deterministic_id=False)

    assert first["trace_id"] == second["trace_id"]
    assert third["trace_id"] != first["trace_id"]


def test_write_trace_jsonl_round_trips_safe_shape(tmp_path):
    path = tmp_path / "traces.jsonl"
    trace = _trace()

    write_trace_jsonl(path, [trace])

    loaded = json.loads(path.read_text(encoding="utf-8"))
    assert loaded == trace
    assert "Raw user question must not be logged" not in path.read_text(encoding="utf-8")
