from __future__ import annotations

import json
import uuid
from dataclasses import replace

import httpx
import pytest
from fastapi.testclient import TestClient

from traffic_rag.config import API_HOST
from traffic_rag.integrations.supabase import SupabaseRestClient
from traffic_rag.intake import ORIGINAL_MESSAGE_SLOT, PendingClarification, evaluate_clarification, load_intent_catalog
from traffic_rag.intake.clarification import ClarificationDecisionType
from traffic_rag.query_understanding.rf15_continuation import RF15_PENDING_INTENT, storage_slots
from traffic_rag.repositories.clarification import ClarificationRecord, ClarificationRepository
from traffic_rag.security import ContentCipher

from tests.production.test_be11_chat_history import USER_A, FakeHistory, build_app, token


def test_cataloged_missing_slot_returns_clarification_without_fabricating() -> None:
    catalog = load_intent_catalog()
    decision = evaluate_clarification(
        catalog=catalog,
        message="Xe máy vượt quá tốc độ bị phạt bao nhiêu?",
        message_id=str(uuid.uuid4()),
    )
    assert decision.type == ClarificationDecisionType.NEEDS_CLARIFICATION
    assert decision.intent == "speeding_penalty"
    assert decision.missing_slot == "excess_speed_range"
    assert decision.slots == {"vehicle_type": "motorcycle"}
    assert "km/h" in (decision.question or "")


def test_helmet_penalty_does_not_trigger_speeding_clarification() -> None:
    catalog = load_intent_catalog()
    decision = evaluate_clarification(
        catalog=catalog,
        message="Xe máy không đội mũ bảo hiểm bị xử phạt thế nào?",
        message_id=str(uuid.uuid4()),
    )
    assert decision.type == ClarificationDecisionType.READY
    assert decision.intent is None
    assert decision.reason_code == "uncataloged_pass_through"


def test_red_light_clarification_does_not_ask_for_speed_range() -> None:
    catalog = load_intent_catalog()
    decision = evaluate_clarification(
        catalog=catalog,
        message="V\u01b0\u1ee3t \u0111\u00e8n \u0111\u1ecf b\u1ecb ph\u1ea1t bao nhi\u00eau ti\u1ec1n?",
        message_id=str(uuid.uuid4()),
    )
    assert decision.type == ClarificationDecisionType.NEEDS_CLARIFICATION
    assert decision.intent == "traffic_light_violation"
    assert decision.missing_slot == "vehicle_type"

    follow_up = evaluate_clarification(
        catalog=catalog,
        message="\u00d4 t\u00f4",
        message_id=str(uuid.uuid4()),
        pending=PendingClarification(
            clarification_id=str(uuid.uuid4()),
            intent=decision.intent or "",
            current_slot=decision.missing_slot,
            round_count=decision.round_count,
            collected_slots={
                **decision.slots,
                ORIGINAL_MESSAGE_SLOT: "V\u01b0\u1ee3t \u0111\u00e8n \u0111\u1ecf b\u1ecb ph\u1ea1t bao nhi\u00eau ti\u1ec1n?",
            },
        ),
    )
    assert follow_up.type == ClarificationDecisionType.READY
    assert follow_up.intent == "traffic_light_violation"
    assert follow_up.slots == {"vehicle_type": "car"}
    assert "excess_speed_range" not in follow_up.slots
    assert "V\u01b0\u1ee3t \u0111\u00e8n \u0111\u1ecf" in (follow_up.resolved_query or "")


def test_pending_speeding_clarification_allows_unrelated_new_question() -> None:
    catalog = load_intent_catalog()
    pending = PendingClarification(
        clarification_id=str(uuid.uuid4()),
        intent="speeding_penalty",
        current_slot="excess_speed_range",
        round_count=1,
        collected_slots={"vehicle_type": "motorcycle"},
    )
    decision = evaluate_clarification(
        catalog=catalog,
        message="Xe máy không đội mũ bảo hiểm bị xử phạt thế nào?",
        message_id=str(uuid.uuid4()),
        pending=pending,
    )
    assert decision.type == ClarificationDecisionType.READY
    assert decision.intent is None
    assert decision.reason_code == "uncataloged_pass_through"


def test_pending_reply_merges_slot_and_builds_resolved_query() -> None:
    catalog = load_intent_catalog()
    message_id = str(uuid.uuid4())
    pending = PendingClarification(
        clarification_id=str(uuid.uuid4()),
        intent="speeding_penalty",
        current_slot="excess_speed_range",
        round_count=1,
        collected_slots={"vehicle_type": "motorcycle"},
    )
    decision = evaluate_clarification(
        catalog=catalog,
        message="15 km/h",
        message_id=message_id,
        pending=pending,
    )
    assert decision.type == ClarificationDecisionType.READY
    assert decision.slots["excess_speed_range"] == "from_10_to_20"
    assert "vehicle_type=motorcycle" in (decision.resolved_query or "")


def test_rf15_pending_reply_produces_a_scoped_resume_contract() -> None:
    catalog = load_intent_catalog()
    pending = PendingClarification(
        clarification_id=str(uuid.uuid4()),
        intent=RF15_PENDING_INTENT,
        current_slot="speed_excess_kmh",
        round_count=1,
        collected_slots=storage_slots(
            original_message="toi lai xe may vuot den do va chay qua toc do",
            pending={
                "case_id": "vehicle_motorcycle",
                "issue_id": "issue_2",
                "clarification_key": "rf15.speeding.speed_excess_kmh",
                "missing_slots": ["speed_excess_kmh"],
            },
        ),
    )
    decision = evaluate_clarification(
        catalog=catalog,
        message="toi vuot 25 km/h",
        message_id=str(uuid.uuid4()),
        pending=pending,
    )
    assert decision.type == ClarificationDecisionType.READY
    assert decision.intent == RF15_PENDING_INTENT
    assert decision.slots["__rf15_resume_case_id"] == "vehicle_motorcycle"
    assert decision.slots["__rf15_resume_issue_id"] == "issue_2"


def test_rf15_pending_reply_cancels_safely_after_max_unresolved_rounds() -> None:
    catalog = load_intent_catalog()
    pending = PendingClarification(
        clarification_id=str(uuid.uuid4()),
        intent=RF15_PENDING_INTENT,
        current_slot="speed_excess_kmh",
        round_count=3,
        collected_slots=storage_slots(
            original_message="toi lai xe may vuot toc do",
            pending={
                "case_id": "vehicle_motorcycle",
                "issue_id": "issue_2",
                "clarification_key": "rf15.speeding.speed_excess_kmh",
                "missing_slots": ["speed_excess_kmh"],
            },
        ),
    )

    decision = evaluate_clarification(
        catalog=catalog,
        message="toi khong ro",
        message_id=str(uuid.uuid4()),
        pending=pending,
        max_rounds=3,
    )

    assert decision.type == ClarificationDecisionType.CANCELLED
    assert decision.reason_code == "rf15_pending_max_rounds"
    assert decision.round_count == 3


@pytest.mark.asyncio
async def test_clarification_repository_create_pending_uses_service_rpc_payload() -> None:
    user_id, conversation_id, message_id, clarification_id = (uuid.uuid4() for _ in range(4))

    async def handler(request: httpx.Request) -> httpx.Response:
        assert request.url.path.endswith("/rpc/create_pending_clarification")
        payload = json.loads(request.content)
        assert payload["p_user_id"] == str(user_id)
        assert payload["p_conversation_id"] == str(conversation_id)
        assert payload["p_original_message_id"] == str(message_id)
        assert payload["p_current_slot"] == "vehicle_type"
        return httpx.Response(
            200,
            json=[
                {
                    "clarification_id": str(clarification_id),
                    "user_id": str(user_id),
                    "conversation_id": str(conversation_id),
                    "original_message_id": str(message_id),
                    "intent": "speeding_penalty",
                    "intent_catalog_version": "be15-intake-v1",
                    "collected_slots_ciphertext": "encrypted",
                    "collected_slots_key_version": 1,
                    "missing_slots": ["vehicle_type"],
                    "current_slot": "vehicle_type",
                    "round_count": 1,
                    "status": "pending",
                    "version": 1,
                    "final_request_id": None,
                }
            ],
        )

    client = SupabaseRestClient(
        url="https://example.supabase.co",
        service_role_key="service",
        transport=httpx.MockTransport(handler),
    )
    record = await ClarificationRepository(client).create_pending(
        clarification_id=clarification_id,
        user_id=user_id,
        conversation_id=conversation_id,
        original_message_id=message_id,
        intent="speeding_penalty",
        intent_catalog_version="be15-intake-v1",
        collected_slots_ciphertext="encrypted",
        collected_slots_key_version=1,
        missing_slots=("vehicle_type",),
        current_slot="vehicle_type",
        round_count=1,
        expires_in_seconds=1800,
    )
    assert record.clarification_id == str(clarification_id)


class FakeClarificationRepository:
    def __init__(self) -> None:
        self.records: dict[str, ClarificationRecord] = {}
        self.completed: list[str] = []

    async def get_active_pending(self, *, user_id: str, conversation_id: str):
        for record in self.records.values():
            if (
                record.user_id == user_id
                and record.conversation_id == conversation_id
                and record.status == "pending"
            ):
                return record
        return None

    async def create_pending(self, **kwargs):
        record = ClarificationRecord(
            clarification_id=str(kwargs["clarification_id"]),
            user_id=str(kwargs["user_id"]),
            conversation_id=str(kwargs["conversation_id"]),
            original_message_id=str(kwargs["original_message_id"]),
            intent=str(kwargs["intent"]),
            intent_catalog_version=str(kwargs["intent_catalog_version"]),
            collected_slots_ciphertext=str(kwargs["collected_slots_ciphertext"]),
            collected_slots_key_version=int(kwargs["collected_slots_key_version"]),
            missing_slots=tuple(kwargs["missing_slots"]),
            current_slot=str(kwargs["current_slot"]),
            round_count=int(kwargs["round_count"]),
            status="pending",
            version=1,
        )
        self.records[record.clarification_id] = record
        return record

    async def update_pending(self, **kwargs):
        record = self.records[str(kwargs["clarification_id"])]
        updated = replace(
            record,
            collected_slots_ciphertext=str(kwargs["collected_slots_ciphertext"]),
            collected_slots_key_version=int(kwargs["collected_slots_key_version"]),
            missing_slots=tuple(kwargs["missing_slots"]),
            current_slot=kwargs["current_slot"],
            round_count=int(kwargs["round_count"]),
            status="ready" if not kwargs["missing_slots"] else "pending",
            version=record.version + 1,
        )
        self.records[record.clarification_id] = updated
        return updated

    async def cancel_pending(self, **kwargs):
        record = self.records[str(kwargs["clarification_id"])]
        updated = replace(record, status="cancelled", version=record.version + 1)
        self.records[record.clarification_id] = updated
        return updated

    async def complete_pending(self, **kwargs):
        record = self.records[str(kwargs["clarification_id"])]
        updated = replace(
            record,
            status="completed",
            final_request_id=str(kwargs["final_request_id"]),
            version=record.version + 1,
        )
        self.records[record.clarification_id] = updated
        self.completed.append(record.clarification_id)
        return updated


def _headers(app, csrf: str) -> dict[str, str]:
    return {
        "host": app.state.production.config.api_host,
        "origin": app.state.production.config.allowed_origin,
        "x-csrf-token": csrf,
        "authorization": f"Bearer {token(USER_A)}",
    }


def _csrf(app, client: TestClient) -> str:
    response = client.post(
        "/v1/session",
        headers={
            "host": app.state.production.config.api_host,
            "origin": app.state.production.config.allowed_origin,
        },
        json={"turnstile_token": "test-pass", "action": "chat_session"},
    )
    assert response.status_code == 200
    return response.json()["csrf_token"]


def test_api_missing_slot_returns_needs_clarification_without_provider_call(tmp_path) -> None:
    repo = FakeClarificationRepository()
    app = build_app(tmp_path, FakeHistory(), clarification_repository=repo)
    with TestClient(app, base_url=f"https://{API_HOST}") as client:
        csrf = _csrf(app, client)
        response = client.post(
            "/v1/ask",
            headers=_headers(app, csrf),
            json={"idempotency_key": "clarify-1", "message": "Xe máy vượt tốc độ bị phạt bao nhiêu?"},
        )
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "needs_clarification"
    assert body["clarification"]["slot"] == "excess_speed_range"
    assert app.state.test_provider.calls == []
    counts = app.state.production.store.request_status_counts()
    assert counts["clarification_pending"] == 1


def test_api_clarification_reply_admits_one_resolved_query(tmp_path) -> None:
    repo = FakeClarificationRepository()
    app = build_app(tmp_path, FakeHistory(), clarification_repository=repo)
    with TestClient(app, base_url=f"https://{API_HOST}") as client:
        csrf = _csrf(app, client)
        first = client.post(
            "/v1/ask",
            headers=_headers(app, csrf),
            json={"idempotency_key": "clarify-2", "message": "Xe máy vượt tốc độ bị phạt bao nhiêu?"},
        )
        conversation_id = first.json()["conversation_id"]
        clarification_id = first.json()["clarification"]["clarification_id"]
        second = client.post(
            "/v1/ask",
            headers=_headers(app, csrf),
            json={
                "conversation_id": conversation_id,
                "idempotency_key": "clarify-3",
                "message": "15 km/h",
                "clarification_id": clarification_id,
            },
        )
    assert second.status_code == 202
    assert app.state.test_provider.calls
    assert "from_10_to_20" in app.state.test_provider.calls[0]["prompt"]
    assert repo.completed == [clarification_id]

def test_api_red_light_reply_keeps_original_question_in_resolved_query(tmp_path) -> None:
    repo = FakeClarificationRepository()
    app = build_app(tmp_path, FakeHistory(), clarification_repository=repo)
    with TestClient(app, base_url=f"https://{API_HOST}") as client:
        csrf = _csrf(app, client)
        first = client.post(
            "/v1/ask",
            headers=_headers(app, csrf),
            json={
                "idempotency_key": "clarify-red-light-1",
                "message": "V\u01b0\u1ee3t \u0111\u00e8n \u0111\u1ecf b\u1ecb ph\u1ea1t bao nhi\u00eau ti\u1ec1n?",
            },
        )
        conversation_id = first.json()["conversation_id"]
        clarification_id = first.json()["clarification"]["clarification_id"]
        second = client.post(
            "/v1/ask",
            headers=_headers(app, csrf),
            json={
                "conversation_id": conversation_id,
                "idempotency_key": "clarify-red-light-2",
                "message": "Xe m\u00e1y",
                "clarification_id": clarification_id,
            },
        )
    assert first.status_code == 200
    assert first.json()["clarification"]["intent"] == "traffic_light_violation"
    assert first.json()["clarification"]["slot"] == "vehicle_type"
    assert second.status_code == 202
    assert app.state.test_provider.calls
    assert "V\u01b0\u1ee3t \u0111\u00e8n \u0111\u1ecf" in app.state.test_provider.calls[0]["prompt"]
    assert "vehicle_type=motorcycle" in app.state.test_provider.calls[0]["prompt"]
    assert repo.completed == [clarification_id]
