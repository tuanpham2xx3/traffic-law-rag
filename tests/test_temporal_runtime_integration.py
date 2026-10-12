"""Local opt-in integration; no live endpoint or global corpus dependency."""
import hashlib
import json
import time
from uuid import uuid4

from fastapi.testclient import TestClient
import pytest

from traffic_rag.api import create_fastapi_app
from traffic_rag.auth.security import AccessVerifier, DemoIdentityResolver
from traffic_rag.config import API_HOST, PUBLIC_HOST, ProductionConfig
from traffic_rag.repositories.demo_history import DemoGuestHistoryRepository
from traffic_rag.runtime import ProductionRuntime
from traffic_rag.runtime.gemini import GeminiRuntime, GeminiRuntimeConfig, MockGeminiProvider
from traffic_rag.runtime.retriever import RuntimeRetriever, RuntimeRetrieverConfig
from traffic_rag.runtime.temporal_answer_service import load_reviewed_date_registry
from traffic_rag.runtime.temporal_runtime_adapter import TemporalRuntimeAdapter
from traffic_rag.security.content_encryption import ContentCipher


QUERY = "47/2024/TT-BGTVT có hiệu lực từ ngày nào?"


def composed_runtime(tmp_path):
    body = "Thông tư này có hiệu lực từ ngày 01 tháng 01 năm 2025."
    source = {"chunk_id": "TT-X::dieu_9::khoan_1::0001", "doc_id": "TT-X",
              "official_symbol": "47/2024/TT-BGTVT", "title": "Thông tư mẫu",
              "text": body, "heading_chain": ["Điều 9. Hiệu lực thi hành"],
              "article_path": {"article": "Điều 9", "clause": "1", "point": None},
              "page_start": 3, "page_end": 3, "norm_type": "rule", "topic": "implementation"}
    corpus = {source["chunk_id"]: source}
    corpus_dir = tmp_path / "corpus"
    corpus_dir.mkdir()
    path = corpus_dir / "tiny-source.jsonl"
    path.write_text(json.dumps(source, ensure_ascii=False) + "\n", encoding="utf-8")
    digest = hashlib.sha256(body.encode()).hexdigest()
    dates = [{"date": "2025-01-01", "role": "general_start", "target": "TT-X"}]
    selection = [{"id": "source01", "document_id": "TT-X", "official_symbol": source["official_symbol"],
                  "source": {"chunk_id": source["chunk_id"], "text": body, "text_sha256": digest},
                  "expected_dates": dates}]
    report = {"gate": "PASS_SOURCE_DATES", "source_count": 1,
              "approved_source_ids": [source["chunk_id"]], "missing_jobs": [], "job_errors": [],
              "rows": [{"id": "source01", "source_chunk_id": source["chunk_id"],
                        "source_text_sha256": digest, "approved": True, "issues": [],
                        "review": {"id": "source01", "verdict": "pass", "dates": dates,
                                   "reasons": ["Synthetic fixture PDF comparison"],
                                   "missing_conditions": [], "source_text_sha256": digest}}]}
    selection_path, report_path = tmp_path / "selection.json", tmp_path / "review.json"
    selection_path.write_text(json.dumps(selection), encoding="utf-8")
    report_path.write_text(json.dumps(report), encoding="utf-8")
    registry = load_reviewed_date_registry(corpus, report_path, selection_path,
        expected_report_sha256=hashlib.sha256(report_path.read_bytes()).hexdigest(),
        expected_selection_sha256=hashlib.sha256(selection_path.read_bytes()).hexdigest())
    config = ProductionConfig(app_mode="demo_ip", history_backend="sqlite_demo",
        dry_run_auth=True, corpus_dir=corpus_dir, chunks_path=path,
        sqlite_path=tmp_path / "runtime.sqlite3", demo_history_path=tmp_path / "demo.sqlite3")
    provider = MockGeminiProvider(responses=[])
    retriever = RuntimeRetriever(RuntimeRetrieverConfig(chunks_path=path, variant="bm25_safe_router",
        reranker_enabled=False))
    base = ProductionRuntime(config, retriever=retriever, gemini=GeminiRuntime(
        GeminiRuntimeConfig(provider="mock", api_keys=("test-key",)), provider=provider))
    adapter = TemporalRuntimeAdapter(base, corpus, reviewed_dates=registry, as_of="2026-01-01")
    return adapter, base, provider


def test_real_retriever_and_production_runtime_source_only_composition(tmp_path):
    adapter, base, provider = composed_runtime(tmp_path)
    result = adapter.answer({"query": QUERY, "request_id": "integration-local"})
    assert isinstance(base, ProductionRuntime) and isinstance(base.retriever, RuntimeRetriever)
    assert result["status"] == "completed" and result["source_verdict"] == "passed"
    assert result["citations"] == ["TT-X::dieu_9::khoan_1::0001"]
    assert "2025-01-01" in result["answer"] and provider.calls == []
    assert result["meta"]["temporal"]["live_deployed"] is False
    assert result["meta"]["temporal"]["legal_current_assurance"] is False


@pytest.mark.parametrize("query", ["", "xin chào", "hỏi thêm được không"])
def test_real_base_ordinary_fallback_does_not_gain_temporal_metadata(tmp_path, query):
    adapter, base, provider = composed_runtime(tmp_path)
    payload = {"query": query, "request_id": "ordinary"}
    expected = base.answer(payload, context=[])
    calls_before = list(provider.calls)
    result = adapter.answer(payload, context=[])
    assert {k: result.get(k) for k in ("ok", "status", "answer", "citations", "source_verdict")} == {
        k: expected.get(k) for k in ("ok", "status", "answer", "citations", "source_verdict")}
    assert "temporal" not in result.get("meta", {})
    assert provider.calls[len(calls_before):] == calls_before


def test_demo_api_identity_and_csrf_still_guard_composed_runtime(tmp_path):
    adapter, base, provider = composed_runtime(tmp_path)
    cipher = ContentCipher(key=b"k" * 32, key_version=1)
    app = create_fastapi_app(base.config, runtime=adapter,
        session_secret="local-test-session-secret-at-least-32-chars",
        access=AccessVerifier(owner_email="owner@example.com"), content_cipher=cipher,
        demo_identity=DemoIdentityResolver("s" * 32),
        demo_history=DemoGuestHistoryRepository(base.config.demo_history_path, cipher))
    tab_id = str(uuid4())
    headers = {"host": API_HOST, "origin": f"https://{PUBLIC_HOST}", "x-tab-id": tab_id}
    with TestClient(app, base_url=f"https://{API_HOST}", client=("127.0.0.1", 50000)) as client:
        session = client.post("/v1/session", headers=headers, json={"action": "chat_session"})
        assert session.status_code == 200
        invalid = client.post("/v1/ask", headers={**headers, "x-tab-id": "bad",
                              "x-csrf-token": session.json()["csrf_token"]},
                              json={"message": QUERY, "idempotency_key": str(uuid4())})
        assert invalid.status_code == 401
        denied = client.post("/v1/ask", headers=headers,
            json={"message": QUERY, "idempotency_key": str(uuid4())})
        assert denied.status_code == 403
        asked = client.post("/v1/ask", headers={**headers, "x-csrf-token": session.json()["csrf_token"]},
            json={"message": QUERY, "idempotency_key": str(uuid4())})
        assert asked.status_code == 202
        request_id = asked.json()["request_id"]
        for _ in range(100):
            result = client.get(f"/v1/requests/{request_id}", headers={"host": API_HOST})
            if result.json().get("status") in {"completed", "refused", "failed"}:
                break
            time.sleep(0.01)
        assert result.status_code == 200
        assert result.json()["status"] == "completed"
        assert provider.calls == []
