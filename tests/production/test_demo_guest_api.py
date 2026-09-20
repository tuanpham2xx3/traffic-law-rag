import time
import uuid

from fastapi.testclient import TestClient

from traffic_rag.api import create_fastapi_app
from traffic_rag.auth.security import DemoIdentityResolver
from traffic_rag.config import API_HOST, PUBLIC_HOST, ProductionConfig
from traffic_rag.repositories.demo_history import DemoGuestHistoryRepository
from traffic_rag.runtime import create_runtime
from traffic_rag.runtime.gemini import GeminiRuntime, GeminiRuntimeConfig, MockGeminiProvider
from traffic_rag.security.content_encryption import ContentCipher


def _demo_client(tmp_path):
    corpus = tmp_path / "corpus"
    corpus.mkdir()
    (corpus / "corpus_v1_chunks.jsonl").write_text(
        '{"chunk_id":"c1","doc_id":"d1","title":"T","text":"mũ bảo hiểm xe máy"}\n',
        encoding="utf-8",
    )
    (corpus / "corpus-manifest.json").write_text(
        '{"schema_version":"corpus-v1","required_files":["corpus_v1_chunks.jsonl"]}\n',
        encoding="utf-8",
    )
    config = ProductionConfig(
        app_mode="demo_ip",
        history_backend="sqlite_demo",
        history_enabled=True,
        corpus_dir=corpus,
        sqlite_path=tmp_path / "runtime.sqlite3",
        demo_history_path=tmp_path / "demo-history.sqlite3",
        dry_run_auth=True,
    ).validate()
    cipher = ContentCipher(key=b"d" * 32, key_version=1)
    history = DemoGuestHistoryRepository(config.demo_history_path, cipher)
    runtime = create_runtime(
        config,
        gemini=GeminiRuntime(
            GeminiRuntimeConfig(provider="mock", api_keys=("mock-key",)),
            provider=MockGeminiProvider(responses=[{"answer": "Đội mũ bảo hiểm.", "citations": ["c1"]}]),
        ),
    )
    app = create_fastapi_app(
        config,
        runtime=runtime,
        migrate=True,
        session_secret="test-session-secret-must-be-at-least-32-chars",
        content_cipher=cipher,
        demo_identity=DemoIdentityResolver("demo-identity-secret-with-at-least-32-characters"),
        demo_history=history,
    )
    return TestClient(app, base_url=f"https://{API_HOST}", client=("127.0.0.1", 50000))


def _headers(csrf=None, tab_id=None):
    headers = {"host": API_HOST, "origin": f"https://{PUBLIC_HOST}"}
    if csrf:
        headers["x-csrf-token"] = csrf
    if tab_id:
        headers["x-tab-id"] = tab_id
    return headers


def test_demo_guest_cors_allows_tab_header(tmp_path):
    with _demo_client(tmp_path) as client:
        response = client.options(
            "/v1/conversations",
            headers={
                "host": API_HOST,
                "origin": f"https://{PUBLIC_HOST}",
                "access-control-request-method": "GET",
                "access-control-request-headers": "x-tab-id",
            },
        )
        assert response.status_code == 200
        assert "x-tab-id" in response.headers["access-control-allow-headers"].casefold()


def test_demo_guest_chat_persists_and_is_isolated_by_tab(tmp_path):
    tab_id = str(uuid.uuid4())
    other_tab = str(uuid.uuid4())
    conversation_id = str(uuid.uuid4())
    with _demo_client(tmp_path) as client:
        session = client.post(
            "/v1/session", headers=_headers(), json={"action": "chat_session"}
        )
        assert session.status_code == 200
        assert "__Host-traffic_rag_device=" in session.headers.get("set-cookie", "")
        csrf = session.json()["csrf_token"]

        accepted = client.post(
            "/v1/ask",
            headers=_headers(csrf, tab_id),
            json={
                "conversation_id": conversation_id,
                "tab_id": tab_id,
                "idempotency_key": str(uuid.uuid4()),
                "message": "Mũ bảo hiểm xe máy?",
            },
        )
        assert accepted.status_code == 202
        assert accepted.json()["conversation_id"] == conversation_id

        request_id = accepted.json()["request_id"]
        for _ in range(100):
            status = client.get(f"/v1/requests/{request_id}", headers={"host": API_HOST})
            if status.json().get("status") in {"completed", "refused", "failed"}:
                break
            time.sleep(0.01)
        assert status.json()["status"] == "completed"

        messages = client.get(
            f"/v1/conversations/{conversation_id}/messages",
            headers={"host": API_HOST, "x-tab-id": tab_id},
        )
        assert messages.status_code == 200
        assert [row["role"] for row in messages.json()["messages"]] == ["user", "assistant"]
        assert messages.json()["messages"][1]["source_verdict"] == "passed"

        hidden = client.get(
            f"/v1/conversations/{conversation_id}/messages",
            headers={"host": API_HOST, "x-tab-id": other_tab},
        )
        assert hidden.status_code == 404
