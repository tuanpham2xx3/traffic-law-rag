from __future__ import annotations

import threading
import time
import json
from typing import Any

from fastapi.testclient import TestClient

from traffic_rag.api import create_fastapi_app
from traffic_rag.config import API_HOST, PUBLIC_HOST, ProductionConfig
from traffic_rag.storage.sqlite import SQLiteStore
from traffic_rag.runtime.gemini import GeminiRuntime, GeminiRuntimeConfig, MockGeminiProvider


SESSION_SECRET = "phase-2-test-session-secret-is-at-least-32-chars"


class RecordingRuntime:
    def __init__(
        self,
        *,
        delay_seconds: float = 0,
        result: dict[str, Any] | None = None,
    ) -> None:
        self.ready = True
        self.delay_seconds = delay_seconds
        self.result = result or {
            "ok": True,
            "answer": "Verified answer.",
            "citations": [],
        }
        self.calls = 0
        self.active = 0
        self.max_active = 0
        self._lock = threading.Lock()

    def warm(self) -> None:
        self.ready = True

    def health(self) -> dict[str, bool]:
        return {"ready": self.ready}

    def answer(self, payload: dict[str, Any]) -> dict[str, Any]:
        with self._lock:
            self.calls += 1
            self.active += 1
            self.max_active = max(self.max_active, self.active)
        try:
            if self.delay_seconds:
                time.sleep(self.delay_seconds)
            return self.result
        finally:
            with self._lock:
                self.active -= 1


def _config(tmp_path, **overrides: Any) -> ProductionConfig:
    values = {
        "sqlite_path": tmp_path / "runtime.sqlite3",
        "dry_run_auth": True,
        "gemini_concurrency": 2,
        "request_timeout_seconds": 1,
        "sse_max_seconds": 1,
        "sse_poll_interval": 0.01,
        "sse_event_max_bytes": 4096,
        "sse_per_session": 1,
        "provider_daily_request_budget": 100,
    }
    values.update(overrides)
    return ProductionConfig(**values)


def _client(config: ProductionConfig, runtime: RecordingRuntime) -> TestClient:
    return TestClient(
        create_fastapi_app(
            config,
            runtime=runtime,
            session_secret=SESSION_SECRET,
        ),
        base_url=f"https://{API_HOST}",
    )


def _create_session(client: TestClient) -> str:
    response = client.post(
        "/v1/session",
        headers={"host": API_HOST, "origin": f"https://{PUBLIC_HOST}"},
        json={"action": "chat_session"},
    )
    assert response.status_code == 200
    return str(response.json()["csrf_token"])


def _ask(client: TestClient, csrf: str, *, key: str) -> str:
    response = client.post(
        "/v1/ask",
        headers={
            "host": API_HOST,
            "origin": f"https://{PUBLIC_HOST}",
            "X-CSRF-Token": csrf,
        },
        json={"message": "What is the rule?", "context": [], "idempotency_key": key},
    )
    assert response.status_code == 202, response.text
    body = response.json()
    assert body["status"] == "accepted"
    assert body["stage"] == "queued"
    assert set(body["queue"]) == {"position", "estimated_wait_seconds"}
    return str(body["request_id"])


def _wait_for_terminal(client: TestClient, request_id: str, timeout: float = 3) -> dict[str, Any]:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        response = client.get(
            f"/v1/requests/{request_id}",
            headers={"host": API_HOST},
        )
        assert response.status_code == 200, response.text
        body = response.json()
        if body["status"] in {"completed", "refused", "failed", "expired", "cancelled"}:
            return body
        time.sleep(0.01)
    raise AssertionError(f"request {request_id} did not reach a terminal state")


def _sse_status_payloads(body: bytes) -> list[dict[str, Any]]:
    payloads: list[dict[str, Any]] = []
    for event in body.decode("utf-8").split("\n\n"):
        if "event: status" not in event:
            continue
        data_lines = [line.removeprefix("data: ") for line in event.splitlines() if line.startswith("data: ")]
        if data_lines:
            payloads.append(json.loads("\n".join(data_lines)))
    return payloads


def test_store_rejects_illegal_and_terminal_state_transitions(tmp_path):
    store = SQLiteStore(tmp_path / "runtime.sqlite3")
    store.migrate()
    store.create_session(session_hash="session", csrf_hash="csrf", expires_at=time.time() + 60)
    request_id, created = store.claim_request_for_active_session(
        session_hash="session",
        idempotency_hash="idem",
        request_id="request",
    )
    assert created

    assert not store.transition_request(
        request_id=request_id,
        from_statuses=("processing",),
        to_status="completed",
        result={"ok": True},
    )
    assert store.transition_request(
        request_id=request_id,
        from_statuses=("accepted",),
        to_status="processing",
    )
    assert store.transition_request(
        request_id=request_id,
        from_statuses=("processing",),
        to_status="completed",
        result={"ok": True},
    )
    assert not store.transition_request(
        request_id=request_id,
        from_statuses=("completed",),
        to_status="processing",
    )
    assert store.get_request_status(request_id)["status"] == "completed"


def test_store_allows_processing_to_clarification_pending_transition(tmp_path):
    store = SQLiteStore(tmp_path / "runtime.sqlite3")
    store.migrate()
    store.create_session(session_hash="session", csrf_hash="csrf", expires_at=time.time() + 60)
    request_id, created = store.claim_request_for_active_session(
        session_hash="session",
        idempotency_hash="idem",
        request_id="request",
    )
    assert created
    assert store.transition_request(
        request_id=request_id,
        from_statuses=("accepted",),
        to_status="processing",
    )
    assert store.transition_request(
        request_id=request_id,
        from_statuses=("processing",),
        to_status="clarification_pending",
        result={
            "ok": True,
            "status": "needs_clarification",
            "answer": "Bạn vui lòng bổ sung loại phương tiện.",
        },
    )
    stored = store.get_request_status(request_id)
    assert stored["status"] == "clarification_pending"
    assert stored["stage"] == "needs_clarification"


def test_provider_daily_budget_is_atomic_and_survives_restart(tmp_path):
    path = tmp_path / "runtime.sqlite3"
    first = SQLiteStore(path)
    first.migrate()
    now = 1_800_000_000

    assert first.consume_provider_budget(limit=2, now=now).allowed
    assert first.consume_provider_budget(limit=2, now=now).allowed
    exhausted = first.consume_provider_budget(limit=2, now=now)
    assert not exhausted.allowed
    assert exhausted.retry_after_seconds > 0

    restarted = SQLiteStore(path)
    restarted.migrate()
    assert not restarted.consume_provider_budget(limit=2, now=now + 1).allowed
    assert restarted.consume_provider_budget(limit=2, now=now + 86_400).allowed


def test_provider_gate_runs_before_every_retry_and_key_rotation():
    gate_calls = 0

    def gate() -> None:
        nonlocal gate_calls
        gate_calls += 1

    provider = MockGeminiProvider(errors=["rate_limit", "quota_exceeded"])
    runtime = GeminiRuntime(
        GeminiRuntimeConfig(
            provider="mock",
            api_keys=("key-1", "key-2"),
            max_retries_per_key=1,
        ),
        provider=provider,
        provider_call_gate=gate,
    )

    runtime.generate(prompt="safe", query="safe")

    assert len(provider.calls) == 2
    assert gate_calls == 2


def test_provider_breaker_persists_and_exposes_only_bounded_retry(tmp_path):
    path = tmp_path / "runtime.sqlite3"
    store = SQLiteStore(path)
    store.migrate()
    store.open_provider_breaker(reason="rate_limit", retry_after_seconds=90, now=1000)

    assert SQLiteStore(path).provider_breaker_status(now=1001) == (True, 89)
    assert SQLiteStore(path).provider_breaker_status(now=1091) == (False, 0)


def test_worker_consumes_accepted_request_and_records_success(tmp_path):
    runtime = RecordingRuntime()
    with _client(_config(tmp_path), runtime) as client:
        csrf = _create_session(client)
        request_id = _ask(client, csrf, key="success")
        status = _wait_for_terminal(client, request_id)

    assert status["status"] == "completed"
    assert status["result"]["ok"] is True
    assert status["stage"] == "completed"
    assert status["queue"] == {"position": None, "estimated_wait_seconds": None}
    assert runtime.calls == 1


def test_worker_completes_with_fallback_when_clarification_payload_is_missing(tmp_path):
    runtime = RecordingRuntime(
        result={
            "ok": True,
            "status": "needs_clarification",
            "answer": "Bạn vui lòng bổ sung loại phương tiện.",
            "citations": [],
            "source_verdict": "clarification_required",
        }
    )
    with _client(_config(tmp_path, clarification_enabled=False), runtime) as client:
        csrf = _create_session(client)
        request_id = _ask(client, csrf, key="missing-clarification-payload")
        status = _wait_for_terminal(client, request_id)

    assert status["status"] == "completed"
    assert status["stage"] == "completed"
    assert status["result"]["status"] == "completed"
    assert status["result"]["answer"] == "Bạn vui lòng bổ sung loại phương tiện."
    assert status["result"]["meta"]["clarification_fallback"] is True


def test_worker_preserves_actionable_runtime_clarification(tmp_path):
    runtime = RecordingRuntime(
        result={
            "ok": True,
            "status": "needs_clarification",
            "answer": "Bạn vượt quá tốc độ bao nhiêu km/h?",
            "clarification": {
                "clarification_id": "3dc24924-b8dd-4b16-bdf1-21bd74559153",
                "question": "Bạn vượt quá tốc độ bao nhiêu km/h?",
                "slot": "speed_excess_kmh",
                "choices": [],
            },
            "citations": [],
            "source_verdict": "clarification_required",
        }
    )
    with _client(_config(tmp_path, clarification_enabled=False), runtime) as client:
        csrf = _create_session(client)
        request_id = _ask(client, csrf, key="usable-clarification-payload")
        deadline = time.monotonic() + 3
        status = {}
        while time.monotonic() < deadline:
            status = client.get(f"/v1/requests/{request_id}", headers={"host": API_HOST}).json()
            if status.get("status") == "clarification_pending":
                break
            time.sleep(0.01)

    assert status["status"] == "clarification_pending"
    assert status["stage"] == "needs_clarification"
    assert status["result"]["clarification"]["slot"] == "speed_excess_kmh"


def test_polling_exposes_progress_stage_and_safe_queue_snapshot(tmp_path):
    runtime = RecordingRuntime(delay_seconds=0.2)
    with _client(_config(tmp_path), runtime) as client:
        csrf = _create_session(client)
        request_id = _ask(client, csrf, key="progress-snapshot")
        first = client.get(f"/v1/requests/{request_id}", headers={"host": API_HOST})
        assert first.status_code == 200
        body = first.json()
        assert body["status"] in {"accepted", "processing", "completed"}
        assert body["stage"] in {
            "queued",
            "retrieving",
            "generating",
            "verifying_answer",
            "completed",
        }
        assert set(body["queue"]) == {"position", "estimated_wait_seconds"}
        assert body["result"] == {} or body["status"] == "completed"
        assert "What is the rule?" not in first.text


def test_worker_maps_provider_failure_and_timeout_to_terminal_states(tmp_path):
    failed_runtime = RecordingRuntime(
        result={"ok": False, "error": {"class": "provider_error"}},
    )
    with _client(_config(tmp_path / "failure"), failed_runtime) as client:
        csrf = _create_session(client)
        failed_id = _ask(client, csrf, key="failure")
        failed = _wait_for_terminal(client, failed_id)
    assert failed["status"] == "failed"
    assert failed["stage"] == "failed"

    slow_runtime = RecordingRuntime(delay_seconds=0.2)
    with _client(
        _config(tmp_path / "timeout", request_timeout_seconds=0.05),
        slow_runtime,
    ) as client:
        csrf = _create_session(client)
        timeout_id = _ask(client, csrf, key="timeout")
        timed_out = _wait_for_terminal(client, timeout_id)
    assert timed_out["status"] in {"failed", "expired"}
    assert timed_out["stage"] in {"failed", "expired"}


def test_timed_out_runtime_call_does_not_stall_the_next_queue_item(tmp_path):
    class FirstCallHangsRuntime(RecordingRuntime):
        def answer(self, payload):
            self.calls += 1
            if self.calls == 1:
                time.sleep(0.4)
            return dict(self.result)

    runtime = FirstCallHangsRuntime()
    with _client(
        _config(tmp_path / "timeout-recovery", request_timeout_seconds=0.05),
        runtime,
    ) as client:
        csrf = _create_session(client)
        first_id = _ask(client, csrf, key="timeout-first")
        first = _wait_for_terminal(client, first_id)
        second_id = _ask(client, csrf, key="timeout-second")
        second = _wait_for_terminal(client, second_id)

    assert first["status"] == "expired"
    assert second["status"] == "completed"


def test_unexpected_item_failure_does_not_kill_queue_worker(tmp_path):
    class FirstCallMalformedRuntime(RecordingRuntime):
        def answer(self, payload):
            self.calls += 1
            if self.calls == 1:
                return []
            return dict(self.result)

    runtime = FirstCallMalformedRuntime()
    with _client(_config(tmp_path / "worker-recovery"), runtime) as client:
        csrf = _create_session(client)
        first_id = _ask(client, csrf, key="malformed-first")
        first = _wait_for_terminal(client, first_id)
        second_id = _ask(client, csrf, key="malformed-second")
        second = _wait_for_terminal(client, second_id)
        health = client.get("/health/ready", headers={"host": API_HOST}).json()

    assert first["status"] == "failed"
    assert second["status"] == "completed"
    assert health["workers"]["ready"] is True


def test_session_revocation_cancels_worker_result(tmp_path):
    runtime = RecordingRuntime(delay_seconds=0.2)
    with _client(_config(tmp_path), runtime) as client:
        csrf = _create_session(client)
        request_id = _ask(client, csrf, key="cancel")
        response = client.delete(
            "/v1/session",
            headers={
                "host": API_HOST,
                "origin": f"https://{PUBLIC_HOST}",
                "X-CSRF-Token": csrf,
            },
        )
        assert response.status_code == 204
        deadline = time.monotonic() + 1
        while time.monotonic() < deadline:
            stored = client.app.state.production.store.get_request_status(request_id)
            if stored and stored["status"] == "cancelled":
                break
            time.sleep(0.01)

    assert stored["status"] == "cancelled"
    assert stored["stage"] == "cancelled"
    assert stored["result"] == {}


def test_provider_budget_blocks_call_after_application_restart(tmp_path):
    config = _config(tmp_path, provider_daily_request_budget=1)
    first_runtime = RecordingRuntime()
    with _client(config, first_runtime) as client:
        csrf = _create_session(client)
        first_id = _ask(client, csrf, key="first")
        assert _wait_for_terminal(client, first_id)["status"] == "completed"
    assert first_runtime.calls == 1

    restarted_runtime = RecordingRuntime()
    with _client(config, restarted_runtime) as client:
        csrf = _create_session(client)
        blocked_id = _ask(client, csrf, key="blocked")
        blocked = _wait_for_terminal(client, blocked_id)

    assert blocked["status"] == "failed"
    assert blocked["stage"] == "failed"
    assert restarted_runtime.calls == 0


def test_provider_semaphore_never_exceeds_configured_concurrency(tmp_path):
    runtime = RecordingRuntime(delay_seconds=0.1)
    config = _config(tmp_path, gemini_concurrency=2)
    with _client(config, runtime) as client:
        csrf = _create_session(client)
        request_ids = [_ask(client, csrf, key=f"concurrency-{index}") for index in range(6)]
        statuses = [_wait_for_terminal(client, request_id) for request_id in request_ids]

    assert all(item["status"] == "completed" for item in statuses)
    assert runtime.calls == 6
    assert runtime.max_active <= 2


def test_sse_stream_has_a_bounded_lifetime(tmp_path):
    runtime = RecordingRuntime(delay_seconds=5)
    with _client(
        _config(tmp_path, request_timeout_seconds=10, sse_max_seconds=0.1),
        runtime,
    ) as client:
        csrf = _create_session(client)
        request_id = _ask(client, csrf, key="bounded-sse")
        started = time.monotonic()
        with client.stream(
            "GET",
            f"/v1/requests/{request_id}/events",
            headers={"host": API_HOST},
        ) as response:
            assert response.status_code == 200
            body = b"".join(response.iter_bytes())
        elapsed = time.monotonic() - started

    assert elapsed < 1
    assert len(body) <= 4096


def test_sse_emits_status_snapshot_and_terminal_result(tmp_path):
    runtime = RecordingRuntime(delay_seconds=0.05)
    with _client(_config(tmp_path, sse_max_seconds=2), runtime) as client:
        csrf = _create_session(client)
        request_id = _ask(client, csrf, key="sse-status-snapshot")
        with client.stream(
            "GET",
            f"/v1/requests/{request_id}/events",
            headers={"host": API_HOST},
        ) as response:
            assert response.status_code == 200
            body = b"".join(response.iter_bytes())

    payloads = _sse_status_payloads(body)
    assert payloads
    assert payloads[0]["request_id"] == request_id
    assert payloads[0]["stage"] in {"queued", "retrieving", "generating", "verifying_answer", "completed"}
    assert payloads[-1]["status"] == "completed"
    assert payloads[-1]["stage"] == "completed"
    assert payloads[-1]["result"]["ok"] is True
    assert "What is the rule?" not in body.decode("utf-8")
