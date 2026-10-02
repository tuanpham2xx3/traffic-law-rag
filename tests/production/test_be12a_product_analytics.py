from __future__ import annotations

import json
import sqlite3
import time
import uuid
from pathlib import Path
from typing import Any

import httpx
import jwt
import pytest
from fastapi.testclient import TestClient

from traffic_rag.api.app import create_app
from traffic_rag.auth.security import (
    AccessVerifier,
    SupabaseJWTVerifier,
    make_test_access_assertion,
)
from traffic_rag.config import API_HOST, OPS_HOST, ProductionConfig
from traffic_rag.integrations.supabase import SupabaseRestClient
from traffic_rag.repositories.analytics import (
    AnalyticsRepository,
    FeedbackAlreadySubmitted,
    FeedbackInput,
    InteractionUsage,
)
from traffic_rag.repositories.chat_history import FirstMessage
from traffic_rag.runtime import ProductionRuntime
from traffic_rag.runtime.gemini import GeminiProviderResponse, GeminiRuntime, MockGeminiProvider, config_from_env
from traffic_rag.security import ContentCipher
from traffic_rag.storage.sqlite import SQLiteStore


USER_A = str(uuid.uuid4())
USER_B = str(uuid.uuid4())
JWT_SECRET = "test-user-jwt-secret-that-is-long-enough"
ORIGIN = "https://hoidapgiaothong.pqt69.site"


class FakeRetriever:
    def retrieve(self, query: str, *, request_id: str | None = None) -> dict:
        return {
            "retrieved_chunk_ids": ["chunk-1"],
            "retriever_variant": "bm25_safe_router",
            "latency_ms": 1.0,
        }


class FakeHistory:
    def __init__(self) -> None:
        self.conversations: dict[str, dict[str, Any]] = {}
        self.messages: list[dict[str, Any]] = []
        self.idempotency: dict[tuple[str, str], dict[str, Any]] = {}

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
        self.messages.append(
            {
                "message_id": str(message.message_id),
                "conversation_id": conversation_id,
                "request_id": str(message.request_id),
                "role": "user",
                "user_id": user_id,
            }
        )
        claim = {
            "conversation_id": conversation_id,
            "message_id": str(message.message_id),
            "request_id": str(message.request_id),
        }
        self.idempotency[key] = claim
        return {**claim, "created": True}

    async def append_message(self, **values) -> dict:
        row = {**values, "created_at": "2026-06-30T00:00:01+00:00"}
        self.messages.append(row)
        return row

    async def get_conversation(self, *, user_id: str, conversation_id: str):
        row = self.conversations.get(conversation_id)
        return row if row and row["user_id"] == user_id else None

    async def list_conversations(self, *, user_id: str) -> list[dict]:
        return []

    async def list_messages(self, *, user_id: str, conversation_id: str) -> list[dict]:
        return []


class FakeAnalytics:
    def __init__(self, *, fail_usage: bool = False) -> None:
        self.fail_usage = fail_usage
        self.usage: list[InteractionUsage] = []
        self.feedback: list[FeedbackInput] = []

    async def record_interaction_usage(self, usage: InteractionUsage) -> dict:
        if self.fail_usage:
            raise RuntimeError("supabase down")
        self.usage.append(usage)
        return {"request_id": str(usage.request_id)}

    async def upsert_feedback(self, feedback: FeedbackInput) -> dict:
        if str(feedback.user_id) != USER_A:
            raise RuntimeError("message not found")
        if any(
            str(existing.user_id) == str(feedback.user_id)
            and str(existing.message_id) == str(feedback.message_id)
            for existing in self.feedback
        ):
            raise FeedbackAlreadySubmitted("feedback already submitted")
        self.feedback.append(feedback)
        return {
            "feedback_id": str(uuid.uuid4()),
            "message_id": str(feedback.message_id or ""),
        }

    async def summary_report(self) -> dict:
        return {"questions": len(self.usage), "feedback_count": len(self.feedback)}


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


def build_app(tmp_path: Path, *, analytics: FakeAnalytics):
    config = ProductionConfig(
        sqlite_path=tmp_path / "runtime.sqlite3",
        corpus_dir=tmp_path / "corpus",
        frontend_dist=tmp_path / "dist",
        history_enabled=True,
        supabase_url="https://example.supabase.co",
        supabase_jwks_url="https://example.supabase.co/auth/v1/.well-known/jwks.json",
        supabase_jwt_issuer="https://example.supabase.co/auth/v1",
    )
    runtime = ProductionRuntime(
        config=config,
        retriever=FakeRetriever(),
        gemini=GeminiRuntime(
            config=config_from_env({"GEMINI_PROVIDER": "mock", "GEMINI_API_KEYS": "mock"}),
            provider=MockGeminiProvider(
                [
                    GeminiProviderResponse(
                        {"answer": "verified", "citations": ["chunk-1"]},
                        usage={
                            "promptTokenCount": 11,
                            "candidatesTokenCount": 7,
                            "thoughtsTokenCount": 3,
                            "cachedContentTokenCount": 2,
                            "totalTokenCount": 21,
                        },
                    )
                ]
            ),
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
        session_secret="x" * 40,
        user_auth=SupabaseJWTVerifier(
            issuer=config.supabase_jwt_issuer,
            audience=config.supabase_jwt_audience,
            jwks_url=config.supabase_jwks_url,
            test_secret=JWT_SECRET,
        ),
        chat_history=FakeHistory(),
        analytics=analytics,  # type: ignore[arg-type]
        content_cipher=ContentCipher(key=b"k" * 32, key_version=1),
    )


def create_session(client: TestClient) -> str:
    response = client.post(
        "/v1/session",
        headers={"origin": ORIGIN},
        json={"action": "chat_session"},
    )
    assert response.status_code == 200
    return response.json()["csrf_token"]


def ask_and_wait(client: TestClient, csrf: str) -> tuple[str, str]:
    asked = client.post(
        "/v1/ask",
        headers={
            "origin": ORIGIN,
            "x-csrf-token": csrf,
            "authorization": f"Bearer {token(USER_A)}",
        },
        # Use a legal query so this exercises provider usage accounting rather
        # than the deterministic zero-token greeting shortcut.
        json={"idempotency_key": "be12a", "message": "Quy định đăng ký xe như thế nào?"},
    )
    assert asked.status_code == 202
    request_id = asked.json()["request_id"]
    deadline = time.time() + 2
    status = {}
    while time.time() < deadline:
        polled = client.get(f"/v1/requests/{request_id}")
        status = polled.json()
        if status.get("status") in {"completed", "refused", "failed"}:
            break
        time.sleep(0.01)
    return request_id, status["result"]["assistant_message_id"]


def test_worker_records_usage_projection_and_message_feedback(tmp_path: Path) -> None:
    analytics = FakeAnalytics()
    with TestClient(build_app(tmp_path, analytics=analytics), base_url=f"https://{API_HOST}") as client:
        csrf = create_session(client)
        request_id, message_id = ask_and_wait(client, csrf)
        response = client.post(
            "/v1/feedback",
            headers={
                "origin": ORIGIN,
                "x-csrf-token": csrf,
                "authorization": f"Bearer {token(USER_A)}",
            },
            json={
                "message_id": message_id,
                "rating": "dislike",
                "categories": ["incorrect", "wrong_citation"],
                "comment": "short encrypted reason",
            },
        )

    assert response.status_code == 204
    assert len(analytics.usage) == 1
    usage = analytics.usage[0]
    assert str(usage.request_id) == request_id
    assert usage.prompt_tokens == 11
    assert usage.output_tokens == 7
    assert usage.thought_tokens == 3
    assert usage.cached_tokens == 2
    assert usage.total_tokens == 21
    assert usage.task_role == "rag"
    assert analytics.feedback[0].message_id == message_id
    assert analytics.feedback[0].comment_ciphertext
    assert "short encrypted reason" not in analytics.feedback[0].comment_ciphertext


def test_message_feedback_rejects_duplicate_primary_rating(tmp_path: Path) -> None:
    analytics = FakeAnalytics()
    with TestClient(build_app(tmp_path, analytics=analytics), base_url=f"https://{API_HOST}") as client:
        csrf = create_session(client)
        _, message_id = ask_and_wait(client, csrf)
        headers = {
            "origin": ORIGIN,
            "x-csrf-token": csrf,
            "authorization": f"Bearer {token(USER_A)}",
        }
        first = client.post(
            "/v1/feedback",
            headers=headers,
            json={"message_id": message_id, "rating": "like", "categories": ["helpful"]},
        )
        duplicate = client.post(
            "/v1/feedback",
            headers=headers,
            json={"message_id": message_id, "rating": "dislike", "categories": ["incorrect"]},
        )

    assert first.status_code == 204
    assert duplicate.status_code == 409
    assert duplicate.json()["detail"] == "feedback_already_submitted"
    assert len(analytics.feedback) == 1
    assert analytics.feedback[0].rating == "like"


def test_usage_reporting_failure_queues_retry_without_failing_answer(tmp_path: Path) -> None:
    analytics = FakeAnalytics(fail_usage=True)
    with TestClient(build_app(tmp_path, analytics=analytics), base_url=f"https://{API_HOST}") as client:
        csrf = create_session(client)
        request_id, _ = ask_and_wait(client, csrf)
        status = client.get(f"/v1/requests/{request_id}")
        ops = client.get(
            "/ops/reports/summary",
            headers={
                "host": OPS_HOST,
                "cf-access-jwt-assertion": make_test_access_assertion(
                    email="owner@example.com",
                    audience="aud",
                    issuer="iss",
                    secret="access-secret",
                ),
            },
        )

    assert status.json()["status"] == "completed"
    assert ops.status_code == 200
    assert ops.json()["reporting_degraded"] is True
    assert ops.json()["retry"]["queued"] == 1
    with sqlite3.connect(tmp_path / "runtime.sqlite3") as connection:
        retry_payload = connection.execute(
            "SELECT payload_json FROM product_reporting_retry"
        ).fetchone()[0]
    assert "hello" not in retry_payload
    assert "verified" not in retry_payload


def supabase_client(handler) -> SupabaseRestClient:
    return SupabaseRestClient(
        url="https://example.supabase.co",
        service_role_key="secret-service-key",
        transport=httpx.MockTransport(handler),
    )


@pytest.mark.asyncio
async def test_analytics_repository_uses_owner_scoped_rpcs_without_leaking_key() -> None:
    owner, conversation, request_id, message_id = (uuid.uuid4() for _ in range(4))
    seen: list[tuple[str, dict[str, Any], httpx.URL]] = []

    def handler(request: httpx.Request) -> httpx.Response:
        payload = json.loads(request.content)
        seen.append((request.url.path, payload, request.url))
        assert request.headers["authorization"] == "Bearer secret-service-key"
        assert "secret-service-key" not in str(request.url)
        if request.url.path.endswith("/rpc/record_interaction_usage"):
            assert payload["p_user_id"] == str(owner)
            assert payload["p_conversation_id"] == str(conversation)
            return httpx.Response(200, json=[{"request_id": str(request_id)}])
        if request.url.path.endswith("/rpc/upsert_feedback"):
            assert payload["p_user_id"] == str(owner)
            assert payload["p_message_id"] == str(message_id)
            return httpx.Response(200, json=[{"message_id": str(message_id)}])
        return httpx.Response(500)

    repository = AnalyticsRepository(supabase_client(handler))
    await repository.record_interaction_usage(
        InteractionUsage(
            user_id=owner,
            conversation_id=conversation,
            request_id=request_id,
            model_id="gemini-3.1-flash-lite",
            response_status="completed",
            prompt_tokens=1,
            total_tokens=2,
        )
    )
    await repository.upsert_feedback(
        FeedbackInput(
            user_id=owner,
            message_id=message_id,
            request_id=request_id,
            rating="like",
            categories=("helpful",),
        )
    )

    assert [item[0].rsplit("/", 1)[-1] for item in seen] == [
        "record_interaction_usage",
        "upsert_feedback",
    ]


@pytest.mark.asyncio
async def test_analytics_repository_maps_duplicate_feedback_conflict() -> None:
    owner, request_id, message_id = (uuid.uuid4() for _ in range(3))

    def handler(request: httpx.Request) -> httpx.Response:
        assert request.url.path.endswith("/rpc/upsert_feedback")
        return httpx.Response(
            409,
            json={
                "code": "23505",
                "message": "feedback_already_submitted",
            },
        )

    repository = AnalyticsRepository(supabase_client(handler))
    with pytest.raises(FeedbackAlreadySubmitted):
        await repository.upsert_feedback(
            FeedbackInput(
                user_id=owner,
                message_id=message_id,
                request_id=request_id,
                rating="like",
                categories=("helpful",),
            )
        )
