from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
import time
from urllib.parse import parse_qs

import httpx
from fastapi.testclient import TestClient

from traffic_rag.api import create_fastapi_app
from traffic_rag.auth.security import SessionSigner, TurnstileVerifier
from traffic_rag.config import (
    AppMode,
    DemoIdentityMode,
    HistoryBackend,
    ProductionConfig,
)
from traffic_rag.runtime import create_runtime
from traffic_rag.runtime.gemini import (
    GeminiRuntime,
    GeminiRuntimeConfig,
    MockGeminiProvider,
)
from traffic_rag.security import ContentCipher
from traffic_rag.storage.sqlite import SQLiteStore, StorageError


PUBLIC_HOST = "demo.example.test"
API_HOST = "demo-api.example.test"
OPS_HOST = "demo-ops.example.test"
SESSION_SECRET = "test-session-secret-must-be-at-least-32-chars"
IDENTITY_SECRET = "test-identity-secret-must-be-at-least-32-chars"


def _config(tmp_path: Path, **overrides) -> ProductionConfig:
    corpus = tmp_path / "corpus"
    corpus.mkdir(exist_ok=True)
    (corpus / "corpus_v1_chunks.jsonl").write_text(
        '{"chunk_id":"c1","doc_id":"d1","title":"T","text":"traffic law"}\n',
        encoding="utf-8",
    )
    (corpus / "corpus-manifest.json").write_text(
        '{"schema_version":"corpus-v1","required_files":["corpus_v1_chunks.jsonl"]}\n',
        encoding="utf-8",
    )
    values = {
        "app_mode": AppMode.DEMO_IP,
        "history_backend": HistoryBackend.SQLITE_DEMO,
        "demo_identity_mode": DemoIdentityMode.IP_PLUS_COOKIE,
        "public_host": PUBLIC_HOST,
        "api_host": API_HOST,
        "ops_host": OPS_HOST,
        "allowed_origin": f"https://{PUBLIC_HOST}",
        "corpus_dir": corpus,
        "sqlite_path": tmp_path / "runtime.sqlite3",
        "demo_history_path": tmp_path / "demo-history.sqlite3",
        "dry_run_auth": False,
        "bind_port": 8010,
        "process_supervisor": "supervisor_demo_entrypoint",
        "per_project_rpm": 45,
        "access_jwks_url": "https://team.cloudflareaccess.com/cdn-cgi/access/certs",
        "memory_compaction_enabled": False,
        "memory_context_enabled": False,
        "memory_rebuild_enabled": False,
        "clarification_enabled": False,
    }
    values.update(overrides)
    return ProductionConfig(**values).validate()


def _runtime(config: ProductionConfig):
    return create_runtime(
        config,
        gemini=GeminiRuntime(
            GeminiRuntimeConfig(provider="mock", api_keys=("mock-key",)),
            provider=MockGeminiProvider(
                responses=[{"answer": "Demo answer.", "citations": ["c1"]}]
            ),
        ),
    )


def _turnstile(*, success: bool = True, calls: list[httpx.Request] | None = None):
    def handler(request: httpx.Request) -> httpx.Response:
        if calls is not None:
            calls.append(request)
        if not success:
            return httpx.Response(
                200,
                json={"success": False, "error-codes": ["invalid-input-response"]},
            )
        return httpx.Response(
            200,
            json={
                "success": True,
                "action": "chat_session",
                "hostname": PUBLIC_HOST,
                "challenge_ts": datetime.now(timezone.utc).isoformat(),
            },
        )

    return TurnstileVerifier(
        secret="turnstile-secret",
        transport=httpx.MockTransport(handler),
    )


def _client(
    tmp_path: Path,
    *,
    config: ProductionConfig | None = None,
    store: SQLiteStore | None = None,
    turnstile: TurnstileVerifier | None = None,
):
    config = config or _config(tmp_path)
    store = store or SQLiteStore(config.sqlite_path)
    app = create_fastapi_app(
        config,
        store=store,
        runtime=_runtime(config),
        session_secret=SESSION_SECRET,
        demo_identity_secret=IDENTITY_SECRET,
        turnstile=turnstile or _turnstile(),
        content_cipher=ContentCipher(key=b"k" * 32, key_version=1),
    )
    return (
        TestClient(
            app,
            base_url=f"https://{API_HOST}",
            client=("127.0.0.1", 50000),
        ),
        store,
    )


def _session(client: TestClient, *, token: str = "valid-token"):
    return client.post(
        "/v1/session",
        headers={
            "host": API_HOST,
            "origin": f"https://{PUBLIC_HOST}",
            "cf-connecting-ip": "203.0.113.9",
        },
        json={"turnstile_token": token, "action": "chat_session"},
    )


def _demo_headers(*, csrf: str | None = None, ip: str = "203.0.113.9") -> dict[str, str]:
    headers = {
        "host": API_HOST,
        "origin": f"https://{PUBLIC_HOST}",
        "cf-connecting-ip": ip,
    }
    if csrf is not None:
        headers["x-csrf-token"] = csrf
    return headers


def _wait_completed(client: TestClient, request_id: str, *, ip: str = "203.0.113.9") -> dict:
    deadline = time.time() + 3
    result: dict = {}
    while time.time() < deadline:
        response = client.get(
            f"/v1/requests/{request_id}",
            headers={"host": API_HOST, "cf-connecting-ip": ip},
        )
        assert response.status_code == 200
        result = response.json()
        if result.get("status") in {"completed", "failed", "refused", "rejected"}:
            return result
        time.sleep(0.01)
    raise AssertionError(f"request did not complete: {result}")


def test_demo_session_binds_hashed_identity_and_omits_remoteip(tmp_path: Path) -> None:
    calls: list[httpx.Request] = []
    client, store = _client(tmp_path, turnstile=_turnstile(calls=calls))

    with client:
        response = _session(client)
        session_cookie = response.cookies.get("__Host-traffic_rag_session")
        device_cookie = response.cookies.get("__Host-traffic_rag_demo_device")

    assert response.status_code == 200
    assert session_cookie
    assert device_cookie
    assert response.json().keys() == {"csrf_token", "expires_at"}
    session_hash = SessionSigner(SESSION_SECRET).verify(session_cookie)
    stored = store.get_session(session_hash)
    assert stored is not None
    assert len(stored["owner_hash"]) == 64
    assert len(stored["abuse_key"]) == 64
    assert "203.0.113.9" not in str(stored)
    assert len(calls) == 1
    form = parse_qs(calls[0].content.decode())
    assert "remoteip" not in form


def test_demo_session_rejects_missing_trusted_ip_before_siteverify(tmp_path: Path) -> None:
    calls: list[httpx.Request] = []
    client, _store = _client(tmp_path, turnstile=_turnstile(calls=calls))

    with client:
        response = client.post(
            "/v1/session",
            headers={"host": API_HOST, "origin": f"https://{PUBLIC_HOST}"},
            json={"turnstile_token": "valid-token", "action": "chat_session"},
        )

    assert response.status_code == 403
    assert calls == []
    assert "__Host-traffic_rag_session" not in response.cookies
    assert "__Host-traffic_rag_demo_device" not in response.cookies


def test_demo_session_rate_limit_runs_before_siteverify(tmp_path: Path) -> None:
    calls: list[httpx.Request] = []
    config = _config(tmp_path, demo_session_attempts_per_5m=2)
    client, _store = _client(
        tmp_path,
        config=config,
        turnstile=_turnstile(calls=calls),
    )

    with client:
        first = _session(client)
        second = _session(client)
        third = _session(client)

    assert first.status_code == 200
    assert second.status_code == 200
    assert third.status_code == 429
    assert int(third.headers["retry-after"]) > 0
    assert len(calls) == 2


def test_turnstile_failure_issues_no_demo_cookies(tmp_path: Path) -> None:
    client, _store = _client(tmp_path, turnstile=_turnstile(success=False))

    with client:
        response = _session(client)

    assert response.status_code == 403
    assert "__Host-traffic_rag_session" not in response.cookies
    assert "__Host-traffic_rag_demo_device" not in response.cookies


class BrokenQuotaStore(SQLiteStore):
    def consume_quota_layers(self, **kwargs):
        raise StorageError("unavailable")


def test_quota_storage_failure_fails_closed_before_siteverify(tmp_path: Path) -> None:
    calls: list[httpx.Request] = []
    config = _config(tmp_path)
    client, _store = _client(
        tmp_path,
        config=config,
        store=BrokenQuotaStore(config.sqlite_path),
        turnstile=_turnstile(calls=calls),
    )

    with client:
        response = _session(client)

    assert response.status_code == 503
    assert response.headers["retry-after"] == "5"
    assert calls == []


def test_demo_ask_and_encrypted_history_work_without_authorization(tmp_path: Path) -> None:
    client, _store = _client(tmp_path)
    with client:
        session = _session(client)
        csrf = session.json()["csrf_token"]
        asked = client.post(
            "/v1/ask",
            headers=_demo_headers(csrf=csrf),
            json={"idempotency_key": "demo-ask-1", "message": "xin chào"},
        )
        assert asked.status_code == 202
        completed = _wait_completed(client, asked.json()["request_id"])
        conversations = client.get(
            "/v1/conversations",
            headers={"host": API_HOST, "cf-connecting-ip": "203.0.113.9"},
        )
        messages = client.get(
            f"/v1/conversations/{asked.json()['conversation_id']}/messages",
            headers={"host": API_HOST, "cf-connecting-ip": "203.0.113.9"},
        )

    assert completed["status"] == "completed"
    assert conversations.status_code == 200
    assert conversations.json()["conversations"][0]["title"] == "xin chào"
    assert messages.status_code == 200
    message_rows = messages.json()["messages"]
    assert [row["role"] for row in message_rows] == ["user", "assistant"]
    assert message_rows[0]["content"] == "xin chào"
    assert message_rows[1]["content"]
    database_bytes = (tmp_path / "demo-history.sqlite3").read_bytes()
    assert "xin chào".encode("utf-8") not in database_bytes
    assert message_rows[1]["content"].encode("utf-8") not in database_bytes


def test_demo_ask_requires_csrf_and_session_identity_binding(tmp_path: Path) -> None:
    client, _store = _client(tmp_path)
    with client:
        session = _session(client)
        csrf = session.json()["csrf_token"]
        missing_csrf = client.post(
            "/v1/ask",
            headers=_demo_headers(),
            json={"idempotency_key": "missing-csrf", "message": "hello"},
        )
        changed_ip = client.post(
            "/v1/ask",
            headers=_demo_headers(csrf=csrf, ip="198.51.100.7"),
            json={"idempotency_key": "changed-ip", "message": "hello"},
        )

    assert missing_csrf.status_code == 403
    assert changed_ip.status_code == 401


def test_demo_owner_rate_limit_has_retry_after(tmp_path: Path) -> None:
    config = _config(
        tmp_path,
        demo_owner_rpm=1,
        demo_network_rpm=3,
        per_project_rpm=10,
        global_rpm=20,
    )
    client, _store = _client(tmp_path, config=config)
    with client:
        csrf = _session(client).json()["csrf_token"]
        first = client.post(
            "/v1/ask",
            headers=_demo_headers(csrf=csrf),
            json={"idempotency_key": "rate-1", "message": "first"},
        )
        second = client.post(
            "/v1/ask",
            headers=_demo_headers(csrf=csrf),
            json={"idempotency_key": "rate-2", "message": "second"},
        )

    assert first.status_code == 202
    assert second.status_code == 429
    assert int(second.headers["retry-after"]) > 0


def test_demo_clear_all_revokes_session_and_device_identity(tmp_path: Path) -> None:
    client, store = _client(tmp_path)
    with client:
        csrf = _session(client).json()["csrf_token"]
        asked = client.post(
            "/v1/ask",
            headers=_demo_headers(csrf=csrf),
            json={"idempotency_key": "clear-1", "message": "private"},
        )
        assert asked.status_code == 202
        _wait_completed(client, asked.json()["request_id"])
        session_cookie = client.cookies.get("__Host-traffic_rag_session")
        cleared = client.delete(
            "/v1/conversations",
            headers=_demo_headers(csrf=csrf),
        )
        listed = client.get(
            "/v1/conversations",
            headers={"host": API_HOST, "cf-connecting-ip": "203.0.113.9"},
        )

    assert cleared.status_code == 204
    assert listed.status_code == 401
    assert "__Host-traffic_rag_session" not in client.cookies
    assert "__Host-traffic_rag_demo_device" not in client.cookies
    session_hash = SessionSigner(SESSION_SECRET).verify(session_cookie)
    assert store.get_session(session_hash)["revoked_at"] is not None


def test_demo_history_mutation_requires_csrf_and_reads_are_limited(tmp_path: Path) -> None:
    config = _config(
        tmp_path,
        demo_history_read_rpm=1,
        demo_network_history_read_rpm=2,
    )
    client, _store = _client(tmp_path, config=config)
    with client:
        csrf = _session(client).json()["csrf_token"]
        asked = client.post(
            "/v1/ask",
            headers=_demo_headers(csrf=csrf),
            json={"idempotency_key": "history-guard", "message": "xin chào"},
        )
        assert asked.status_code == 202
        first_list = client.get(
            "/v1/conversations",
            headers={"host": API_HOST, "cf-connecting-ip": "203.0.113.9"},
        )
        second_list = client.get(
            "/v1/conversations",
            headers={"host": API_HOST, "cf-connecting-ip": "203.0.113.9"},
        )
        missing_csrf = client.patch(
            f"/v1/conversations/{asked.json()['conversation_id']}",
            headers=_demo_headers(),
            json={"title": "renamed"},
        )

    assert first_list.status_code == 200
    assert second_list.status_code == 429
    assert int(second_list.headers["retry-after"]) > 0
    assert missing_csrf.status_code == 403


def test_demo_sse_network_and_global_concurrency_fail_closed(tmp_path: Path) -> None:
    config = _config(
        tmp_path,
        demo_network_sse_concurrency=1,
        global_sse_concurrency=2,
    )
    client, store = _client(tmp_path, config=config)
    with client:
        csrf = _session(client).json()["csrf_token"]
        asked = client.post(
            "/v1/ask",
            headers=_demo_headers(csrf=csrf),
            json={"idempotency_key": "sse-guard", "message": "xin chào"},
        )
        assert asked.status_code == 202
        session_cookie = client.cookies.get("__Host-traffic_rag_session")
        session_hash = SessionSigner(SESSION_SECRET).verify(session_cookie)
        abuse_key = str(store.get_session(session_hash)["abuse_key"])
        client.app.state.production.sse_network_connections[abuse_key] = 1
        network_limited = client.get(
            f"/v1/requests/{asked.json()['request_id']}/events",
            headers={"host": API_HOST, "cf-connecting-ip": "203.0.113.9"},
        )
        client.app.state.production.sse_network_connections.clear()
        client.app.state.production.sse_global_connections = 2
        global_limited = client.get(
            f"/v1/requests/{asked.json()['request_id']}/events",
            headers={"host": API_HOST, "cf-connecting-ip": "203.0.113.9"},
        )

    assert network_limited.status_code == 429
    assert global_limited.status_code == 429


def test_demo_feedback_accepts_message_scope_without_login(tmp_path: Path) -> None:
    client, _store = _client(tmp_path)
    with client:
        csrf = _session(client).json()["csrf_token"]
        asked = client.post(
            "/v1/ask",
            headers=_demo_headers(csrf=csrf),
            json={"idempotency_key": "feedback-demo", "message": "xin chào"},
        )
        completed = _wait_completed(client, asked.json()["request_id"])
        feedback = client.post(
            "/v1/feedback",
            headers=_demo_headers(csrf=csrf),
            json={
                "message_id": completed["result"]["assistant_message_id"],
                "rating": "like",
                "categories": ["helpful"],
            },
        )

    assert feedback.status_code == 204
