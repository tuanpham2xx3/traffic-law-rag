import pytest
from fastapi.testclient import TestClient

from traffic_rag.auth.security import AccessVerifier, AuthError, TurnstileVerifier
from traffic_rag.runtime.gemini import GeminiRuntime, GeminiRuntimeConfig, MockGeminiProvider
from traffic_rag.api import create_fastapi_app
from traffic_rag.config import API_HOST, OPS_HOST, PUBLIC_HOST, ProductionConfig
from traffic_rag.runtime import create_runtime


def _client(tmp_path):
    corpus = tmp_path / "corpus"
    corpus.mkdir()
    (corpus / "corpus_v1_chunks.jsonl").write_text(
        '{"chunk_id":"c1","doc_id":"d1","title":"T","text":"mu bao hiem xe may"}\n',
        encoding="utf-8",
    )
    (corpus / "corpus-manifest.json").write_text(
        '{"schema_version":"corpus-v1","required_files":["corpus_v1_chunks.jsonl"]}\n',
        encoding="utf-8",
    )
    config = ProductionConfig(corpus_dir=corpus, sqlite_path=tmp_path / "runtime.sqlite3", dry_run_auth=True)
    runtime = create_runtime(
        config,
        gemini=GeminiRuntime(
            GeminiRuntimeConfig(provider="mock", api_keys=("mock-key",)),
            provider=MockGeminiProvider(responses=[{"answer": "Doi mu bao hiem.", "citations": ["c1"]}]),
        ),
    )
    app = create_fastapi_app(
        config,
        runtime=runtime,
        migrate=True,
        session_secret="test-session-secret-must-be-at-least-32-chars",
        turnstile=TurnstileVerifier(test_mode=True),
    )
    return TestClient(app, base_url=f"https://{API_HOST}")


def test_api_health_and_session_chat_flow(tmp_path):
    with _client(tmp_path) as client:
        health = client.get("/health/live", headers={"host": API_HOST})
        assert health.json() == {"ok": True}
        assert health.headers["x-content-type-options"] == "nosniff"
        session = client.post(
            "/v1/session",
            headers={"host": API_HOST, "origin": f"https://{PUBLIC_HOST}"},
            json={"turnstile_token": "test-pass", "action": "chat_session"},
        )
        assert session.status_code == 200
        csrf = session.json()["csrf_token"]
        answer = client.post(
            "/v1/ask",
            headers={"host": API_HOST, "origin": f"https://{PUBLIC_HOST}", "X-CSRF-Token": csrf},
            json={"query": "mu bao hiem xe may", "context": [], "request_id": "req-1"},
        )

    assert answer.status_code == 202
    assert "event_url" in answer.json()
    assert "mu bao hiem xe may" not in str(answer.json())


def test_api_rejects_ops_on_public_hosts_and_unknown_hosts(tmp_path):
    with _client(tmp_path) as client:
        assert client.get("/ops/health", headers={"host": PUBLIC_HOST}).status_code == 404
        assert client.get("/ops/health", headers={"host": OPS_HOST}).status_code == 403
        assert client.get("/health/live", headers={"host": "evil.example"}).status_code == 404


def test_api_rejects_chat_without_session(tmp_path):
    with _client(tmp_path) as client:
        response = client.post(
            "/v1/ask",
            headers={"host": API_HOST, "origin": f"https://{PUBLIC_HOST}", "X-CSRF-Token": "missing"},
            json={"query": "hello", "context": []},
        )

    assert response.status_code == 401


def test_factory_has_unique_routes_and_disables_legacy_chat_in_production(tmp_path):
    config = ProductionConfig(
        sqlite_path=tmp_path / "runtime.sqlite3",
        dry_run_auth=False,
        access_jwks_url="https://team.cloudflareaccess.com/cdn-cgi/access/certs",
    )
    app = create_fastapi_app(
        config,
        runtime=None,
        session_secret="test-session-secret-must-be-at-least-32-chars",
        turnstile=TurnstileVerifier(secret="turnstile-test-secret"),
        access=AccessVerifier(owner_email="owner@example.com"),
    )
    route_pairs = [
        (method, route.path)
        for route in app.routes
        for method in getattr(route, "methods", ())
    ]

    assert len(route_pairs) == len(set(route_pairs))
    assert ("POST", "/api/chat") not in route_pairs
    assert ("GET", "/api/chat/stream") not in route_pairs
    assert not {"/docs", "/redoc", "/openapi.json"} & {route.path for route in app.routes}


def test_factory_rejects_missing_session_secret(tmp_path):
    config = ProductionConfig(
        sqlite_path=tmp_path / "runtime.sqlite3",
        dry_run_auth=False,
        access_jwks_url="https://team.cloudflareaccess.com/cdn-cgi/access/certs",
    )

    with pytest.raises(AuthError, match="session signing secret"):
        create_fastapi_app(config, turnstile=TurnstileVerifier(secret="turnstile-test-secret"))


def test_factory_rejects_test_auth_adapters_in_production(tmp_path):
    config = ProductionConfig(
        sqlite_path=tmp_path / "runtime.sqlite3",
        dry_run_auth=False,
        access_jwks_url="https://team.cloudflareaccess.com/cdn-cgi/access/certs",
    )

    with pytest.raises(AuthError, match="test Turnstile"):
        create_fastapi_app(
            config,
            session_secret="test-session-secret-must-be-at-least-32-chars",
            turnstile=TurnstileVerifier(test_mode=True),
        )
    with pytest.raises(AuthError, match="test Access"):
        create_fastapi_app(
            config,
            session_secret="test-session-secret-must-be-at-least-32-chars",
            turnstile=TurnstileVerifier(secret="turnstile-test-secret"),
            access=AccessVerifier(
                owner_email="owner@example.com",
                audience="aud",
                issuer="iss",
                test_secret="forbidden-test-secret",
            ),
        )


def test_factory_does_not_allow_migrations_to_be_bypassed(tmp_path):
    config = ProductionConfig(sqlite_path=tmp_path / "runtime.sqlite3")

    with pytest.raises(ValueError, match="migrate=False"):
        create_fastapi_app(
            config,
            migrate=False,
            session_secret="test-session-secret-must-be-at-least-32-chars",
        )
