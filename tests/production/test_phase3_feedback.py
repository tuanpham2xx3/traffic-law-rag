"""Promotion tests for the privacy-safe BE-08 feedback endpoint."""

from __future__ import annotations

import json
import sqlite3
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from traffic_rag.api.app import create_app
from traffic_rag.auth.security import AccessVerifier, TurnstileVerifier
from traffic_rag.config import API_HOST, PUBLIC_HOST, ProductionConfig
from traffic_rag.runtime import ProductionRuntime
from traffic_rag.runtime.gemini import GeminiRuntime, MockGeminiProvider, config_from_env
from traffic_rag.storage.sqlite import SQLiteStore


COOKIE_NAME = "__Host-traffic_rag_session"
ORIGIN = f"https://{PUBLIC_HOST}"
SESSION_SECRET = "x" * 40
ALLOWED_CATEGORIES = (
    "incorrect",
    "outdated_law",
    "wrong_citation",
    "unclear",
    "irrelevant",
    "helpful",
)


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
            config=config_from_env(
                {"GEMINI_PROVIDER": "mock", "GEMINI_API_KEYS": "mock"}
            ),
            provider=MockGeminiProvider(
                [{"answer": "ok", "citations": ["chunk-1"]}] * 20
            ),
        ),
        corpus_manifest={"schema_version": "corpus-v1", "required_files": []},
    )
    return create_app(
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
        session_secret=SESSION_SECRET,
    )


def _new_session(client: TestClient) -> tuple[str, str]:
    response = client.post(
        "/v1/session",
        headers={"host": API_HOST, "origin": ORIGIN},
        json={"turnstile_token": "test-pass", "action": "chat_session"},
    )
    assert response.status_code == 200
    return response.cookies[COOKIE_NAME], response.json()["csrf_token"]


def _headers(
    cookie: str, csrf: str | None = None, *, origin: str = ORIGIN
) -> dict[str, str]:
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
            "message": "hello",
            "context": [],
        },
    )
    assert response.status_code == 202
    return str(response.json()["request_id"])


def _feedback(
    client: TestClient,
    cookie: str,
    csrf: str,
    request_id: str,
    *,
    rating: str = "like",
    categories: list[str] | None = None,
    origin: str = ORIGIN,
):
    return client.post(
        "/v1/feedback",
        headers=_headers(cookie, csrf, origin=origin),
        json={
            "request_id": request_id,
            "rating": rating,
            "categories": categories if categories is not None else ["helpful"],
        },
    )


def test_feedback_accepts_allowlisted_values_without_echo_and_upserts(
    tmp_path: Path,
) -> None:
    with TestClient(_app(tmp_path), base_url=f"https://{API_HOST}") as client:
        cookie, csrf = _new_session(client)
        request_id = _ask(client, cookie, csrf, key="feedback-upsert")

        first = _feedback(
            client,
            cookie,
            csrf,
            request_id,
            categories=list(ALLOWED_CATEGORIES),
        )
        changed = _feedback(
            client,
            cookie,
            csrf,
            request_id,
            rating="dislike",
            categories=["incorrect", "wrong_citation"],
        )

        assert first.status_code == 204
        assert changed.status_code == 204
        assert first.content == b""
        assert changed.content == b""
        assert first.headers["cache-control"] == "no-store"

        with sqlite3.connect(tmp_path / "runtime.sqlite3") as connection:
            rows = connection.execute(
                """
                SELECT rating, categories_json, comment_redacted
                FROM feedback
                WHERE request_id = ?
                """,
                (request_id,),
            ).fetchall()
        assert len(rows) == 1
        assert rows[0][0] == "dislike"
        assert json.loads(rows[0][1]) == ["incorrect", "wrong_citation"]
        assert rows[0][2] is None


@pytest.mark.parametrize("rating", ["LIKE", "down", "", 1, None])
def test_feedback_rejects_noncanonical_rating(tmp_path: Path, rating: object) -> None:
    with TestClient(_app(tmp_path), base_url=f"https://{API_HOST}") as client:
        cookie, csrf = _new_session(client)
        request_id = _ask(client, cookie, csrf, key=f"rating-{rating!r}")
        response = client.post(
            "/v1/feedback",
            headers=_headers(cookie, csrf),
            json={
                "request_id": request_id,
                "rating": rating,
                "categories": [],
            },
        )
        assert response.status_code == 422


@pytest.mark.parametrize(
    "categories",
    [
        ["other"],
        ["incorrect", "unknown"],
        ["HELPFUL"],
        ["helpful", "helpful"],
        "helpful",
        [f"invalid-{'x' * 200}"],
    ],
)
def test_feedback_rejects_invalid_categories(
    tmp_path: Path, categories: object
) -> None:
    with TestClient(_app(tmp_path), base_url=f"https://{API_HOST}") as client:
        cookie, csrf = _new_session(client)
        request_id = _ask(client, cookie, csrf, key=f"category-{categories!r}")
        response = client.post(
            "/v1/feedback",
            headers=_headers(cookie, csrf),
            json={
                "request_id": request_id,
                "rating": "dislike",
                "categories": categories,
            },
        )
        assert response.status_code == 422


@pytest.mark.parametrize(
    "extra",
    [
        {"comment": "sk-live-plaintext-secret"},
        {"free_text": "private user content"},
        {"unexpected": True},
    ],
)
def test_feedback_rejects_unknown_and_free_text_fields(
    tmp_path: Path, extra: dict[str, object]
) -> None:
    with TestClient(_app(tmp_path), base_url=f"https://{API_HOST}") as client:
        cookie, csrf = _new_session(client)
        request_id = _ask(client, cookie, csrf, key=f"unknown-{next(iter(extra))}")
        response = client.post(
            "/v1/feedback",
            headers=_headers(cookie, csrf),
            json={
                "request_id": request_id,
                "rating": "dislike",
                "categories": ["incorrect"],
                **extra,
            },
        )
        assert response.status_code == 422

        database_bytes = (tmp_path / "runtime.sqlite3").read_bytes()
        for value in extra.values():
            if isinstance(value, str):
                assert value.encode() not in database_bytes
                assert value not in response.text


def test_feedback_requires_exact_origin_and_csrf(tmp_path: Path) -> None:
    with TestClient(_app(tmp_path), base_url=f"https://{API_HOST}") as client:
        cookie, csrf = _new_session(client)
        request_id = _ask(client, cookie, csrf, key="feedback-auth")

        wrong_origin = _feedback(
            client,
            cookie,
            csrf,
            request_id,
            origin="https://evil.example",
        )
        missing_csrf = client.post(
            "/v1/feedback",
            headers=_headers(cookie),
            json={
                "request_id": request_id,
                "rating": "like",
                "categories": [],
            },
        )
        wrong_csrf = _feedback(client, cookie, "wrong", request_id)

        assert wrong_origin.status_code == 403
        assert missing_csrf.status_code == 403
        assert wrong_csrf.status_code == 403


def test_feedback_rejects_foreign_request_and_revoked_session(tmp_path: Path) -> None:
    with TestClient(_app(tmp_path), base_url=f"https://{API_HOST}") as client:
        cookie_a, csrf_a = _new_session(client)
        request_id = _ask(client, cookie_a, csrf_a, key="owned-by-a")
        cookie_b, csrf_b = _new_session(client)

        foreign = _feedback(client, cookie_b, csrf_b, request_id)
        assert foreign.status_code == 404

        assert (
            client.delete("/v1/session", headers=_headers(cookie_a, csrf_a)).status_code
            == 204
        )
        revoked = _feedback(client, cookie_a, csrf_a, request_id)
        assert revoked.status_code == 401


@pytest.mark.parametrize(
    "request_id",
    [
        "not-a-uuid",
        "00000000000000000000000000000000",
        "00000000-0000-0000-0000-00000000000A",
    ],
)
def test_feedback_requires_canonical_uuid_and_hides_request_existence(
    tmp_path: Path, request_id: str
) -> None:
    with TestClient(_app(tmp_path), base_url=f"https://{API_HOST}") as client:
        cookie, csrf = _new_session(client)
        response = _feedback(client, cookie, csrf, request_id)
        assert response.status_code == 404

