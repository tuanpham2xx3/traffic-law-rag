"""Regression test for SSE clarification_pending result delivery."""

from __future__ import annotations

import json
from pathlib import Path
import uuid

from fastapi.testclient import TestClient

from traffic_rag.api import create_app
from traffic_rag.auth.security import AccessVerifier
from traffic_rag.config import ProductionConfig
from traffic_rag.storage.sqlite import SQLiteStore


class _ReadyStubRuntime:
    ready = True
    corpus_fingerprint = "test-corpus-fp"
    gemini = None

    def warm(self) -> dict[str, object]:
        return {"ready": True}

    def health(self) -> dict[str, object]:
        return {"ready": True}


def test_sse_streams_clarification_payload_for_clarification_pending(tmp_path: Path) -> None:
    config = ProductionConfig(
        app_root=tmp_path,
        corpus_dir=Path("data/laws/runtime/corpus/current"),
        sqlite_path=tmp_path / "runtime.sqlite3",
        sse_poll_interval=0.05,
        sse_max_seconds=2.0,
    )
    store = SQLiteStore(config.sqlite_path)
    app = create_app(
        config=config,
        store=store,
        runtime=_ReadyStubRuntime(),  # type: ignore[arg-type]
        access=AccessVerifier(
            owner_email="owner@example.com",
            audience="aud",
            issuer="iss",
            test_secret="access-secret",
        ),
        session_secret="x" * 40,
    )

    api_headers = {
        "host": "apihoidapgiaothong.pqt69.site",
        "origin": "https://hoidapgiaothong.pqt69.site",
    }

    with TestClient(app, base_url="https://apihoidapgiaothong.pqt69.site") as client:
        session_resp = client.post(
            "/v1/session",
            headers=api_headers,
            json={"action": "chat_session"},
        )
        assert session_resp.status_code == 200
        cookie_value = session_resp.cookies.get(config.session_cookie_name)
        assert cookie_value
        session_hash = app.state.production.session_signer.verify(cookie_value)

        request_id = str(uuid.uuid4())
        clarification_payload = {
            "status": "needs_clarification",
            "answer": "Bạn điều khiển xe máy hay ô tô?",
            "citations": [],
            "clarification": {
                "clarification_id": "clr-sse-1",
                "intent": "rf15_leaf_v1",
                "slot": "vehicle_type",
                "round": 1,
                "question": "Bạn điều khiển xe máy hay ô tô?",
                "choices": [{"value": "motorcycle", "label": "Xe máy"}],
            },
        }
        store.set_request_status(
            request_id=request_id,
            session_hash=session_hash,
            status="clarification_pending",
            result=clarification_payload,
        )

        sse_resp = client.get(
            f"/v1/requests/{request_id}/events",
            headers={"host": "apihoidapgiaothong.pqt69.site"},
        )

    assert sse_resp.status_code == 200
    data_lines = [
        line[len("data: ") :]
        for line in sse_resp.text.splitlines()
        if line.startswith("data: ")
    ]
    assert data_lines, f"Expected SSE data frame, got: {sse_resp.text!r}"
    event_body = json.loads(data_lines[-1])
    assert event_body["status"] == "clarification_pending"
    assert event_body["stage"] == "needs_clarification"
    assert event_body["result"]["clarification"]["question"] == "Bạn điều khiển xe máy hay ô tô?"
    assert event_body["result"]["clarification"]["clarification_id"] == "clr-sse-1"
