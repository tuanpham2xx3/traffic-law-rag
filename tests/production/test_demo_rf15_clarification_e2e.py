from __future__ import annotations

import asyncio
import json
import sqlite3
import time
import uuid
from pathlib import Path
from typing import Any

from fastapi.testclient import TestClient

from traffic_rag.api import create_fastapi_app
from traffic_rag.auth.security import SessionSigner
from traffic_rag.query_understanding.rf15_continuation import storage_slots
from traffic_rag.repositories.demo_clarification import DemoClarificationRepository
from traffic_rag.security import ContentCipher
from traffic_rag.storage.sqlite import SQLiteStore

from tests.production.test_demo_session import (
    API_HOST,
    IDENTITY_SECRET,
    PUBLIC_HOST,
    SESSION_SECRET,
    _config,
    _turnstile,
)


OWNER_IP = "203.0.113.9"
OTHER_IP = "198.51.100.7"
PENDING_CASE_ID = "vehicle_motorcycle"
PENDING_ISSUE_ID = "issue_speeding"


class PartialClarificationRuntime:
    """Deterministic runtime seam for the API's durable RF15 continuation."""

    ready = True
    corpus_fingerprint = "rf15-demo-clarification-test"

    def __init__(self) -> None:
        self.calls: list[dict[str, Any]] = []

    def warm(self) -> None:
        self.ready = True

    def answer(self, payload: dict[str, Any]) -> dict[str, Any]:
        captured = json.loads(
            json.dumps(
                {
                    key: value
                    for key, value in payload.items()
                    if key != "_rf15_decision_context"
                }
            )
        )
        rollout = payload.get("_rf15_decision_context")
        if rollout is not None:
            captured["_rf15_decision_context"] = rollout.to_safe_dict()
        self.calls.append(captured)
        resume = dict(payload.get("_rf15_resume") or {})
        if resume:
            return {
                "ok": True,
                "status": "completed",
                "answer": "Pending speeding leaf resolved.",
                "citations": [],
                "source_verdict": "passed",
                "meta": {
                    "rf15_mi": {
                        "executed_leaves": [
                            {
                                "case_id": resume.get("case_id"),
                                "issue_id": resume.get("issue_id"),
                            }
                        ]
                    }
                },
            }
        return {
            "ok": True,
            "status": "needs_clarification",
            "answer": "The verified sibling leaf remains unchanged.",
            "citations": [],
            "source_verdict": "passed",
            "meta": {
                "rf15_mi": {
                    "leaf_provenance": [
                        {
                            "case_id": PENDING_CASE_ID,
                            "issue_id": "issue_red_light",
                            "status": "verified",
                        },
                        {
                            "case_id": PENDING_CASE_ID,
                            "issue_id": PENDING_ISSUE_ID,
                            "status": "clarify",
                        },
                    ],
                    "pending_clarification": {
                        "case_id": PENDING_CASE_ID,
                        "issue_id": PENDING_ISSUE_ID,
                        "clarification_key": "rf15.speeding.speed_excess_kmh",
                        "missing_slots": ["speed_excess_kmh"],
                    },
                }
            },
        }


def _app(tmp_path: Path, runtime: PartialClarificationRuntime):
    config = _config(tmp_path, clarification_enabled=True)
    app = create_fastapi_app(
        config,
        store=SQLiteStore(config.sqlite_path),
        runtime=runtime,
        session_secret=SESSION_SECRET,
        demo_identity_secret=IDENTITY_SECRET,
        turnstile=_turnstile(),
        content_cipher=ContentCipher(key=b"k" * 32, key_version=1),
    )
    return app, config


def _client(app) -> TestClient:
    return TestClient(
        app,
        base_url=f"https://{API_HOST}",
        client=("127.0.0.1", 50000),
    )


def _headers(*, csrf: str | None = None, ip: str = OWNER_IP) -> dict[str, str]:
    headers = {
        "host": API_HOST,
        "origin": f"https://{PUBLIC_HOST}",
        "cf-connecting-ip": ip,
    }
    if csrf is not None:
        headers["x-csrf-token"] = csrf
    return headers


def _start_session(client: TestClient, *, ip: str = OWNER_IP) -> str:
    response = client.post(
        "/v1/session",
        headers=_headers(ip=ip),
        json={"turnstile_token": "valid-token", "action": "chat_session"},
    )
    assert response.status_code == 200
    return str(response.json()["csrf_token"])


def _wait_request(
    client: TestClient,
    request_id: str,
    *,
    expected: str,
    ip: str = OWNER_IP,
) -> dict[str, Any]:
    deadline = time.time() + 10
    last: dict[str, Any] = {}
    while time.time() < deadline:
        response = client.get(
            f"/v1/requests/{request_id}",
            headers={"host": API_HOST, "cf-connecting-ip": ip},
        )
        assert response.status_code == 200
        last = response.json()
        if last.get("status") == expected:
            return last
        time.sleep(0.01)
    worker_errors = [
        repr(task.exception())
        for task in client.app.state.production.worker_tasks
        if task.done() and not task.cancelled()
    ]
    worker_stacks = [
        [(frame.f_code.co_name, frame.f_lineno) for frame in task.get_stack()]
        for task in client.app.state.production.worker_tasks
        if not task.done()
    ]
    raise AssertionError(
        f"request did not reach {expected}: {last}; "
        f"workers={worker_errors}; stacks={worker_stacks}"
    )


def _record_row(path: Path, clarification_id: str) -> sqlite3.Row:
    with sqlite3.connect(path) as connection:
        connection.row_factory = sqlite3.Row
        row = connection.execute(
            """
            SELECT clarification_id, status, missing_slots_json, current_slot,
                   round_count, final_request_id
              FROM demo_pending_clarifications
             WHERE clarification_id = ?
            """,
            (clarification_id,),
        ).fetchone()
    assert row is not None
    return row


def test_rf15_partial_clarification_survives_restart_and_resumes_only_pending_leaf(
    tmp_path: Path,
) -> None:
    first_runtime = PartialClarificationRuntime()
    first_app, config = _app(tmp_path, first_runtime)

    with _client(first_app) as first_client:
        csrf = _start_session(first_client)
        initial = first_client.post(
            "/v1/ask",
            headers=_headers(csrf=csrf),
            json={
                "idempotency_key": "rf15-partial-before-restart",
                "message": "reviewed multi issue case requiring one material slot",
            },
        )
        assert initial.status_code == 202
        conversation_id = str(initial.json()["conversation_id"])
        pending_snapshot = _wait_request(
            first_client,
            str(initial.json()["request_id"]),
            expected="clarification_pending",
        )
        clarification_id = str(
            pending_snapshot["result"]["clarification"]["clarification_id"]
        )
        clarification = pending_snapshot["result"]["clarification"]
        assert clarification["case_id"] == PENDING_CASE_ID
        assert clarification["issue_id"] == PENDING_ISSUE_ID
        assert len(first_runtime.calls) == 1

        device_cookie = first_client.cookies.get(config.demo_device_cookie_name)
        assert device_cookie

        # A different IP/device gets a different owner HMAC and cannot attach a
        # reply to the existing conversation or clarification.
        first_client.cookies.clear()
        other_csrf = _start_session(first_client, ip=OTHER_IP)
        isolated = first_client.post(
            "/v1/ask",
            headers=_headers(csrf=other_csrf, ip=OTHER_IP),
            json={
                "conversation_id": conversation_id,
                "idempotency_key": "rf15-cross-owner-denied",
                "message": "25 km/h",
                "clarification_id": clarification_id,
            },
        )
        assert isolated.status_code == 404
        assert len(first_runtime.calls) == 1

    pending_row = _record_row(config.demo_history_path, clarification_id)
    assert pending_row["status"] == "pending"
    assert json.loads(pending_row["missing_slots_json"]) == ["speed_excess_kmh"]
    assert pending_row["current_slot"] == "speed_excess_kmh"
    assert pending_row["round_count"] == 1

    second_runtime = PartialClarificationRuntime()
    second_app, _ = _app(tmp_path, second_runtime)
    with _client(second_app) as second_client:
        second_client.cookies.set(config.demo_device_cookie_name, device_cookie)
        csrf = _start_session(second_client)
        resumed = second_client.post(
            "/v1/ask",
            headers=_headers(csrf=csrf),
            json={
                "conversation_id": conversation_id,
                "idempotency_key": "rf15-resume-after-restart",
                "message": "toi vuot 25 km/h",
                "clarification_id": clarification_id,
            },
        )
        assert resumed.status_code == 202
        resumed_request_id = str(resumed.json()["request_id"])
        completed = _wait_request(
            second_client,
            resumed_request_id,
            expected="completed",
        )

    assert completed["result"]["answer"] == "Pending speeding leaf resolved."
    assert len(second_runtime.calls) == 1
    assert second_runtime.calls[0]["_rf15_resume"] == {
        "case_id": PENDING_CASE_ID,
        "issue_id": PENDING_ISSUE_ID,
    }
    completed_row = _record_row(config.demo_history_path, clarification_id)
    assert completed_row["status"] == "completed"
    assert json.loads(completed_row["missing_slots_json"]) == []
    assert completed_row["current_slot"] is None
    assert completed_row["round_count"] == 2
    assert completed_row["final_request_id"] == resumed_request_id


def test_rf15_demo_clarification_cancels_after_three_unresolved_rounds(
    tmp_path: Path,
) -> None:
    runtime = PartialClarificationRuntime()
    app, config = _app(tmp_path, runtime)

    with _client(app) as client:
        csrf = _start_session(client)
        initial = client.post(
            "/v1/ask",
            headers=_headers(csrf=csrf),
            json={
                "idempotency_key": "rf15-max-round-initial",
                "message": "reviewed multi issue case requiring one material slot",
            },
        )
        pending = _wait_request(
            client,
            str(initial.json()["request_id"]),
            expected="clarification_pending",
        )
        conversation_id = str(initial.json()["conversation_id"])
        clarification_id = str(
            pending["result"]["clarification"]["clarification_id"]
        )
        observed_rounds: list[int] = []
        for index in range(2):
            reply = client.post(
                "/v1/ask",
                headers=_headers(csrf=csrf),
                json={
                    "conversation_id": conversation_id,
                    "idempotency_key": f"rf15-max-round-{index}",
                    "message": "toi khong ro",
                    "clarification_id": clarification_id,
                },
            )
            assert reply.status_code == 200
            assert reply.json()["status"] == "needs_clarification"
            observed_rounds.append(int(reply.json()["clarification"]["round"]))
        final_reply = client.post(
            "/v1/ask",
            headers=_headers(csrf=csrf),
            json={
                "conversation_id": conversation_id,
                "idempotency_key": "rf15-max-round-2",
                "message": "toi van khong ro",
                "clarification_id": clarification_id,
            },
        )
        assert final_reply.status_code == 200
        assert final_reply.json()["status"] == "clarification_cancelled"

    assert observed_rounds == [2, 3]
    assert len(runtime.calls) == 1
    row = _record_row(config.demo_history_path, clarification_id)
    assert row["status"] == "cancelled"
    assert row["round_count"] == 3


def test_rf15_demo_cancel_after_supersede_closes_only_active_record(
    tmp_path: Path,
) -> None:
    runtime = PartialClarificationRuntime()
    app, config = _app(tmp_path, runtime)

    with _client(app) as client:
        csrf = _start_session(client)
        initial = client.post(
            "/v1/ask",
            headers=_headers(csrf=csrf),
            json={
                "idempotency_key": "rf15-supersede-initial",
                "message": "reviewed multi issue case requiring one material slot",
            },
        )
        pending = _wait_request(
            client,
            str(initial.json()["request_id"]),
            expected="clarification_pending",
        )
        conversation_id = str(initial.json()["conversation_id"])
        first_id = str(pending["result"]["clarification"]["clarification_id"])

        session_cookie = client.cookies.get(config.session_cookie_name)
        assert session_cookie
        session_hash = SessionSigner(SESSION_SECRET).verify(session_cookie)
        session = app.state.production.store.get_session(session_hash)
        assert session is not None
        owner_hash = str(session["owner_hash"])
        repository = app.state.production.clarification_repository
        assert isinstance(repository, DemoClarificationRepository)
        cipher = app.state.production.content_cipher
        assert isinstance(cipher, ContentCipher)

        replacement_id = str(uuid.uuid4())
        replacement_slots = storage_slots(
            original_message="replacement pending leaf",
            pending={
                "case_id": PENDING_CASE_ID,
                "issue_id": "issue_speeding_replacement",
                "clarification_key": "rf15.speeding.speed_excess_kmh",
                "missing_slots": ["speed_excess_kmh"],
            },
        )
        replacement_ciphertext = cipher.encrypt(
            json.dumps(replacement_slots, ensure_ascii=False, sort_keys=True),
            aad=(
                f"{owner_hash}:{conversation_id}:{replacement_id}:"
                "clarification_slots"
            ),
        )
        replacement = asyncio.run(
            repository.create_pending(
                clarification_id=replacement_id,
                user_id=owner_hash,
                conversation_id=conversation_id,
                original_message_id=str(uuid.uuid4()),
                intent="rf15_leaf_v1",
                intent_catalog_version="rf15-mi-v2",
                collected_slots_ciphertext=replacement_ciphertext,
                collected_slots_key_version=cipher.key_version,
                missing_slots=("speed_excess_kmh",),
                current_slot="speed_excess_kmh",
                round_count=1,
                expires_in_seconds=config.clarification_ttl_seconds,
            )
        )
        assert replacement.clarification_id == replacement_id

        cancelled = client.post(
            "/v1/ask",
            headers=_headers(csrf=csrf),
            json={
                "conversation_id": conversation_id,
                "idempotency_key": "rf15-cancel-replacement",
                "message": "huy",
                "clarification_id": replacement_id,
                "clarification_action": "cancel",
            },
        )
        assert cancelled.status_code == 200
        assert cancelled.json()["status"] == "clarification_cancelled"

    assert _record_row(config.demo_history_path, first_id)["status"] == "superseded"
    replacement_row = _record_row(config.demo_history_path, replacement_id)
    assert replacement_row["status"] == "cancelled"
    assert replacement_row["final_request_id"] is None
    assert len(runtime.calls) == 1
