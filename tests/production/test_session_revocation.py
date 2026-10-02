from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from traffic_rag.api.app import create_app
from traffic_rag.auth.security import AccessVerifier
from traffic_rag.config import API_HOST, PUBLIC_HOST, ProductionConfig
from traffic_rag.runtime import ProductionRuntime
from traffic_rag.runtime.gemini import GeminiRuntime, MockGeminiProvider, config_from_env
from traffic_rag.storage.sqlite import SQLiteStore


COOKIE_NAME = "__Host-traffic_rag_session"
ORIGIN = f"https://{PUBLIC_HOST}"
SESSION_SECRET = "x" * 40


class FakeRetriever:
    def retrieve(self, query: str, *, request_id: str | None = None) -> dict:
        return {
            "retrieved_chunk_ids": ["chunk-1"],
            "retriever_variant": "bm25_safe_router",
            "latency_ms": 1.0,
        }


def _app(tmp_path: Path):
    config = ProductionConfig(
        sqlite_path=tmp_path / "runtime.sqlite3",
        corpus_dir=tmp_path / "corpus",
        frontend_dist=tmp_path / "dist",
    )
    runtime = ProductionRuntime(
        config=config,
        retriever=FakeRetriever(),
        gemini=GeminiRuntime(
            config=config_from_env({"GEMINI_PROVIDER": "mock", "GEMINI_API_KEYS": "mock"}),
            provider=MockGeminiProvider([{"answer": "ok", "citations": ["chunk-1"]}]),
        ),
        corpus_manifest={"schema_version": "corpus-v1", "required_files": []},
    )
    return create_app(
        config=config,
        store=SQLiteStore(config.sqlite_path),
        runtime=runtime,
        access=AccessVerifier(
            owner_email="owner@example.com",
            audience="aud",
            issuer="iss",
            test_secret="access-secret",
        ),
        session_secret=SESSION_SECRET,
    )


def _new_session(client: TestClient) -> tuple[str, str]:
    response = client.post(
        "/v1/session",
        headers={"host": API_HOST, "origin": ORIGIN},
        json={"action": "chat_session"},
    )
    assert response.status_code == 200
    return response.cookies[COOKIE_NAME], response.json()["csrf_token"]


def _headers(cookie: str, csrf: str | None = None, *, origin: str = ORIGIN) -> dict[str, str]:
    headers = {
        "host": API_HOST,
        "origin": origin,
        "cookie": f"{COOKIE_NAME}={cookie}",
    }
    if csrf is not None:
        headers["x-csrf-token"] = csrf
    return headers


def _ask(client: TestClient, cookie: str, csrf: str, *, key: str) -> str:
    response = client.post(
        "/v1/ask",
        headers=_headers(cookie, csrf),
        json={
            "conversation_id": "conversation",
            "idempotency_key": key,
            # Greeting requests complete synchronously without entering the
            # queue.  A legal query is required to verify queued cancellation.
            "message": "Quy định đăng ký xe như thế nào?",
            "context": [],
        },
    )
    assert response.status_code == 202
    return response.json()["request_id"]


def test_delete_session_requires_origin_cookie_and_csrf(tmp_path: Path) -> None:
    with TestClient(_app(tmp_path), base_url=f"https://{API_HOST}") as client:
        cookie, csrf = _new_session(client)

        missing_cookie = client.delete(
            "/v1/session",
            headers={
                "host": API_HOST,
                "origin": ORIGIN,
                "x-csrf-token": csrf,
                "cookie": "",
            },
        )
        tampered = client.delete(
            "/v1/session",
            headers=_headers(cookie + "tampered", csrf),
        )
        wrong_origin = client.delete(
            "/v1/session",
            headers=_headers(cookie, csrf, origin="https://evil.example"),
        )
        missing_csrf = client.delete("/v1/session", headers=_headers(cookie))
        wrong_csrf = client.delete("/v1/session", headers=_headers(cookie, "wrong"))

        assert missing_cookie.status_code == 401
        assert tampered.status_code == 401
        assert wrong_origin.status_code == 403
        assert missing_csrf.status_code == 403
        assert wrong_csrf.status_code == 403


def test_delete_is_idempotent_clears_cookie_and_cancels_queued_work(tmp_path: Path) -> None:
    app = _app(tmp_path)

    async def keep_queue_paused() -> None:
        app.state.production.store.expire_inflight_requests()

    app.state.production.start_workers = keep_queue_paused
    with TestClient(app, base_url=f"https://{API_HOST}") as client:
        cookie, csrf = _new_session(client)
        request_id = _ask(client, cookie, csrf, key="queued-before-revoke")

        first = client.delete("/v1/session", headers=_headers(cookie, csrf))
        replay = client.delete("/v1/session", headers=_headers(cookie, csrf))

        assert first.status_code == replay.status_code == 204
        set_cookie = first.headers["set-cookie"].lower()
        assert set_cookie.startswith(COOKIE_NAME.lower() + "=")
        assert "max-age=0" in set_cookie
        assert "path=/" in set_cookie
        assert "secure" in set_cookie
        assert "httponly" in set_cookie
        assert "samesite=lax" in set_cookie
        assert "domain=" not in set_cookie
        status = client.app.state.production.store.get_request_status(request_id)
        assert status is not None
        assert status["status"] == "cancelled"
        assert client.app.state.production.queue.depth == 0


def test_revocation_blocks_next_ask_and_survives_restart(tmp_path: Path) -> None:
    with TestClient(_app(tmp_path), base_url=f"https://{API_HOST}") as client:
        cookie, csrf = _new_session(client)
        assert client.delete("/v1/session", headers=_headers(cookie, csrf)).status_code == 204
        denied = client.post(
            "/v1/ask",
            headers=_headers(cookie, csrf),
            json={"idempotency_key": "after-revoke", "message": "hello", "context": []},
        )
        assert denied.status_code == 401

    with TestClient(_app(tmp_path), base_url=f"https://{API_HOST}") as restarted:
        denied = restarted.post(
            "/v1/ask",
            headers=_headers(cookie, csrf),
            json={"idempotency_key": "after-restart", "message": "hello", "context": []},
        )
        assert denied.status_code == 401


def test_cross_session_poll_and_sse_are_indistinguishable_from_missing(tmp_path: Path) -> None:
    with TestClient(_app(tmp_path), base_url=f"https://{API_HOST}") as client:
        cookie_a, csrf_a = _new_session(client)
        request_id = _ask(client, cookie_a, csrf_a, key="owned-by-a")
        cookie_b, _ = _new_session(client)

        for suffix in ("", "/events"):
            foreign = client.get(
                f"/v1/requests/{request_id}{suffix}",
                headers=_headers(cookie_b),
            )
            missing = client.get(
                f"/v1/requests/00000000-0000-4000-8000-000000000000{suffix}",
                headers=_headers(cookie_b),
            )
            assert foreign.status_code == missing.status_code == 404
            assert foreign.json() == missing.json() == {"detail": "not found"}


@pytest.mark.parametrize(
    "candidate",
    [
        "not-a-uuid",
        "00000000000040008000000000000000",
        "00000000-0000-4000-8000-00000000000A",
    ],
)
def test_malformed_and_noncanonical_request_ids_return_generic_404(
    tmp_path: Path, candidate: str
) -> None:
    with TestClient(_app(tmp_path), base_url=f"https://{API_HOST}") as client:
        cookie, _ = _new_session(client)
        for suffix in ("", "/events"):
            response = client.get(
                f"/v1/requests/{candidate}{suffix}",
                headers=_headers(cookie),
            )
            assert response.status_code == 404
            assert response.json() == {"detail": "not found"}


def test_safe_trace_id_cannot_be_used_as_request_id(tmp_path: Path) -> None:
    safe_trace_id = "11111111-1111-4111-8111-111111111111"
    with TestClient(_app(tmp_path), base_url=f"https://{API_HOST}") as client:
        cookie, csrf = _new_session(client)
        request_id = _ask(client, cookie, csrf, key="safe-trace")
        store = client.app.state.production.store
        owned = store.get_request_status(request_id)
        assert owned is not None
        store.set_request_status(
            request_id=request_id,
            session_hash=owned["session_hash"],
            status=owned["status"],
            safe_trace_id=safe_trace_id,
        )

        response = client.get(
            f"/v1/requests/{safe_trace_id}",
            headers=_headers(cookie),
        )
        assert response.status_code == 404
        assert response.json() == {"detail": "not found"}


def test_sensitive_routes_set_no_store_on_success_and_errors(tmp_path: Path) -> None:
    with TestClient(_app(tmp_path), base_url=f"https://{API_HOST}") as client:
        bad_session = client.post(
            "/v1/session",
            headers={"host": API_HOST, "origin": ORIGIN},
            json={"action": "wrong"},
        )
        cookie, csrf = _new_session(client)
        session = client.post(
            "/v1/session",
            headers={"host": API_HOST, "origin": ORIGIN},
            json={"action": "chat_session"},
        )
        request_id = _ask(client, cookie, csrf, key="no-store")
        status = client.get(f"/v1/requests/{request_id}", headers=_headers(cookie))
        events = client.get(f"/v1/requests/{request_id}/events", headers=_headers(cookie))
        missing_status = client.get("/v1/requests/not-a-uuid", headers=_headers(cookie))
        missing_events = client.get("/v1/requests/not-a-uuid/events", headers=_headers(cookie))
        deleted = client.delete("/v1/session", headers=_headers(cookie, csrf))
        delete_error = client.delete(
            "/v1/session",
            headers={"host": API_HOST, "origin": ORIGIN, "cookie": ""},
        )
        oversized = client.post(
            "/v1/session",
            headers={
                "host": API_HOST,
                "origin": ORIGIN,
                "content-length": str(client.app.state.production.config.max_body_bytes + 1),
            },
            content=b"{}",
        )

        for response in (
            bad_session,
            session,
            status,
            events,
            missing_status,
            missing_events,
            deleted,
            delete_error,
            oversized,
        ):
            assert response.headers.get("cache-control") == "no-store"
