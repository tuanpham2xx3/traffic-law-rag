from __future__ import annotations

import time
import uuid
import json
from pathlib import Path

import jwt
import pytest
from fastapi.testclient import TestClient

from traffic_rag.api.app import create_app
from traffic_rag.auth.security import AccessVerifier, SupabaseJWTVerifier, TurnstileVerifier, make_test_access_assertion
from traffic_rag.commercial import CommercialCatalogError, load_commercial_catalog
from traffic_rag.commercial.promotion import normalize_coupon_code
from traffic_rag.config import API_HOST, OPS_HOST, PUBLIC_HOST, ProductionConfig
from traffic_rag.repositories.chat_history import FirstMessage
from traffic_rag.runtime import create_runtime
from traffic_rag.runtime.gemini import GeminiRuntime, GeminiRuntimeConfig, MockGeminiProvider
from traffic_rag.security import ContentCipher
from traffic_rag.storage.sqlite import SQLiteStore


JWT_SECRET = "test-user-jwt-secret-that-is-long-enough"
USER_A = str(uuid.uuid4())
USER_B = str(uuid.uuid4())
ORIGIN = f"https://{PUBLIC_HOST}"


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
                "created_at": "2026-07-03T00:00:00+00:00",
                "updated_at": "2026-07-03T00:00:00+00:00",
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
            "created_at": "2026-07-03T00:00:00+00:00",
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
            "created_at": "2026-07-03T00:00:01+00:00",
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


def token(user_id: str) -> str:
    now = int(time.time())
    return jwt.encode(
        {
            "iss": "https://example.supabase.co/auth/v1",
            "aud": "authenticated",
            "sub": user_id,
            "role": "authenticated",
            "iat": now,
            "nbf": now - 1,
            "exp": now + 3600,
        },
        JWT_SECRET,
        algorithm="HS256",
    )


def build_app(tmp_path: Path, *, catalog_path: Path | None = None) -> tuple[TestClient, SQLiteStore]:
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
    config = ProductionConfig(
        corpus_dir=corpus,
        sqlite_path=tmp_path / "runtime.sqlite3",
        frontend_dist=tmp_path / "dist",
        history_enabled=True,
        supabase_url="https://example.supabase.co",
        supabase_jwks_url="https://example.supabase.co/auth/v1/.well-known/jwks.json",
        supabase_jwt_issuer="https://example.supabase.co/auth/v1",
        commercial_catalog_path=catalog_path or ProductionConfig().commercial_catalog_path,
        session_daily_limit=100,
        per_project_daily_limit=100,
        global_daily_limit=100,
    )
    store = SQLiteStore(config.sqlite_path)
    runtime = create_runtime(
        config,
        gemini=GeminiRuntime(
            GeminiRuntimeConfig(provider="mock", api_keys=("mock-key",)),
            provider=MockGeminiProvider(responses=[{"answer": "ok", "citations": ["c1"]}]),
        ),
    )
    history = FakeHistory()
    app = create_app(
        config=config,
        store=store,
        runtime=runtime,
        turnstile=TurnstileVerifier(test_mode=True),
        access=AccessVerifier(owner_email="owner@example.com", audience="aud", issuer="iss", test_secret="access"),
        session_secret="x" * 40,
        user_auth=SupabaseJWTVerifier(
            issuer=config.supabase_jwt_issuer,
            audience=config.supabase_jwt_audience,
            jwks_url=config.supabase_jwks_url,
            test_secret=JWT_SECRET,
        ),
        chat_history=history,
        content_cipher=ContentCipher(key=b"k" * 32, key_version=1),
    )
    app.state.test_history = history
    return TestClient(app, base_url=f"https://{API_HOST}"), store


def create_session(client: TestClient) -> str:
    response = client.post(
        "/v1/session",
        headers={"origin": ORIGIN},
        json={"turnstile_token": "test-pass", "action": "chat_session"},
    )
    assert response.status_code == 200
    return response.json()["csrf_token"]


def ops_headers() -> dict[str, str]:
    return {
        "host": OPS_HOST,
        "cf-access-jwt-assertion": make_test_access_assertion(
            email="owner@example.com",
            audience="aud",
            issuer="iss",
            secret="access",
        ),
    }


def write_catalog(
    tmp_path: Path,
    *,
    free_questions: int = 20,
    pro_questions: int = 200,
    free_history_days: int = 7,
    pro_history_days: int = 365,
) -> Path:
    payload = {
        "currency": "VND",
        "plans": [
            {
                "code": "free",
                "display_name": "Free",
                "description": "Basic access.",
                "badge_label": None,
                "sort_order": 10,
                "status": "active",
                "feature_title": "Bao gom",
                "features": ["Hoi dap", "Dan nguon"],
                "prices": [
                    {
                        "currency": "VND",
                        "amount_minor": 0,
                        "billing_interval": "month",
                        "tax_included": True,
                        "display": "0d",
                        "display_suffix": "/ thang",
                        "effective_from": "2026-07-03T00:00:00Z",
                        "effective_until": None,
                        "status": "active",
                    }
                ],
                "entitlements": {
                    "questions_per_day": free_questions,
                    "conversations_history_days": free_history_days,
                    "priority_queue": False,
                    "export_summary": False,
                    "law_update_tracking": False,
                    "max_context_memories": 0,
                },
            },
            {
                "code": "pro",
                "display_name": "Pro",
                "description": "Frequent access.",
                "badge_label": "Goi y",
                "sort_order": 20,
                "status": "active",
                "feature_title": "Nang cap",
                "features": ["Uu tien", "Lich su mo rong"],
                "prices": [
                    {
                        "currency": "VND",
                        "amount_minor": 99000,
                        "billing_interval": "month",
                        "tax_included": True,
                        "display": "99.000d",
                        "display_suffix": "/ thang",
                        "effective_from": "2026-07-03T00:00:00Z",
                        "effective_until": None,
                        "status": "active",
                    }
                ],
                "entitlements": {
                    "questions_per_day": pro_questions,
                    "conversations_history_days": pro_history_days,
                    "priority_queue": True,
                    "export_summary": True,
                    "law_update_tracking": True,
                    "max_context_memories": 50,
                },
            },
        ],
    }
    path = tmp_path / "catalog.json"
    path.write_text(json.dumps(payload), encoding="utf-8")
    return path


def test_public_plan_catalog_contract_and_cache(tmp_path: Path) -> None:
    client, _store = build_app(tmp_path)
    with client:
        response = client.get("/v1/plans")

    assert response.status_code == 200
    assert response.headers["cache-control"] == "public, max-age=300"
    payload = response.json()
    assert payload["currency"] == "VND"
    assert payload["cache"]["version"].startswith("plans-")
    assert payload["cache"]["max_age_seconds"] == 300
    plans = {plan["code"]: plan for plan in payload["plans"]}
    assert list(plans) == ["free", "pro"]
    assert plans["free"]["price"]["amount_minor"] == 0
    assert plans["pro"]["price"]["amount_minor"] == 99000
    assert plans["pro"]["price"]["display"] == "99.000đ"
    assert plans["pro"]["badge_label"] == "Gợi ý"
    assert plans["pro"]["feature_items"][0] == {
        "label": "Ưu tiên xử lý câu hỏi",
        "included": True,
        "sort_order": 10,
    }
    assert USER_A not in response.text
    assert "secret" not in response.text.casefold()


def test_account_plan_requires_auth_and_falls_back_to_free(tmp_path: Path) -> None:
    client, _store = build_app(tmp_path)
    with client:
        unauthenticated = client.get("/v1/account/plan")
        response = client.get(
            "/v1/account/plan",
            headers={"authorization": f"Bearer {token(USER_A)}"},
        )

    assert unauthenticated.status_code == 401
    assert response.status_code == 200
    assert response.headers["cache-control"] == "no-store"
    payload = response.json()
    assert payload["current_plan_code"] == "free"
    assert payload["status"] == "active"
    assert payload["entitlements"]["questions_per_day"] == 20
    assert payload["eligible_promotions"] == []
    assert USER_A not in response.text


def test_account_plan_resolves_active_subscription_and_conflict(tmp_path: Path) -> None:
    client, store = build_app(tmp_path)
    with client:
        store.create_user_subscription(user_id=USER_A, plan_code="pro", status="trialing", current_period_end=1_800_000_000)
        pro = client.get("/v1/account/plan", headers={"authorization": f"Bearer {token(USER_A)}"})
        store.create_user_subscription(user_id=USER_B, plan_code="pro", status="active")
        store.create_user_subscription(user_id=USER_B, plan_code="free", status="active")
        conflict = client.get("/v1/account/plan", headers={"authorization": f"Bearer {token(USER_B)}"})

    assert pro.status_code == 200
    assert pro.json()["current_plan_code"] == "pro"
    assert pro.json()["status"] == "trialing"
    assert pro.json()["current_period_end"] == 1_800_000_000
    assert pro.json()["entitlements"]["law_update_tracking"] is True
    assert conflict.status_code == 409
    assert conflict.json()["detail"] == "subscription_conflict"


def test_checkout_boundary_validates_session_target_and_never_trusts_client_price(tmp_path: Path) -> None:
    client, store = build_app(tmp_path)
    with client:
        csrf = create_session(client)
        headers = {
            "authorization": f"Bearer {token(USER_A)}",
            "origin": ORIGIN,
            "x-csrf-token": csrf,
        }
        missing_csrf = client.post(
            "/v1/billing/checkout",
            headers={"authorization": f"Bearer {token(USER_A)}", "origin": ORIGIN},
            json={"target_plan_code": "pro", "billing_interval": "month", "price": 1},
        )
        invalid_plan = client.post(
            "/v1/billing/checkout",
            headers=headers,
            json={"target_plan_code": "team", "billing_interval": "month", "price": 1},
        )
        response = client.post(
            "/v1/billing/checkout",
            headers=headers,
            json={"target_plan_code": "pro", "billing_interval": "month", "price": 1},
        )
        store.create_user_subscription(user_id=USER_A, plan_code="pro", status="active")
        already = client.post(
            "/v1/billing/checkout",
            headers=headers,
            json={"target_plan_code": "pro", "billing_interval": "month", "price": 1},
        )

    assert missing_csrf.status_code == 403
    assert invalid_plan.status_code == 404
    assert response.status_code == 200
    assert response.json()["status"] == "not_available"
    assert response.json()["checkout_id"].startswith("chk_")
    assert "price" not in response.text
    assert already.status_code == 409
    assert already.json()["detail"] == "already_on_plan"


def test_checkout_is_idempotent_records_event_and_does_not_mutate_subscription(tmp_path: Path) -> None:
    client, store = build_app(tmp_path)
    store.migrate()
    now = time.time()
    store.create_promotion(
        promotion_id="promo_checkout",
        code_normalized=normalize_coupon_code("CHECK20"),
        name="Checkout coupon",
        display_label="Giam 20%",
        promotion_type="percentage_off",
        value={"percent_off": 20},
        starts_at=now - 60,
        ends_at=now + 3600,
        eligible_plan_codes=["pro"],
    )
    with client:
        csrf = create_session(client)
        headers = {
            "authorization": f"Bearer {token(USER_A)}",
            "origin": ORIGIN,
            "x-csrf-token": csrf,
        }
        first = client.post(
            "/v1/billing/checkout",
            headers=headers,
            json={
                "target_plan_code": "pro",
                "billing_interval": "month",
                "promotion_id": "promo_checkout",
                "idempotency_key": "checkout-same",
                "price_after": 1,
            },
        )
        second = client.post(
            "/v1/billing/checkout",
            headers=headers,
            json={
                "target_plan_code": "pro",
                "billing_interval": "month",
                "promotion_id": "promo_checkout",
                "idempotency_key": "checkout-same",
            },
        )

    assert first.status_code == 200
    assert second.status_code == 200
    assert first.json()["status"] == "not_available"
    assert first.json()["checkout_id"] == second.json()["checkout_id"]
    assert first.json()["idempotency_replayed"] is False
    assert second.json()["idempotency_replayed"] is True
    assert store.current_user_subscriptions(user_id=USER_A) == []
    with store.connect() as connection:
        checkout = connection.execute(
            "SELECT * FROM payment_provider_checkouts WHERE checkout_id = ?",
            (first.json()["checkout_id"],),
        ).fetchone()
        event_count = connection.execute(
            """
            SELECT COUNT(*) AS count
            FROM billing_events
            WHERE checkout_id = ? AND event_type = 'checkout_not_available'
            """,
            (first.json()["checkout_id"],),
        ).fetchone()["count"]

    assert checkout["target_plan_code"] == "pro"
    assert checkout["promotion_id"] == "promo_checkout"
    assert checkout["status"] == "not_available"
    price_snapshot = json.loads(checkout["price_snapshot_json"])
    assert price_snapshot["price_before"]["amount_minor"] == 99000
    assert price_snapshot["discount"]["amount_minor"] == 19800
    assert price_snapshot["price_after"]["amount_minor"] == 79200
    assert event_count == 1


def test_checkout_recomputes_promotion_and_rejects_expired_selection(tmp_path: Path) -> None:
    client, store = build_app(tmp_path)
    store.migrate()
    now = time.time()
    store.create_promotion(
        promotion_id="promo_expired_checkout",
        code_normalized=normalize_coupon_code("OLD-CHECKOUT"),
        name="Expired checkout coupon",
        promotion_type="percentage_off",
        value={"percent_off": 20},
        starts_at=now - 3600,
        ends_at=now - 60,
        eligible_plan_codes=["pro"],
    )
    with client:
        csrf = create_session(client)
        response = client.post(
            "/v1/billing/checkout",
            headers={
                "authorization": f"Bearer {token(USER_A)}",
                "origin": ORIGIN,
                "x-csrf-token": csrf,
            },
            json={
                "target_plan_code": "pro",
                "billing_interval": "month",
                "promotion_id": "promo_expired_checkout",
                "idempotency_key": "expired-checkout",
            },
        )

    assert response.status_code == 409
    assert response.json()["detail"] == "promotion_expired"
    with store.connect() as connection:
        checkout_count = connection.execute("SELECT COUNT(*) AS count FROM payment_provider_checkouts").fetchone()["count"]
        event_count = connection.execute("SELECT COUNT(*) AS count FROM billing_events").fetchone()["count"]
    assert checkout_count == 0
    assert event_count == 0


def test_billing_webhook_fails_closed_without_provider_and_does_not_mutate_subscription(tmp_path: Path) -> None:
    client, store = build_app(tmp_path)
    with client:
        response = client.post("/v1/billing/webhook/stripe", json={"type": "checkout.session.completed"})

    assert response.status_code == 503
    assert response.json()["detail"] == "billing_provider_unavailable"
    assert store.current_user_subscriptions(user_id=USER_A) == []


def test_ask_enforces_questions_per_day_from_free_plan(tmp_path: Path) -> None:
    client, _store = build_app(tmp_path, catalog_path=write_catalog(tmp_path, free_questions=1, pro_questions=3))
    with client:
        csrf = create_session(client)
        headers = {
            "authorization": f"Bearer {token(USER_A)}",
            "origin": ORIGIN,
            "x-csrf-token": csrf,
        }
        first = client.post(
            "/v1/ask",
            headers=headers,
            json={"message": "hoi 1", "idempotency_key": "free-q1"},
        )
        second = client.post(
            "/v1/ask",
            headers=headers,
            json={"message": "hoi 2", "idempotency_key": "free-q2"},
        )

    assert first.status_code == 202
    assert second.status_code == 429
    assert second.headers["retry-after"]
    assert second.json()["detail"] == "rate limited"


def test_ask_uses_paid_plan_questions_per_day_entitlement(tmp_path: Path) -> None:
    client, store = build_app(tmp_path, catalog_path=write_catalog(tmp_path, free_questions=1, pro_questions=2))
    with client:
        store.create_user_subscription(user_id=USER_A, plan_code="pro", status="active")
        csrf = create_session(client)
        headers = {
            "authorization": f"Bearer {token(USER_A)}",
            "origin": ORIGIN,
            "x-csrf-token": csrf,
        }
        first = client.post(
            "/v1/ask",
            headers=headers,
            json={"message": "hoi 1", "idempotency_key": "pro-q1"},
        )
        second = client.post(
            "/v1/ask",
            headers=headers,
            json={"message": "hoi 2", "idempotency_key": "pro-q2"},
        )
        third = client.post(
            "/v1/ask",
            headers=headers,
            json={"message": "hoi 3", "idempotency_key": "pro-q3"},
        )

    assert first.status_code == 202
    assert second.status_code == 202
    assert third.status_code == 429


def test_history_load_is_limited_by_plan_retention_window(tmp_path: Path) -> None:
    client, _store = build_app(tmp_path, catalog_path=write_catalog(tmp_path, free_history_days=7))
    old_conversation_id = str(uuid.uuid4())
    current_conversation_id = str(uuid.uuid4())
    history: FakeHistory = client.app.state.test_history
    history.conversations[old_conversation_id] = {
        "conversation_id": old_conversation_id,
        "user_id": USER_A,
        "title": "old",
        "created_at": "2000-01-01T00:00:00+00:00",
        "updated_at": "2000-01-01T00:00:00+00:00",
    }
    history.conversations[current_conversation_id] = {
        "conversation_id": current_conversation_id,
        "user_id": USER_A,
        "title": "current",
        "created_at": "2999-01-01T00:00:00+00:00",
        "updated_at": "2999-01-01T00:00:00+00:00",
    }
    with client:
        listed = client.get("/v1/conversations", headers={"authorization": f"Bearer {token(USER_A)}"})
        old_messages = client.get(
            f"/v1/conversations/{old_conversation_id}/messages",
            headers={"authorization": f"Bearer {token(USER_A)}"},
        )

    assert listed.status_code == 200
    assert [row["conversation_id"] for row in listed.json()["conversations"]] == [current_conversation_id]
    assert old_messages.status_code == 404


def test_export_and_law_tracking_boundaries_require_paid_entitlements(tmp_path: Path) -> None:
    client, store = build_app(tmp_path, catalog_path=write_catalog(tmp_path))
    conversation_id = str(uuid.uuid4())
    with client:
        free_export = client.get(
            f"/v1/conversations/{conversation_id}/export",
            headers={"authorization": f"Bearer {token(USER_A)}"},
        )
        free_law_updates = client.get(
            "/v1/law-updates",
            headers={"authorization": f"Bearer {token(USER_A)}"},
        )
        store.create_user_subscription(user_id=USER_B, plan_code="pro", status="active")
        pro_export = client.get(
            f"/v1/conversations/{conversation_id}/export",
            headers={"authorization": f"Bearer {token(USER_B)}"},
        )
        pro_law_updates = client.get(
            "/v1/law-updates",
            headers={"authorization": f"Bearer {token(USER_B)}"},
        )

    assert free_export.status_code == 403
    assert free_export.json()["detail"] == "export_summary_required"
    assert free_law_updates.status_code == 403
    assert free_law_updates.json()["detail"] == "law_update_tracking_required"
    assert pro_export.status_code == 200
    assert pro_export.json()["status"] == "not_available"
    assert pro_law_updates.status_code == 200
    assert pro_law_updates.json()["status"] == "not_available"


def test_ops_entitlement_debug_endpoint_uses_access_and_hides_raw_user_id(tmp_path: Path) -> None:
    client, store = build_app(tmp_path)
    with client:
        store.create_user_subscription(user_id=USER_A, plan_code="pro", status="active")
        denied = client.get(
            f"/ops/commercial/entitlements/{USER_A}",
            headers={"host": OPS_HOST},
        )
        allowed = client.get(
            f"/ops/commercial/entitlements/{USER_A}",
            headers=ops_headers(),
        )

    assert denied.status_code == 403
    assert allowed.status_code == 200
    payload = allowed.json()
    assert payload["current_plan_code"] == "pro"
    assert payload["entitlements"]["law_update_tracking"] is True
    assert payload["user_id_hash"]
    assert USER_A not in allowed.text


def test_ops_can_pause_promotion_with_reason_and_audit(tmp_path: Path) -> None:
    client, store = build_app(tmp_path)
    store.migrate()
    now = time.time()
    store.create_promotion(
        promotion_id="promo_ops",
        code_normalized=normalize_coupon_code("OPS20"),
        name="Ops coupon",
        display_label="Ops",
        promotion_type="percentage_off",
        value={"percent_off": 20},
        starts_at=now - 60,
        ends_at=now + 3600,
        eligible_plan_codes=["pro"],
    )
    with client:
        denied = client.patch(
            "/ops/commercial/promotions/promo_ops",
            headers={"host": OPS_HOST},
            json={"status": "paused", "reason": "abuse investigation"},
        )
        missing_reason = client.patch(
            "/ops/commercial/promotions/promo_ops",
            headers=ops_headers(),
            json={"status": "paused"},
        )
        updated = client.patch(
            "/ops/commercial/promotions/promo_ops",
            headers=ops_headers(),
            json={"status": "paused", "reason": "abuse investigation"},
        )
        listed = client.get("/ops/commercial/promotions", headers=ops_headers())

    assert denied.status_code == 403
    assert missing_reason.status_code == 422
    assert updated.status_code == 200
    assert updated.json()["promotion"]["status"] == "paused"
    assert listed.status_code == 200
    assert listed.json()["promotions"][0]["promotion_id"] == "promo_ops"
    with store.connect() as connection:
        audit = connection.execute(
            "SELECT * FROM commercial_audit_log WHERE action = 'promotion_updated'"
        ).fetchone()
    assert audit["target_type"] == "promotion"
    assert audit["target_id"] == "promo_ops"
    assert audit["reason_hash"]
    assert audit["reason_hash"] != "abuse investigation"
    assert "OPS20" not in audit["before_json"]
    assert "OPS20" not in audit["after_json"]
    assert "abuse investigation" not in audit["before_json"] + audit["after_json"]


def test_ops_grant_and_revoke_subscription_require_reason_and_audit(tmp_path: Path) -> None:
    client, store = build_app(tmp_path)
    with client:
        missing_reason = client.post(
            "/ops/commercial/subscriptions/grant",
            headers=ops_headers(),
            json={"user_id": USER_A, "plan_code": "pro"},
        )
        granted = client.post(
            "/ops/commercial/subscriptions/grant",
            headers=ops_headers(),
            json={
                "user_id": USER_A,
                "plan_code": "pro",
                "status": "active",
                "reason": "manual migration",
            },
        )
        revoked = client.post(
            "/ops/commercial/subscriptions/revoke",
            headers=ops_headers(),
            json={"user_id": USER_A, "reason": "refund requested"},
        )

    assert missing_reason.status_code == 422
    assert granted.status_code == 200
    assert granted.json()["plan_code"] == "pro"
    assert granted.json()["user_id_hash"]
    assert granted.json()["subscription_id_hash"]
    assert "subscription_id" not in granted.json()
    assert USER_A not in granted.text
    assert store.current_user_subscriptions(user_id=USER_A) == []
    assert revoked.status_code == 200
    assert revoked.json()["revoked"] == 1
    with store.connect() as connection:
        audits = connection.execute(
            "SELECT action, target_id, reason_hash, before_json, after_json FROM commercial_audit_log ORDER BY created_at"
        ).fetchall()
    assert [row["action"] for row in audits] == ["subscription_granted", "subscription_revoked"]
    assert audits[0]["reason_hash"] != "manual migration"
    assert audits[1]["reason_hash"] != "refund requested"
    assert USER_A not in "\n".join(row["target_id"] + row["before_json"] + row["after_json"] for row in audits)
    assert "manual migration" not in "\n".join(row["reason_hash"] + row["before_json"] + row["after_json"] for row in audits)
    assert "refund requested" not in "\n".join(row["reason_hash"] + row["before_json"] + row["after_json"] for row in audits)


def test_promotion_validate_applies_coupon_without_trusting_frontend_price(tmp_path: Path) -> None:
    client, store = build_app(tmp_path)
    store.migrate()
    now = time.time()
    store.create_promotion(
        promotion_id="promo_gproad20",
        code_normalized=normalize_coupon_code("GPRO-AD20"),
        name="Launch coupon",
        display_label="Giam 20%",
        promotion_type="percentage_off",
        value={"percent_off": 20},
        starts_at=now - 60,
        ends_at=now + 3600,
        eligible_plan_codes=["pro"],
    )
    with client:
        csrf = create_session(client)
        response = client.post(
            "/v1/promotions/validate",
            headers={
                "authorization": f"Bearer {token(USER_A)}",
                "origin": ORIGIN,
                "x-csrf-token": csrf,
            },
            json={
                "coupon_code": " gpro_ad20 ",
                "target_plan_code": "pro",
                "billing_interval": "month",
            },
        )

    assert response.status_code == 200
    payload = response.json()
    assert payload["valid"] is True
    assert payload["promotion_id"] == "promo_gproad20"
    assert payload["price_before"]["amount_minor"] == 99000
    assert payload["discount"]["amount_minor"] == 19800
    assert payload["price_after"]["amount_minor"] == 79200
    assert "price" not in payload


def test_promotion_validate_returns_safe_invalid_reasons_and_logs_without_coupon(tmp_path: Path) -> None:
    client, store = build_app(tmp_path)
    store.migrate()
    now = time.time()
    store.create_promotion(
        promotion_id="promo_paused",
        code_normalized=normalize_coupon_code("PAUSE20"),
        name="Paused coupon",
        display_label="Paused",
        promotion_type="percentage_off",
        value={"percent_off": 20},
        starts_at=now - 60,
        ends_at=now + 3600,
        eligible_plan_codes=["pro"],
        status="paused",
    )
    store.create_promotion(
        promotion_id="promo_old",
        code_normalized=normalize_coupon_code("OLD20"),
        name="Old coupon",
        display_label="Old",
        promotion_type="percentage_off",
        value={"percent_off": 20},
        starts_at=now - 3600,
        ends_at=now - 60,
        eligible_plan_codes=["pro"],
    )
    store.create_promotion(
        promotion_id="promo_used",
        code_normalized=normalize_coupon_code("USED20"),
        name="Used coupon",
        display_label="Used",
        promotion_type="amount_off",
        value={"amount_minor": 30000},
        starts_at=now - 60,
        ends_at=now + 3600,
        eligible_plan_codes=["pro"],
    )
    store.create_promotion_redemption(
        user_id=USER_A,
        promotion_id="promo_used",
        target_plan_code="pro",
        billing_interval="month",
    )
    cases = [
        ("NOPE20", "pro", "not_found"),
        ("PAUSE20", "pro", "paused"),
        ("OLD20", "pro", "expired"),
        ("USED20", "pro", "already_redeemed"),
        ("USED20", "team", "plan_not_supported"),
    ]
    with client:
        csrf = create_session(client)
        headers = {
            "authorization": f"Bearer {token(USER_A)}",
            "origin": ORIGIN,
            "x-csrf-token": csrf,
        }
        responses = [
            client.post(
                "/v1/promotions/validate",
                headers=headers,
                json={"coupon_code": code, "target_plan_code": plan, "billing_interval": "month"},
            )
            for code, plan, _reason in cases
        ]

    assert [response.status_code for response in responses] == [200] * len(cases)
    assert [response.json() for response in responses] == [
        {"valid": False, "reason": reason}
        for _code, _plan, reason in cases
    ]
    with store.connect() as connection:
        audits = connection.execute(
            "SELECT details_json FROM safe_audit_events WHERE event_code = 'promotion_validate_failed'"
        ).fetchall()
    assert len(audits) == len(cases)
    serialized = "\n".join(row["details_json"] for row in audits)
    assert "NOPE20" not in serialized
    assert "PAUSE20" not in serialized


def test_catalog_validation_rejects_missing_current_price(tmp_path: Path) -> None:
    catalog = tmp_path / "catalog.json"
    catalog.write_text(
        """
        {
          "currency": "VND",
          "plans": [
            {
              "code": "free",
              "display_name": "Free",
              "description": "Free",
              "badge_label": null,
              "sort_order": 10,
              "status": "active",
              "feature_title": "Bao gom",
              "features": ["A"],
              "prices": [],
              "entitlements": {
                "questions_per_day": 20,
                "conversations_history_days": 7,
                "priority_queue": false,
                "export_summary": false,
                "law_update_tracking": false,
                "max_context_memories": 0
              }
            },
            {
              "code": "pro",
              "display_name": "Pro",
              "description": "Pro",
              "badge_label": "Goi y",
              "sort_order": 20,
              "status": "active",
              "feature_title": "Them",
              "features": ["B"],
              "prices": [],
              "entitlements": {
                "questions_per_day": 200,
                "conversations_history_days": 365,
                "priority_queue": true,
                "export_summary": true,
                "law_update_tracking": true,
                "max_context_memories": 50
              }
            }
          ]
        }
        """,
        encoding="utf-8",
    )

    with pytest.raises(CommercialCatalogError, match="plan has no prices"):
        load_commercial_catalog(catalog)
