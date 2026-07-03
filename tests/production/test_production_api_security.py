from pathlib import Path

from fastapi.testclient import TestClient

from traffic_rag.runtime.gemini import GeminiRuntime, MockGeminiProvider, config_from_env
from traffic_rag.api.app import create_app
from traffic_rag.auth.security import AccessVerifier, TurnstileVerifier, make_test_access_assertion
from traffic_rag.config import API_HOST, OPS_HOST, PUBLIC_HOST, ProductionConfig
from traffic_rag.runtime import ProductionRuntime
from traffic_rag.storage.sqlite import SQLiteStore


class FakeRetriever:
    def retrieve(self, query: str, *, request_id: str | None = None) -> dict:
        return {"retrieved_chunk_ids": ["chunk-1"], "retriever_variant": "bm25_safe_router", "latency_ms": 1.0}


def _client(tmp_path: Path) -> TestClient:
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
    app = create_app(
        config=config,
        store=SQLiteStore(config.sqlite_path),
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
    return TestClient(app, base_url=f"https://{API_HOST}")


def test_api_rejects_unknown_host_and_public_v1_access(tmp_path: Path) -> None:
    with _client(tmp_path) as client:
        assert client.get("/health/live", headers={"host": "evil.example"}).status_code == 404
        assert client.post("/v1/session", headers={"host": PUBLIC_HOST}).status_code == 404


def test_session_csrf_and_idempotent_chat_admission(tmp_path: Path) -> None:
    with _client(tmp_path) as client:
        session_response = client.post(
            "/v1/session",
            headers={"host": API_HOST, "origin": f"https://{PUBLIC_HOST}"},
            json={"turnstile_token": "test-pass", "action": "chat_session"},
        )
        assert session_response.status_code == 200
        csrf = session_response.json()["csrf_token"]

        forbidden = client.post(
            "/v1/ask",
            headers={"host": API_HOST, "origin": f"https://{PUBLIC_HOST}", "x-csrf-token": "wrong"},
            json={"conversation_id": "c", "idempotency_key": "same", "message": "hello", "context": []},
        )
        assert forbidden.status_code == 403

        first = client.post(
            "/v1/ask",
            headers={"host": API_HOST, "origin": f"https://{PUBLIC_HOST}", "x-csrf-token": csrf},
            json={"conversation_id": "c", "idempotency_key": "same", "message": "hello", "context": []},
        )
        second = client.post(
            "/v1/ask",
            headers={"host": API_HOST, "origin": f"https://{PUBLIC_HOST}", "x-csrf-token": csrf},
            json={"conversation_id": "c", "idempotency_key": "same", "message": "hello again", "context": []},
        )

        assert first.status_code == 202
        assert second.status_code == 202
        assert first.json()["request_id"] == second.json()["request_id"]


def test_cors_preflight_allows_conversation_rename_patch(tmp_path: Path) -> None:
    with _client(tmp_path) as client:
        response = client.options(
            "/v1/conversations/conversation-1",
            headers={
                "host": API_HOST,
                "origin": f"https://{PUBLIC_HOST}",
                "access-control-request-method": "PATCH",
                "access-control-request-headers": "authorization,x-csrf-token,content-type",
            },
        )

        assert response.status_code == 200
        assert "PATCH" in response.headers["access-control-allow-methods"]
        assert response.headers["access-control-allow-origin"] == f"https://{PUBLIC_HOST}"
        allowed_headers = response.headers["access-control-allow-headers"].lower()
        assert "authorization" in allowed_headers
        assert "x-csrf-token" in allowed_headers
        assert "content-type" in allowed_headers


def test_ops_health_requires_access_assertion(tmp_path: Path) -> None:
    with _client(tmp_path) as client:
        denied = client.get("/ops/health", headers={"host": OPS_HOST})
        assertion = make_test_access_assertion(
            email="owner@example.com",
            audience="aud",
            issuer="iss",
            secret="access-secret",
        )
        allowed = client.get("/ops/health", headers={"host": OPS_HOST, "cf-access-jwt-assertion": assertion})

        assert denied.status_code == 403
        assert allowed.status_code == 200
        assert allowed.json()["principal"]["role"] == "owner"
        assert "email" not in allowed.json()["principal"]


def test_every_ops_route_denies_anonymous_requests(tmp_path: Path) -> None:
    with _client(tmp_path) as client:
        ops_routes = [
            (route.path, sorted((getattr(route, "methods", set()) or set()) - {"HEAD", "OPTIONS"}))
            for route in client.app.routes
            if route.path.startswith("/ops/")
        ]

        assert ops_routes
        for path, methods in ops_routes:
            method = methods[0]
            url = (
                path.replace("{user_id}", "user-test")
                .replace("{promotion_id}", "promo-test")
            )
            response = client.request(method, url, headers={"host": OPS_HOST}, json={})
            assert response.status_code == 403, path
            assert response.json() == {"detail": "forbidden"}
