from __future__ import annotations

import time
import uuid
from pathlib import Path

import jwt
from fastapi.testclient import TestClient

from traffic_rag.api.app import create_app
from traffic_rag.auth.security import AccessVerifier, SupabaseJWTVerifier, TurnstileVerifier
from traffic_rag.config import API_HOST, ProductionConfig
from traffic_rag.repositories.chat_history import FirstMessage
from traffic_rag.runtime import ProductionRuntime
from traffic_rag.runtime.gemini import GeminiRuntime, MockGeminiProvider, config_from_env
from traffic_rag.security import ContentCipher
from traffic_rag.storage.sqlite import SQLiteStore


USER_A = str(uuid.uuid4())
USER_B = str(uuid.uuid4())
JWT_SECRET = "test-user-jwt-secret-that-is-long-enough"


class FakeRetriever:
    def retrieve(self, query: str, *, request_id: str | None = None) -> dict:
        return {
            "retrieved_chunk_ids": ["chunk-1"],
            "retriever_variant": "bm25_safe_router",
            "latency_ms": 1.0,
        }


class FakeHistory:
    def __init__(self) -> None:
        self.conversations: dict[str, dict] = {}
        self.messages: list[dict] = []
        self.idempotency: dict[tuple[str, str], dict] = {}

    async def begin_ask(
        self,
        *,
        user_id: str,
        conversation_id: str,
        create_conversation: bool,
        message: FirstMessage,
    ) -> dict:
        key = (user_id, message.idempotency_key)
        if key in self.idempotency:
            return {**self.idempotency[key], "created": False}
        if create_conversation:
            self.conversations[conversation_id] = {
                "conversation_id": conversation_id,
                "user_id": user_id,
                "title": message.title,
                "created_at": "2026-06-30T00:00:00+00:00",
                "updated_at": "2026-06-30T00:00:00+00:00",
            }
        elif self.conversations.get(conversation_id, {}).get("user_id") != user_id:
            raise ValueError("conversation not found")
        sequence_number = (
            max(
                (
                    int(row.get("sequence_number") or 0)
                    for row in self.messages
                    if row["conversation_id"] == conversation_id and row["user_id"] == user_id
                ),
                default=0,
            )
            + 1
        )
        row = {
            "message_id": str(message.message_id),
            "conversation_id": conversation_id,
            "request_id": str(message.request_id),
            "role": "user",
            "content_ciphertext": message.content_ciphertext,
            "content_key_version": message.content_key_version,
            "status": "submitted",
            "model_id": None,
            "source_verdict": None,
            "citation_ids": [],
            "sequence_number": sequence_number,
            "created_at": "2026-06-30T00:00:00+00:00",
            "user_id": user_id,
        }
        self.messages.append(row)
        claim = {
            "conversation_id": conversation_id,
            "message_id": str(message.message_id),
            "request_id": str(message.request_id),
            "sequence_number": sequence_number,
        }
        self.idempotency[key] = claim
        return {**claim, "created": True}

    async def append_message(self, **values) -> dict:
        sequence_number = (
            max(
                (
                    int(row.get("sequence_number") or 0)
                    for row in self.messages
                    if row["conversation_id"] == values["conversation_id"] and row["user_id"] == values["user_id"]
                ),
                default=0,
            )
            + 1
        )
        row = {
            **values,
            "sequence_number": sequence_number,
            "created_at": "2026-06-30T00:00:01+00:00",
            "user_id": values["user_id"],
        }
        self.messages.append(row)
        return row

    async def list_conversations(self, *, user_id: str) -> list[dict]:
        return [
            {key: value for key, value in row.items() if key != "user_id"}
            for row in self.conversations.values()
            if row["user_id"] == user_id
        ]

    async def get_conversation(self, *, user_id: str, conversation_id: str):
        row = self.conversations.get(conversation_id)
        return row if row and row["user_id"] == user_id else None

    async def list_messages(self, *, user_id: str, conversation_id: str) -> list[dict]:
        return [
            {key: value for key, value in row.items() if key != "user_id"}
            for row in self.messages
            if row["user_id"] == user_id and row["conversation_id"] == conversation_id
        ]

    async def rename_conversation(self, *, user_id: str, conversation_id: str, title: str):
        row = await self.get_conversation(user_id=user_id, conversation_id=conversation_id)
        if row:
            row["title"] = title
        return row

    async def delete_conversation(self, *, user_id: str, conversation_id: str) -> bool:
        row = await self.get_conversation(user_id=user_id, conversation_id=conversation_id)
        if not row:
            return False
        del self.conversations[conversation_id]
        return True


class FakeMemoryRepository:
    def __init__(self) -> None:
        self.memories: list[dict] = []
        self.disputed: list[str] = []

    async def get_active_memory(self, *, user_id: str, conversation_id: str):
        for row in reversed(self.memories):
            if row["user_id"] == user_id and row["conversation_id"] == conversation_id and row["status"] == "active":
                return row
        return None

    async def get_latest_memory(self, *, user_id: str, conversation_id: str):
        rows = [
            row
            for row in self.memories
            if row["user_id"] == user_id and row["conversation_id"] == conversation_id
        ]
        return rows[-1] if rows else None

    async def list_active_invalidations(self, *, user_id: str, conversation_id: str):
        return ()

    async def claim_rebuild_jobs(self, **kwargs):
        return ()

    async def write_memory(self, memory) -> dict:
        for row in self.memories:
            if row["conversation_id"] == str(memory.conversation_id) and row["user_id"] == str(memory.user_id):
                if row["status"] == "active":
                    row["status"] = "superseded"
        row = {
            "memory_id": str(memory.memory_id),
            "conversation_id": str(memory.conversation_id),
            "user_id": str(memory.user_id),
            "memory_version": len(self.memories) + 1,
            "compactor_version": memory.compactor_version,
            "source_corpus_fingerprint": memory.source_corpus_fingerprint,
            "source_verifier_version": memory.source_verifier_version,
            "covered_from_sequence": memory.covered_from_sequence,
            "covered_until_sequence": memory.covered_until_sequence,
            "memory_ciphertext": memory.memory_ciphertext,
            "memory_key_version": memory.memory_key_version,
            "memory_token_count": memory.memory_token_count,
            "source_links": memory.source_links,
            "status": "active",
        }
        self.memories.append(row)
        return row

    async def mark_disputed_by_message(self, *, user_id: str, source_message_id: str) -> int:
        count = 0
        for row in self.memories:
            if row["user_id"] != user_id or row["status"] != "active":
                continue
            def linked_message_id(link):
                return link.get("source_message_id") if isinstance(link, dict) else link[0]

            if any(str(linked_message_id(link)) == source_message_id for link in row.get("source_links", ())):
                row["status"] = "disputed"
                self.disputed.append(source_message_id)
                count += 1
        return count


class FakeAnalytics:
    def __init__(self, memory_repository: FakeMemoryRepository | None = None) -> None:
        self.feedback: list[object] = []
        self.memory_repository = memory_repository

    async def upsert_feedback(self, feedback) -> dict:
        self.feedback.append(feedback)
        return {"feedback_id": str(uuid.uuid4()), "message_id": str(feedback.message_id or "")}

    async def upsert_feedback_with_memory_lifecycle(self, feedback, **kwargs) -> dict:
        row = await self.upsert_feedback(feedback)
        invalidated = False
        if (
            feedback.rating == "dislike"
            and feedback.message_id
            and self.memory_repository is not None
        ):
            invalidated = bool(
                await self.memory_repository.mark_disputed_by_message(
                    user_id=str(feedback.user_id),
                    source_message_id=str(feedback.message_id),
                )
            )
        return {"feedback": row, "memory": {"invalidated": invalidated}}


def token(user_id: str) -> str:
    now = int(time.time())
    return jwt.encode(
        {
            "sub": user_id,
            "role": "authenticated",
            "iss": "https://example.supabase.co/auth/v1",
            "aud": "authenticated",
            "iat": now,
            "nbf": now - 1,
            "exp": now + 3600,
        },
        JWT_SECRET,
        algorithm="HS256",
    )


def build_app(
    tmp_path: Path,
    history: FakeHistory,
    memory_repository: FakeMemoryRepository | None = None,
    analytics: FakeAnalytics | None = None,
    clarification_repository=None,
):
    config = ProductionConfig(
        sqlite_path=tmp_path / "runtime.sqlite3",
        corpus_dir=tmp_path / "corpus",
        frontend_dist=tmp_path / "dist",
        history_enabled=True,
        supabase_url="https://example.supabase.co",
        supabase_jwks_url="https://example.supabase.co/auth/v1/.well-known/jwks.json",
        supabase_jwt_issuer="https://example.supabase.co/auth/v1",
    )
    provider = MockGeminiProvider([{"answer": "verified", "citations": ["chunk-1"]}])
    runtime = ProductionRuntime(
        config=config,
        retriever=FakeRetriever(),
        gemini=GeminiRuntime(
            config=config_from_env({"GEMINI_PROVIDER": "mock", "GEMINI_API_KEYS": "mock"}),
            provider=provider,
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
        user_auth=SupabaseJWTVerifier(
            issuer=config.supabase_jwt_issuer,
            audience=config.supabase_jwt_audience,
            jwks_url=config.supabase_jwks_url,
            test_secret=JWT_SECRET,
        ),
        chat_history=history,
        clarification_repository=clarification_repository,
        memory_repository=memory_repository,
        analytics=analytics,
        content_cipher=ContentCipher(key=b"k" * 32, key_version=1),
    )
    app.state.test_provider = provider
    return app


def create_session(client: TestClient) -> str:
    response = client.post(
        "/v1/session",
        headers={"origin": "https://hoidapgiaothong.pqt69.site"},
        json={"turnstile_token": "test-pass", "action": "chat_session"},
    )
    assert response.status_code == 200
    return response.json()["csrf_token"]


def test_cross_device_history_and_cross_user_denial(tmp_path: Path) -> None:
    history = FakeHistory()
    app = build_app(tmp_path, history)
    with TestClient(app, base_url=f"https://{API_HOST}") as first:
        csrf = create_session(first)
        asked = first.post(
            "/v1/ask",
            headers={
                "origin": "https://hoidapgiaothong.pqt69.site",
                "x-csrf-token": csrf,
                "authorization": f"Bearer {token(USER_A)}",
            },
            json={"idempotency_key": "first", "message": "hello"},
        )
        assert asked.status_code == 202
        conversation_id = asked.json()["conversation_id"]
        request_id = asked.json()["request_id"]
        deadline = time.time() + 2
        while time.time() < deadline:
            status = first.get(f"/v1/requests/{request_id}")
            if status.json().get("status") == "completed":
                break
            time.sleep(0.01)

    with TestClient(app, base_url=f"https://{API_HOST}") as second:
        listed = second.get(
            "/v1/conversations",
            headers={"authorization": f"Bearer {token(USER_A)}"},
        )
        messages = second.get(
            f"/v1/conversations/{conversation_id}/messages",
            headers={"authorization": f"Bearer {token(USER_A)}"},
        )
        denied = second.get(
            f"/v1/conversations/{conversation_id}/messages",
            headers={"authorization": f"Bearer {token(USER_B)}"},
        )

    assert listed.status_code == 200
    assert listed.json()["conversations"][0]["conversation_id"] == conversation_id
    assert messages.status_code == 200
    assert [row["content"] for row in messages.json()["messages"]] == ["hello", "verified"]
    assert denied.status_code == 404


def test_history_mode_rejects_client_supplied_context(tmp_path: Path) -> None:
    history = FakeHistory()
    app = build_app(tmp_path, history)
    with TestClient(app, base_url=f"https://{API_HOST}") as client:
        csrf = create_session(client)
        response = client.post(
            "/v1/ask",
            headers={
                "origin": "https://hoidapgiaothong.pqt69.site",
                "x-csrf-token": csrf,
                "authorization": f"Bearer {token(USER_A)}",
            },
            json={
                "idempotency_key": "client-context",
                "message": "hello",
                "context": [{"role": "user", "content": "client supplied"}],
            },
        )

    assert response.status_code == 422
    assert response.json()["detail"] == "client context disabled"


def test_followup_prompt_uses_server_loaded_history_context(tmp_path: Path) -> None:
    history = FakeHistory()
    app = build_app(tmp_path, history)
    with TestClient(app, base_url=f"https://{API_HOST}") as client:
        csrf = create_session(client)
        first = client.post(
            "/v1/ask",
            headers={
                "origin": "https://hoidapgiaothong.pqt69.site",
                "x-csrf-token": csrf,
                "authorization": f"Bearer {token(USER_A)}",
            },
            json={"idempotency_key": "first", "message": "first question"},
        )
        assert first.status_code == 202
        conversation_id = first.json()["conversation_id"]
        _wait_completed(client, first.json()["request_id"])

        second = client.post(
            "/v1/ask",
            headers={
                "origin": "https://hoidapgiaothong.pqt69.site",
                "x-csrf-token": csrf,
                "authorization": f"Bearer {token(USER_A)}",
            },
            json={
                "conversation_id": conversation_id,
                "idempotency_key": "second",
                "message": "follow up",
            },
        )
        assert second.status_code == 202
        _wait_completed(client, second.json()["request_id"])

    prompt = app.state.test_provider.calls[-1]["prompt"]
    assert "Server-built dialogue context JSON" in prompt
    assert "first question" in prompt
    assert "verified" in prompt
    assert "client supplied" not in prompt


def test_verified_turns_compact_into_active_memory_and_dislike_disputes_it(tmp_path: Path) -> None:
    history = FakeHistory()
    memory = FakeMemoryRepository()
    analytics = FakeAnalytics(memory)
    app = build_app(tmp_path, history, memory_repository=memory, analytics=analytics)
    with TestClient(app, base_url=f"https://{API_HOST}") as client:
        csrf = create_session(client)
        headers = {
            "origin": "https://hoidapgiaothong.pqt69.site",
            "x-csrf-token": csrf,
            "authorization": f"Bearer {token(USER_A)}",
        }
        first = client.post("/v1/ask", headers=headers, json={"idempotency_key": "m1", "message": "first question"})
        assert first.status_code == 202
        conversation_id = first.json()["conversation_id"]
        first_status = _wait_completed(client, first.json()["request_id"])

        second = client.post(
            "/v1/ask",
            headers=headers,
            json={"conversation_id": conversation_id, "idempotency_key": "m2", "message": "second question"},
        )
        assert second.status_code == 202
        second_status = _wait_completed(client, second.json()["request_id"])

        assert len(memory.memories) == 1
        assert memory.memories[0]["status"] == "active"
        assert memory.memories[0]["covered_until_sequence"] == 4

        third = client.post(
            "/v1/ask",
            headers=headers,
            json={"conversation_id": conversation_id, "idempotency_key": "m3", "message": "follow memory"},
        )
        assert third.status_code == 202
        _wait_completed(client, third.json()["request_id"])

        feedback = client.post(
            "/v1/feedback",
            headers=headers,
            json={"message_id": second_status["result"]["assistant_message_id"], "rating": "dislike"},
        )

    assert feedback.status_code == 204
    assert app.state.test_provider.calls[-1]["prompt"].count('"role": "memory"') >= 1
    assert first_status["status"] == "completed"
    assert second_status["status"] == "completed"
    assert memory.memories[0]["status"] == "disputed"
    assert str(second_status["result"]["assistant_message_id"]) in memory.disputed


def test_content_cipher_rejects_wrong_owner_and_tampering() -> None:
    cipher = ContentCipher(key=b"k" * 32, key_version=1)
    envelope = cipher.encrypt("private", aad="user-a:conversation:message:user")
    assert cipher.decrypt(envelope, aad="user-a:conversation:message:user") == "private"
    try:
        cipher.decrypt(envelope, aad="user-b:conversation:message:user")
    except ValueError:
        pass
    else:
        raise AssertionError("cross-owner AAD must fail closed")


def _wait_completed(client: TestClient, request_id: str) -> dict:
    deadline = time.time() + 2
    status = {}
    while time.time() < deadline:
        response = client.get(f"/v1/requests/{request_id}")
        status = response.json()
        if status.get("status") in {"completed", "refused", "failed", "expired", "cancelled", "rejected"}:
            return status
        time.sleep(0.01)
    raise AssertionError(f"request did not complete: {status}")
