from __future__ import annotations

import sqlite3
import time
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from traffic_rag.api import create_fastapi_app
from traffic_rag.api.app import _terminal_assistant_text
from traffic_rag.auth.security import AccessVerifier, AuthError, DemoIdentityResolver
from traffic_rag.config import API_HOST, PUBLIC_HOST, ConfigError, ProductionConfig, load_production_config
from traffic_rag.repositories.demo_history import DemoGuestHistoryRepository
from traffic_rag.runtime import create_runtime
from traffic_rag.runtime.gemini import GeminiRuntime, GeminiRuntimeConfig, MockGeminiProvider
from traffic_rag.security.content_encryption import ContentCipher


def _repository(tmp_path) -> DemoGuestHistoryRepository:
    return DemoGuestHistoryRepository(
        tmp_path / "demo-history.sqlite3",
        ContentCipher(key=b"k" * 32, key_version=1),
    )


def test_demo_identity_is_stable_and_only_trusts_forwarded_ip_from_loopback() -> None:
    resolver = DemoIdentityResolver("s" * 32)
    token = resolver.new_device_token()

    proxied = resolver.resolve(
        peer_host="127.0.0.1",
        headers={"CF-Connecting-IP": "203.0.113.8"},
        device_token=token,
    )
    direct = resolver.resolve(
        peer_host="198.51.100.4",
        headers={"CF-Connecting-IP": "203.0.113.8"},
        device_token=token,
    )

    assert proxied.owner_hash != direct.owner_hash
    assert proxied.device_token == token
    assert proxied.device_token_issued is False
    assert resolver.resolve(
        peer_host="127.0.0.1",
        headers={"cf-connecting-ip": "203.0.113.8"},
        device_token=token,
    ).owner_hash == proxied.owner_hash


def test_demo_identity_rejects_weak_secrets_and_invalid_tokens() -> None:
    with pytest.raises(AuthError):
        DemoIdentityResolver("short")
    resolver = DemoIdentityResolver("s" * 32)
    with pytest.raises(AuthError):
        resolver.resolve(peer_host="127.0.0.1", headers={}, device_token="invalid")


def test_demo_config_enables_sqlite_history_without_cloudflare_access() -> None:
    config = load_production_config(
        {
            "TRAFFIC_RAG_ENV": "production",
            "TRAFFIC_RAG_APP_MODE": "demo_ip",
            "TRAFFIC_RAG_HISTORY_BACKEND": "sqlite_demo",
            "TRAFFIC_RAG_DEMO_IDENTITY_SECRET": "s" * 32,
        }
    )

    assert config.app_mode == "demo_ip"
    assert config.history_backend == "sqlite_demo"
    assert config.history_enabled is True
    assert config.dry_run_auth is True
    config.validate()


def test_demo_config_rejects_missing_identity_secret() -> None:
    with pytest.raises(ConfigError):
        load_production_config(
            {
                "TRAFFIC_RAG_APP_MODE": "demo_ip",
                "TRAFFIC_RAG_HISTORY_BACKEND": "sqlite_demo",
            }
        )


def test_guest_history_round_trip_is_scope_isolated_and_encrypted(tmp_path) -> None:
    repository = _repository(tmp_path)
    conversation_id = str(uuid4())
    request_id = str(uuid4())
    repository.begin_user_message(
        owner_hash="a" * 64,
        tab_hash="b" * 64,
        conversation_id=conversation_id,
        message_id=str(uuid4()),
        request_id=request_id,
        content="bốc đầu xe máy phạt mấy",
        title="Bốc đầu xe máy",
        ttl_seconds=3600,
        now=100.0,
    )
    repository.append_assistant_message(
        owner_hash="a" * 64,
        tab_hash="b" * 64,
        conversation_id=conversation_id,
        content="Câu trả lời có căn cứ.",
        ttl_seconds=3600,
        request_id=request_id,
        model_id="test-model",
        source_verdict="verified",
        citation_ids=["LAW::chunk"],
        now=101.0,
    )

    conversation = repository.get_conversation(
        owner_hash="a" * 64,
        tab_hash="b" * 64,
        conversation_id=conversation_id,
        now=102.0,
    )
    assert conversation is not None
    assert [message["role"] for message in conversation["messages"]] == ["user", "assistant"]
    assert conversation["messages"][1]["citation_ids"] == ["LAW::chunk"]
    assert repository.get_conversation(
        owner_hash="a" * 64,
        tab_hash="c" * 64,
        conversation_id=conversation_id,
        now=102.0,
    ) is None

    with sqlite3.connect(repository.path) as connection:
        raw = " ".join(str(value) for row in connection.execute("SELECT * FROM demo_messages") for value in row)
    assert "bốc đầu" not in raw
    assert "Câu trả lời" not in raw


def test_guest_history_cleanup_removes_expired_rows(tmp_path) -> None:
    repository = _repository(tmp_path)
    repository.begin_user_message(
        owner_hash="a" * 64,
        tab_hash="b" * 64,
        conversation_id=str(uuid4()),
        message_id=str(uuid4()),
        request_id=str(uuid4()),
        content="temporary",
        title=None,
        ttl_seconds=60,
        now=100.0,
    )

    deleted = repository.cleanup_expired(now=161.0)

    assert deleted["messages"] == 1
    assert deleted["conversations"] == 1


def test_terminal_assistant_text_persists_refusal_message_shown_by_frontend() -> None:
    result = {
        "ok": False,
        "status": "refused",
        "answer": "",
        "outcome": {"user_message": "MÃ¬nh chÆ°a xÃ¡c minh Ä‘á»§ cÄƒn cá»© phÃ¡p lÃ½."},
        "error": {"user_message": "fallback"},
    }

    assert _terminal_assistant_text(result) == "MÃ¬nh chÆ°a xÃ¡c minh Ä‘á»§ cÄƒn cá»© phÃ¡p lÃ½."


def test_terminal_assistant_text_persists_failed_error_message() -> None:
    result = {"ok": False, "status": "failed", "answer": "", "error": {"message": "Thá»­ láº¡i sau."}}

    assert _terminal_assistant_text(result) == "Thá»­ láº¡i sau."


def test_demo_api_persists_and_restores_guest_conversation(tmp_path) -> None:
    corpus = tmp_path / "corpus"
    corpus.mkdir()
    (corpus / "corpus_v1_chunks.jsonl").write_text(
        '{"chunk_id":"c1","doc_id":"d1","title":"T","text":"boc dau xe may"}\n',
        encoding="utf-8",
    )
    (corpus / "corpus-manifest.json").write_text(
        '{"schema_version":"corpus-v1","required_files":["corpus_v1_chunks.jsonl"]}\n',
        encoding="utf-8",
    )
    config = ProductionConfig(
        app_mode="demo_ip",
        history_backend="sqlite_demo",
        corpus_dir=corpus,
        sqlite_path=tmp_path / "runtime.sqlite3",
        demo_history_path=tmp_path / "demo-history.sqlite3",
        dry_run_auth=True,
    )
    runtime = create_runtime(
        config,
        gemini=GeminiRuntime(
            GeminiRuntimeConfig(provider="mock", api_keys=("mock-key",)),
            provider=MockGeminiProvider(responses=[{"answer": "Mức phạt thử nghiệm.", "citations": ["c1"]}]),
        ),
    )
    cipher = ContentCipher(key=b"k" * 32, key_version=1)
    demo_history = DemoGuestHistoryRepository(config.demo_history_path, cipher)
    app = create_fastapi_app(
        config,
        runtime=runtime,
        session_secret="test-session-secret-must-be-at-least-32-chars",
        access=AccessVerifier(owner_email="owner@example.com"),
        content_cipher=cipher,
        demo_identity=DemoIdentityResolver("s" * 32),
        demo_history=demo_history,
    )
    tab_id = str(uuid4())
    headers = {"host": API_HOST, "origin": f"https://{PUBLIC_HOST}", "x-tab-id": tab_id}

    with TestClient(app, base_url=f"https://{API_HOST}", client=("127.0.0.1", 50000)) as client:
        session = client.post("/v1/session", headers=headers, json={"action": "chat_session"})
        assert session.status_code == 200
        csrf = session.json()["csrf_token"]
        asked = client.post(
            "/v1/ask",
            headers={**headers, "x-csrf-token": csrf},
            json={"message": "bốc đầu xe máy phạt mấy", "idempotency_key": str(uuid4())},
        )
        assert asked.status_code == 202
        request_id = asked.json()["request_id"]
        conversation_id = asked.json()["conversation_id"]
        for _ in range(100):
            status = client.get(f"/v1/requests/{request_id}", headers={"host": API_HOST})
            if status.json().get("status") in {"completed", "refused", "failed"}:
                break
            time.sleep(0.01)
        assert status.json()["status"] == "completed"

        conversations = client.get("/v1/conversations", headers={"host": API_HOST, "x-tab-id": tab_id})
        messages = client.get(
            f"/v1/conversations/{conversation_id}/messages",
            headers={"host": API_HOST, "x-tab-id": tab_id},
        )

    assert conversations.status_code == 200
    assert conversations.json()["conversations"][0]["conversation_id"] == conversation_id
    assert [message["role"] for message in messages.json()["messages"]] == ["user", "assistant"]


def test_demo_api_persists_refusal_assistant_for_reload(tmp_path) -> None:
    class RefusalRuntime:
        ready = True

        def warm(self):
            return None

        def health(self):
            return {"ready": True}

        def answer(self, payload):
            return {
                "ok": False,
                "status": "refused",
                "answer": "",
                "citations": [],
                "source_verdict": "insufficient",
                "outcome": {"user_message": "MÃ¬nh chÆ°a xÃ¡c minh Ä‘á»§ cÄƒn cá»© phÃ¡p lÃ½."},
                "error": {"class": "source_verification_failed"},
            }

    config = ProductionConfig(
        app_mode="demo_ip",
        history_backend="sqlite_demo",
        sqlite_path=tmp_path / "runtime.sqlite3",
        demo_history_path=tmp_path / "demo-history.sqlite3",
        dry_run_auth=True,
    )
    cipher = ContentCipher(key=b"k" * 32, key_version=1)
    app = create_fastapi_app(
        config,
        runtime=RefusalRuntime(),
        session_secret="test-session-secret-must-be-at-least-32-chars",
        access=AccessVerifier(owner_email="owner@example.com"),
        content_cipher=cipher,
        demo_identity=DemoIdentityResolver("s" * 32),
        demo_history=DemoGuestHistoryRepository(config.demo_history_path, cipher),
    )
    tab_id = str(uuid4())
    headers = {"host": API_HOST, "origin": f"https://{PUBLIC_HOST}", "x-tab-id": tab_id}

    with TestClient(app, base_url=f"https://{API_HOST}", client=("127.0.0.1", 50000)) as client:
        session = client.post("/v1/session", headers=headers, json={"action": "chat_session"})
        asked = client.post(
            "/v1/ask",
            headers={**headers, "x-csrf-token": session.json()["csrf_token"]},
            json={"message": "bá»‘c Ä‘áº§u xe mÃ¡y pháº¡t máº¥y", "idempotency_key": str(uuid4())},
        )
        request_id = asked.json()["request_id"]
        conversation_id = asked.json()["conversation_id"]
        for _ in range(100):
            status = client.get(f"/v1/requests/{request_id}", headers={"host": API_HOST})
            if status.json().get("status") in {"completed", "refused", "failed"}:
                break
            time.sleep(0.01)
        messages = client.get(
            f"/v1/conversations/{conversation_id}/messages",
            headers={"host": API_HOST, "x-tab-id": tab_id},
        )

    assert status.json()["status"] == "refused"
    assert [message["role"] for message in messages.json()["messages"]] == ["user", "assistant"]
    assert messages.json()["messages"][1]["content"] == "MÃ¬nh chÆ°a xÃ¡c minh Ä‘á»§ cÄƒn cá»© phÃ¡p lÃ½."
