import json
from pathlib import Path

import pytest

from traffic_rag.config import ConfigError, ProductionConfig, load_production_config
from traffic_rag.runtime import ProductionRuntime
from traffic_rag.runtime.gemini import GeminiRuntime, GeminiRuntimeConfig, MockGeminiProvider
from traffic_rag.runtime.live_canary_capture import (
    assign_canary_subject,
    canary_config_from_production,
    record_live_canary_router_access,
    sha256_text,
)
from traffic_rag.runtime.retriever import (
    RETRIEVER_BM25_SAFE_ROUTER,
    RETRIEVER_BM25_VALIDITY_LOCATION_LOCKED_CANDIDATE,
)
from traffic_rag.state import SQLiteStateStore


QUERY = "điểm b khoản 1 Điều 32 Nghị định 168"
APPROVED_PHASE17_FINGERPRINT = "27e0fb116397bfc8809372978c08d25d88d2b6e1ce170a79d3ff882c693f7b5c"


class VariantRetriever:
    def __init__(self, variant: str, chunk_id: str):
        self.config = type(
            "Config",
            (),
            {
                "variant": variant,
                "top_k": 1,
                "candidate_k": 50,
                "config_version": "test-retriever-v1",
            },
        )()
        self.chunk_id = chunk_id
        self._chunks = [
            {
                "chunk_id": chunk_id,
                "doc_id": "ND-168-2024",
                "title": "Nghi dinh 168",
                "text": "Verified answer",
                "validity": {
                    "effective_date": "2025-01-01",
                    "effective_date_verified": True,
                    "status_hint": "in_force",
                },
            }
        ]
        self._chunks_by_id = {chunk_id: self._chunks[0]}

    @property
    def chunks(self):
        return self._chunks

    @property
    def chunks_by_id(self):
        return self._chunks_by_id

    @property
    def index(self):
        return {"stub": True}

    def retrieve(self, query, *, request_id=None):
        return {
            "request_id": request_id,
            "retriever_variant": self.config.variant,
            "config_version": self.config.config_version,
            "top_k": 1,
            "candidate_k": None,
            "latency_ms": 4.0,
            "query_sha256": sha256_text(query),
            "retrieved_chunk_ids": [self.chunk_id],
            "retrieved_doc_ids": ["ND-168-2024"],
            "ranked_chunks": [{"rank": 1, "chunk_id": self.chunk_id, "doc_id": "ND-168-2024"}],
            "filters": {
                "location_lock": {
                    "applied": True,
                    "ambiguous": False,
                    "level": 4,
                    "parsed_location": {
                        "doc_id": "ND-168-2024",
                        "article": "32",
                        "clause": "1",
                        "point": "b",
                    },
                }
            },
            "error": None,
            "fallback": None,
        }


def _read_jsonl(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def _config(tmp_path: Path, *, enabled: bool = True) -> ProductionConfig:
    observation_log = tmp_path / "live_observation_log.jsonl"
    router_log = tmp_path / "router_access_log.jsonl"
    return ProductionConfig(
        sqlite_path=tmp_path / "runtime.sqlite3",
        public_hosts=("hoidapgiaothong.pqt69.site", "testserver"),
        api_hosts=("apihoidapgiaothong.pqt69.site", "testserver"),
        ops_hosts=("opshoidapgiaothong.pqt69.site",),
        live_canary_enabled=enabled,
        live_canary_capture_enabled=enabled,
        live_canary_observation_window_id="phase21-window",
        live_canary_observation_log_path=observation_log,
        live_canary_router_access_log_path=router_log,
    )


def _candidate_request_id(config: ProductionConfig) -> str:
    canary_config = canary_config_from_production(config)
    for index in range(TRAFFIC_SEARCH_LIMIT):
        request_id = f"phase21-candidate-{index}"
        assignment = assign_canary_subject(
            request_id,
            config=canary_config,
            query_type="exact_citation_lookup",
        )
        if assignment.served_variant == "candidate":
            return request_id
    raise AssertionError("candidate bucket not found")


TRAFFIC_SEARCH_LIMIT = 50_000


def _runtime(tmp_path: Path, config: ProductionConfig, *, citation: str) -> ProductionRuntime:
    provider = MockGeminiProvider(responses=[{"answer": "Verified answer", "citations": [citation]}])
    gemini = GeminiRuntime(
        GeminiRuntimeConfig(provider="mock", model_id="mock-model", api_keys=("mock-key",), max_retries_per_key=1),
        provider=provider,
    )
    runtime = ProductionRuntime(
        config=config,
        state=SQLiteStateStore(config.sqlite_path),
        retriever=VariantRetriever(RETRIEVER_BM25_SAFE_ROUTER, "control-chunk"),
        gemini=gemini,
    )
    runtime._retrievers[RETRIEVER_BM25_VALIDITY_LOCATION_LOCKED_CANDIDATE] = VariantRetriever(
        RETRIEVER_BM25_VALIDITY_LOCATION_LOCKED_CANDIDATE,
        "candidate-chunk",
    )
    return runtime


def test_live_canary_runtime_routes_candidate_and_writes_sanitized_observation(tmp_path):
    config = _config(tmp_path)
    request_id = _candidate_request_id(config)
    runtime = _runtime(tmp_path, config, citation="candidate-chunk")

    result = runtime.answer({"request_id": request_id, "query": QUERY})

    assert result["ok"] is True
    assert result["retriever_variant"] == RETRIEVER_BM25_VALIDITY_LOCATION_LOCKED_CANDIDATE
    assignment = result["meta"]["live_canary_assignment"]
    assert assignment["served_variant"] == "candidate"
    assert assignment["config_fingerprint"] == APPROVED_PHASE17_FINGERPRINT
    observation_rows = _read_jsonl(config.live_canary_observation_log_path)
    assert len(observation_rows) == 1
    row = observation_rows[0]
    assert row["request_id"] == request_id
    assert row["served_retriever"] == RETRIEVER_BM25_VALIDITY_LOCATION_LOCKED_CANDIDATE
    assert row["top1_chunk_id_hash"] == sha256_text("candidate-chunk")
    assert row["top1_chunk_id_hash"] != "candidate-chunk"
    assert row["query_sha256"] == sha256_text(QUERY)
    assert row["location_lock"]["doc_id_hash"] == sha256_text("ND-168-2024")
    serialized = json.dumps(row, ensure_ascii=False)
    assert QUERY not in serialized
    assert "Verified answer" not in serialized
    assert "candidate-chunk" not in serialized


def test_live_canary_router_access_uses_runtime_assignment_without_raw_payload(tmp_path):
    config = _config(tmp_path)
    request_id = _candidate_request_id(config)
    runtime = _runtime(tmp_path, config, citation="candidate-chunk")
    result = runtime.answer({"request_id": request_id, "query": QUERY})

    assert record_live_canary_router_access(config, result) is True

    router_rows = _read_jsonl(config.live_canary_router_access_log_path)
    observation_row = _read_jsonl(config.live_canary_observation_log_path)[0]
    assert len(router_rows) == 1
    router_row = router_rows[0]
    for field in (
        "request_id",
        "observation_window_id",
        "served_variant",
        "served_retriever",
        "subject_sha256",
        "config_fingerprint",
        "bucket",
        "assignment_reason",
    ):
        assert router_row[field] == observation_row[field]
    assert router_row["evidence_source"] == "live_canary_router_access_log"
    assert router_row["runtime_answer_observed"] is True
    assert QUERY not in json.dumps(router_row, ensure_ascii=False)


def test_live_canary_disabled_does_not_assign_or_capture(tmp_path):
    config = ProductionConfig(
        sqlite_path=tmp_path / "runtime.sqlite3",
        public_hosts=("hoidapgiaothong.pqt69.site", "testserver"),
        api_hosts=("apihoidapgiaothong.pqt69.site", "testserver"),
        ops_hosts=("opshoidapgiaothong.pqt69.site",),
    )
    runtime = _runtime(tmp_path, config, citation="control-chunk")

    result = runtime.answer({"request_id": "req-control", "query": QUERY})

    assert "live_canary_assignment" not in result["meta"]
    assert not (tmp_path / "live_observation_log.jsonl").exists()


def test_live_canary_config_fails_closed_for_unobserved_enablement(tmp_path):
    config = ProductionConfig(
        sqlite_path=tmp_path / "runtime.sqlite3",
        public_hosts=("hoidapgiaothong.pqt69.site", "testserver"),
        api_hosts=("apihoidapgiaothong.pqt69.site", "testserver"),
        ops_hosts=("opshoidapgiaothong.pqt69.site",),
        live_canary_enabled=True,
        live_canary_capture_enabled=False,
        live_canary_observation_window_id="phase21-window",
    )
    with pytest.raises(ConfigError, match="requires live canary capture"):
        config.validate()


def test_live_canary_config_requires_capture_paths(tmp_path):
    config = ProductionConfig(
        sqlite_path=tmp_path / "runtime.sqlite3",
        public_hosts=("hoidapgiaothong.pqt69.site", "testserver"),
        api_hosts=("apihoidapgiaothong.pqt69.site", "testserver"),
        ops_hosts=("opshoidapgiaothong.pqt69.site",),
        live_canary_enabled=True,
        live_canary_capture_enabled=True,
        live_canary_observation_window_id="phase21-window",
        live_canary_observation_log_path=tmp_path / "live.jsonl",
        live_canary_router_access_log_path=None,
    )
    with pytest.raises(ConfigError, match="requires observation and router access log paths"):
        config.validate()


def test_live_canary_config_loads_phase21_env(tmp_path):
    config = load_production_config(
        {
            "TRAFFIC_RAG_ROOT": str(tmp_path),
            "TRAFFIC_RAG_PUBLIC_HOSTS": "hoidapgiaothong.pqt69.site,testserver",
            "TRAFFIC_RAG_API_HOSTS": "apihoidapgiaothong.pqt69.site,testserver",
            "TRAFFIC_RAG_OPS_HOSTS": "opshoidapgiaothong.pqt69.site",
            "TRAFFIC_RAG_LIVE_CANARY_ENABLED": "true",
            "TRAFFIC_RAG_LIVE_CANARY_CAPTURE_ENABLED": "true",
            "TRAFFIC_RAG_LIVE_CANARY_PERCENT": "5",
            "TRAFFIC_RAG_LIVE_CANARY_OBSERVATION_WINDOW_ID": "phase21-window",
            "TRAFFIC_RAG_LIVE_CANARY_OBSERVATION_LOG": str(tmp_path / "live.jsonl"),
            "TRAFFIC_RAG_LIVE_CANARY_ROUTER_ACCESS_LOG": str(tmp_path / "router.jsonl"),
            "TRAFFIC_RAG_LIVE_CANARY_ROLLBACK_LOG": str(tmp_path / "rollback.json"),
        }
    )

    assert config.live_canary_enabled is True
    assert config.live_canary_capture_enabled is True
    assert config.live_canary_percent == 5.0
    assert config.live_canary_observation_window_id == "phase21-window"
    assert config.live_canary_observation_log_path == tmp_path / "live.jsonl"
    assert config.live_canary_router_access_log_path == tmp_path / "router.jsonl"
