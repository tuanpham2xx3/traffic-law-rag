from __future__ import annotations

import copy
import json
import time
from pathlib import Path

import jwt
import pytest
from fastapi.testclient import TestClient

from traffic_rag.api import create_app
from traffic_rag.auth.security import SupabaseJWTVerifier, TurnstileVerifier
from traffic_rag.commercial import CommercialCatalogError, load_commercial_catalog
from traffic_rag.config import API_HOST, PUBLIC_HOST, ProductionConfig
from traffic_rag.queue.service import AdmissionQueue, QueuedRequest


JWT_SECRET = "test-commercial-jwt-secret-that-is-long-enough"


class ReadyRuntime:
    ready = True

    def warm(self) -> None:
        self.ready = True

    def health(self) -> dict[str, bool]:
        return {"ready": True}

    def answer(self, payload: dict) -> dict:
        return {"ok": True, "answer": "ok", "citations": []}


def _catalog_payload() -> dict:
    return {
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
                "entitlements": _entitlements(),
            },
            {
                "code": "pro",
                "display_name": "Pro",
                "description": "Frequent use.",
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
                    **_entitlements(),
                    "questions_per_day": 200,
                    "conversations_history_days": 365,
                    "priority_queue": True,
                    "export_summary": True,
                    "law_update_tracking": True,
                    "max_context_memories": 50,
                },
            },
        ],
    }


def _entitlements() -> dict:
    return {
        "questions_per_day": 20,
        "conversations_history_days": 7,
        "priority_queue": False,
        "export_summary": False,
        "law_update_tracking": False,
        "max_context_memories": 0,
    }


def _write_catalog(tmp_path: Path, payload: dict) -> Path:
    path = tmp_path / "catalog.json"
    path.write_text(json.dumps(payload), encoding="utf-8")
    return path


def _token(user_id: str = "00000000-0000-4000-8000-000000000017") -> str:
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


def _client(tmp_path: Path, catalog_path: Path) -> TestClient:
    config = ProductionConfig(
        sqlite_path=tmp_path / "runtime.sqlite3",
        commercial_catalog_path=catalog_path,
    )
    app = create_app(
        config=config,
        runtime=ReadyRuntime(),
        session_secret="x" * 40,
        turnstile=TurnstileVerifier(test_mode=True),
        user_auth=SupabaseJWTVerifier(
            issuer="https://example.supabase.co/auth/v1",
            audience="authenticated",
            jwks_url="https://example.supabase.co/auth/v1/.well-known/jwks.json",
            test_secret=JWT_SECRET,
        ),
    )
    return TestClient(app, base_url=f"https://{API_HOST}")


def test_catalog_filters_active_plans_and_returns_stable_public_shape(tmp_path: Path) -> None:
    payload = _catalog_payload()
    hidden = copy.deepcopy(payload["plans"][1])
    hidden["code"] = "hidden"
    hidden["status"] = "hidden"
    hidden["sort_order"] = 5
    payload["plans"].append(hidden)

    catalog = load_commercial_catalog(_write_catalog(tmp_path, payload))
    public = catalog.public_catalog()

    assert public["currency"] == "VND"
    assert public["cache"]["version"].startswith("plans-")
    assert [plan["code"] for plan in public["plans"]] == ["free", "pro"]
    pro = public["plans"][1]
    assert pro["price"] == {
        "amount_minor": 99000,
        "currency": "VND",
        "billing_interval": "month",
        "display": "99.000d",
        "display_suffix": "/ thang",
        "tax_included": True,
    }
    assert "entitlements" not in pro


@pytest.mark.parametrize(
    ("mutate", "message"),
    [
        (lambda payload: payload["plans"].append(copy.deepcopy(payload["plans"][0])), "duplicate plan code"),
        (lambda payload: payload["plans"][0]["entitlements"].pop("questions_per_day"), "invalid entitlement keys"),
        (lambda payload: payload["plans"][1]["prices"].clear(), "plan has no prices"),
    ],
)
def test_catalog_validation_fails_fast(tmp_path: Path, mutate, message: str) -> None:
    payload = _catalog_payload()
    mutate(payload)
    with pytest.raises(CommercialCatalogError, match=message):
        load_commercial_catalog(_write_catalog(tmp_path, payload))


def test_public_plans_api_and_authenticated_account_plan(tmp_path: Path) -> None:
    catalog_path = _write_catalog(tmp_path, _catalog_payload())
    with _client(tmp_path, catalog_path) as client:
        plans = client.get("/v1/plans")
        account = client.get(
            "/v1/account/plan",
            headers={"authorization": f"Bearer {_token()}"},
        )
        unauthorized = client.get("/v1/account/plan")

    assert plans.status_code == 200
    assert [plan["code"] for plan in plans.json()["plans"]] == ["free", "pro"]
    assert account.status_code == 200
    assert account.json()["current_plan_code"] == "free"
    assert account.json()["entitlements"]["questions_per_day"] == 20
    assert account.json()["eligible_promotions"] == []
    assert unauthorized.status_code == 401


def test_entitlement_resolver_falls_back_to_free_for_unknown_plan(tmp_path: Path) -> None:
    catalog = load_commercial_catalog(_write_catalog(tmp_path, _catalog_payload()))

    assert catalog.entitlements_for_plan("free")["questions_per_day"] == 20
    assert catalog.entitlements_for_plan("pro")["priority_queue"] is True
    assert catalog.entitlements_for_plan("missing") == catalog.entitlements_for_plan("free")


@pytest.mark.asyncio
async def test_priority_queue_entitlement_dequeues_priority_requests_first() -> None:
    queue = AdmissionQueue(capacity=3, max_wait_seconds=20)
    await queue.admit(QueuedRequest(request_id="free-1", session_hash="s1", payload={}, created_at=1.0, priority=100))
    await queue.admit(QueuedRequest(request_id="pro-1", session_hash="s2", payload={}, created_at=2.0, priority=0))
    await queue.admit(QueuedRequest(request_id="free-2", session_hash="s3", payload={}, created_at=3.0, priority=100))

    assert (await queue.next()).request_id == "pro-1"
    queue.task_done()
    assert (await queue.next()).request_id == "free-1"
    queue.task_done()
    assert (await queue.next()).request_id == "free-2"
    queue.task_done()


def test_plan_routes_are_api_host_only(tmp_path: Path) -> None:
    catalog_path = _write_catalog(tmp_path, _catalog_payload())
    with _client(tmp_path, catalog_path) as client:
        public_host = client.get("/v1/plans", headers={"host": PUBLIC_HOST})
        unknown_host = client.get("/v1/plans", headers={"host": "evil.example"})

    assert public_host.status_code == 404
    assert unknown_host.status_code == 404
