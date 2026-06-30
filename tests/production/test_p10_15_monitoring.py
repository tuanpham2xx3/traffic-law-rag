import time
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from traffic_rag.runtime.gemini import GeminiRuntime, MockGeminiProvider, config_from_env
from traffic_rag.api.app import create_app
from traffic_rag.auth.security import AccessVerifier, TurnstileVerifier, make_test_access_assertion
from traffic_rag.config import API_HOST, OPS_HOST, ProductionConfig
from traffic_rag.monitoring import (
    AlertDispatcher,
    AlertEvent,
    MemoryAlertTransport,
    UsageAlertMonitor,
    assert_safe_payload,
    build_safe_metrics,
    evaluate_alerts,
)
from traffic_rag.runtime import ProductionRuntime
from traffic_rag.storage.sqlite import SQLiteStore


class FakeRetriever:
    def retrieve(self, query: str, *, request_id: str | None = None) -> dict:
        return {"retrieved_chunk_ids": ["chunk-1"], "retriever_variant": "bm25_safe_router", "latency_ms": 1.0}


def _runtime(tmp_path: Path) -> ProductionRuntime:
    config = ProductionConfig(
        sqlite_path=tmp_path / "runtime.sqlite3",
        corpus_dir=tmp_path / "corpus",
        frontend_dist=tmp_path / "dist",
    )
    return ProductionRuntime(
        config=config,
        retriever=FakeRetriever(),
        gemini=GeminiRuntime(
            config=config_from_env({"GEMINI_PROVIDER": "mock", "GEMINI_API_KEYS": "mock"}),
            provider=MockGeminiProvider([{"answer": "ok", "citations": ["chunk-1"]}]),
        ),
        corpus_manifest={"schema_version": "corpus-v1", "required_files": []},
    )


def _assertion() -> str:
    return make_test_access_assertion(
        email="owner@example.com",
        audience="aud",
        issuer="iss",
        secret="access-secret",
    )


def test_ops_metrics_are_access_protected_and_safe(tmp_path: Path) -> None:
    runtime = _runtime(tmp_path)
    app = create_app(
        config=runtime.config,
        store=SQLiteStore(runtime.config.sqlite_path),
        runtime=runtime,
        turnstile=TurnstileVerifier(test_mode=True),
        access=AccessVerifier(owner_email="owner@example.com", audience="aud", issuer="iss", test_secret="access-secret"),
        session_secret="x" * 40,
    )

    with TestClient(app, base_url=f"https://{API_HOST}") as client:
        denied = client.get("/ops/metrics", headers={"host": OPS_HOST})
        allowed = client.get("/ops/metrics", headers={"host": OPS_HOST, "cf-access-jwt-assertion": _assertion()})

    assert denied.status_code == 403
    assert allowed.status_code == 200
    payload = allowed.json()
    assert payload["ok"] is True
    assert payload["metrics"]["ready"] is True
    assert "queue" in payload["metrics"]
    assert "gemini_key" not in str(payload).casefold()
    assert "prompt" not in str(payload).casefold()


def test_ops_api_usage_is_access_protected_and_secret_safe(tmp_path: Path) -> None:
    runtime = _runtime(tmp_path)
    app = create_app(
        config=runtime.config,
        store=SQLiteStore(runtime.config.sqlite_path),
        runtime=runtime,
        turnstile=TurnstileVerifier(test_mode=True),
        access=AccessVerifier(
            owner_email="owner@example.com",
            audience="aud",
            issuer="iss",
            test_secret="access-secret",
        ),
        session_secret="x" * 40,
    )
    with TestClient(app, base_url=f"https://{API_HOST}") as client:
        denied = client.get("/ops/api-usage", headers={"host": OPS_HOST})
        allowed = client.get(
            "/ops/api-usage",
            headers={"host": OPS_HOST, "cf-access-jwt-assertion": _assertion()},
        )

    assert denied.status_code == 403
    assert allowed.status_code == 200
    assert allowed.json() == {
        "ok": True,
        "principal": {"role": "owner"},
        "models": [],
    }


def test_api_usage_alert_loop_starts_with_app_and_dispatches(tmp_path: Path) -> None:
    runtime = _runtime(tmp_path)
    runtime.gemini.usage_status = lambda: [
        {
            "project_id": "project-a",
            "model_id": "gemini-3.1-flash-lite",
            "utilization": {"rpm": 0.9, "rpd": 0.2},
            "alert_level": "critical",
        }
    ]
    transport = MemoryAlertTransport()
    app = create_app(
        config=runtime.config,
        store=SQLiteStore(runtime.config.sqlite_path),
        runtime=runtime,
        turnstile=TurnstileVerifier(test_mode=True),
        access=AccessVerifier(
            owner_email="owner@example.com",
            audience="aud",
            issuer="iss",
            test_secret="access-secret",
        ),
        session_secret="x" * 40,
        alert_transport=transport,
    )

    with TestClient(app):
        deadline = time.time() + 2
        while not transport.deliveries and time.time() < deadline:
            time.sleep(0.01)
        assert transport.deliveries
        task = app.state.production.api_usage_alert_task
        assert task is not None and not task.done()

    assert app.state.production.api_usage_alert_task is None
    assert "project-a" not in str(transport.deliveries)
    assert "gemini-3.1-flash-lite" not in str(transport.deliveries)


def test_ops_root_serves_dashboard_only_with_access(tmp_path: Path) -> None:
    runtime = _runtime(tmp_path)
    runtime.config.frontend_dist.mkdir(parents=True)
    (runtime.config.frontend_dist / "index.html").write_text("<main>ops dashboard</main>", encoding="utf-8")
    app = create_app(
        config=runtime.config,
        store=SQLiteStore(runtime.config.sqlite_path),
        runtime=runtime,
        turnstile=TurnstileVerifier(test_mode=True),
        access=AccessVerifier(
            owner_email="owner@example.com",
            audience="aud",
            issuer="iss",
            test_secret="access-secret",
        ),
        session_secret="x" * 40,
    )

    with TestClient(app, base_url=f"https://{OPS_HOST}") as client:
        denied = client.get("/")
        allowed = client.get("/", headers={"cf-access-jwt-assertion": _assertion()})

    assert denied.status_code == 403
    assert allowed.status_code == 200
    assert "ops dashboard" in allowed.text
    assert allowed.headers["cache-control"] == "no-store"


def test_alert_dispatcher_suppresses_duplicates_and_sends_recovery() -> None:
    now = [1000.0]
    transport = MemoryAlertTransport()
    dispatcher = AlertDispatcher(transport=transport, monotonic=lambda: now[0])
    event = AlertEvent(
        severity="WARNING",
        event_code="queue_depth_high",
        timestamp=now[0],
        environment="test",
        release_id="r1",
        metric="queue_depth",
        current=25,
        threshold=20,
        suggested_action="Check provider latency.",
    )

    first = dispatcher.dispatch(event)
    duplicate = dispatcher.dispatch(event)
    recovery = dispatcher.recover(event)

    assert first.sent is True
    assert duplicate.suppressed is True
    assert recovery.sent is True
    assert recovery.recovered is True
    assert len(transport.deliveries) == 2


def test_api_usage_alert_monitor_redacts_project_and_sends_recovery() -> None:
    now = [1000.0]
    transport = MemoryAlertTransport()
    dispatcher = AlertDispatcher(transport=transport, monotonic=lambda: now[0])
    monitor = UsageAlertMonitor(
        dispatcher=dispatcher,
        environment="test",
        release_id="r1",
        clock=lambda: now[0],
    )
    warning = {
        "project_id": "private-project-label",
        "model_id": "gemini-3.1-flash-lite",
        "utilization": {"rpm": 0.86, "rpd": 0.2},
        "alert_level": "warning",
    }

    first = monitor.refresh([warning])
    duplicate = monitor.refresh([warning])
    recovered = monitor.refresh(
        [{**warning, "utilization": {"rpm": 0.1}, "alert_level": "normal"}]
    )

    assert first[0].sent is True
    assert duplicate[0].suppressed is True
    assert recovered[0].recovered is True
    rendered = str(transport.deliveries)
    assert "private-project-label" not in rendered
    assert "gemini-3.1-flash-lite" not in rendered
    assert "api_usage." in rendered


def test_safe_payload_rejects_raw_content_and_secret_markers() -> None:
    with pytest.raises(ValueError):
        assert_safe_payload({"event_code": "bad", "prompt": "raw prompt"})
    with pytest.raises(ValueError):
        assert_safe_payload({"event_code": "bad", "details": "TELEGRAM_TOKEN=secret"})


def test_metrics_evaluator_flags_queue_and_runtime(tmp_path: Path) -> None:
    store = SQLiteStore(tmp_path / "runtime.sqlite3")
    store.migrate()

    class Queue:
        capacity = 40
        depth = 25

        @staticmethod
        def estimated_wait_seconds() -> float:
            return 25.0

    metrics = build_safe_metrics(
        store=store,
        queue=Queue(),
        runtime_health={"ready": False, "retriever_variant": "bm25_safe_router", "unsafe": "raw"},
        state_dir=tmp_path,
        environment="test",
        release_id="r1",
    )
    events = evaluate_alerts(metrics)

    assert metrics.as_dict()["runtime"] == {"ready": False, "retriever_variant": "bm25_safe_router"}
    assert {event.event_code for event in events} >= {"queue_depth_high", "runtime_not_ready"}


def test_be14c_memory_metrics_are_aggregate_and_non_negative(tmp_path: Path) -> None:
    store = SQLiteStore(tmp_path / "runtime.sqlite3")
    store.migrate()

    metrics = build_safe_metrics(
        store=store,
        queue=object(),
        runtime_health={"ready": True},
        state_dir=tmp_path,
        memory_counters={
            "selected": 7,
            "stale": 2,
            "rebuild_succeeded": 1,
            "rebuild_dead_letter": -1,
        },
    )

    assert metrics.as_dict()["memory_counters"] == {
        "rebuild_dead_letter": 0,
        "rebuild_succeeded": 1,
        "selected": 7,
        "stale": 2,
    }
    assert_safe_payload(metrics.as_dict())


def test_retention_cleanup_removes_only_expired_safe_records(tmp_path: Path) -> None:
    store = SQLiteStore(tmp_path / "runtime.sqlite3")
    store.migrate()
    now = time.time()
    store.cache_verified_answer(
        cache_key="expired",
        corpus_fingerprint="fp",
        verifier_version="v",
        answer={"answer": "safe"},
        expires_at=now - 1,
    )
    store.cache_verified_answer(
        cache_key="live",
        corpus_fingerprint="fp",
        verifier_version="v",
        answer={"answer": "safe"},
        expires_at=now + 60,
    )

    deleted = store.cleanup_expired(now=now)

    assert deleted["verified_answer_cache"] == 1
    assert store.get_cached_answer(cache_key="expired", corpus_fingerprint="fp", verifier_version="v") is None
    assert store.get_cached_answer(cache_key="live", corpus_fingerprint="fp", verifier_version="v") == {"answer": "safe"}
