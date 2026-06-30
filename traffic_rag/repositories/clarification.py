"""Typed owner-scoped clarification persistence."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any
from uuid import UUID

from traffic_rag.integrations.supabase import SupabaseError, SupabaseRestClient
from traffic_rag.repositories.chat_history import _uuid
from traffic_rag.repositories.conversation_memory import _bounded, _one


class ClarificationConflict(SupabaseError):
    """A retryable clarification version/idempotency conflict."""


@dataclass(frozen=True)
class ClarificationRecord:
    clarification_id: str
    user_id: str
    conversation_id: str
    original_message_id: str
    intent: str
    intent_catalog_version: str
    collected_slots_ciphertext: str
    collected_slots_key_version: int
    missing_slots: tuple[str, ...]
    current_slot: str | None
    round_count: int
    status: str
    version: int
    final_request_id: str | None = None

    @classmethod
    def from_row(cls, row: dict[str, Any]) -> "ClarificationRecord":
        return cls(
            clarification_id=str(row["clarification_id"]),
            user_id=str(row["user_id"]),
            conversation_id=str(row["conversation_id"]),
            original_message_id=str(row["original_message_id"]),
            intent=str(row["intent"]),
            intent_catalog_version=str(row["intent_catalog_version"]),
            collected_slots_ciphertext=str(row["collected_slots_ciphertext"]),
            collected_slots_key_version=int(row["collected_slots_key_version"]),
            missing_slots=tuple(str(item) for item in (row.get("missing_slots") or ())),
            current_slot=(None if row.get("current_slot") is None else str(row["current_slot"])),
            round_count=int(row.get("round_count", 0)),
            status=str(row["status"]),
            version=int(row.get("version", 1)),
            final_request_id=(None if row.get("final_request_id") is None else str(row["final_request_id"])),
        )


class ClarificationRepository:
    def __init__(self, client: SupabaseRestClient) -> None:
        self.client = client

    async def get_active_pending(
        self, *, user_id: str | UUID, conversation_id: str | UUID
    ) -> ClarificationRecord | None:
        result = await self.client.request(
            "GET",
            "pending_clarifications",
            params={
                "user_id": self.client.eq(_uuid(user_id, "user_id")),
                "conversation_id": self.client.eq(_uuid(conversation_id, "conversation_id")),
                "status": self.client.eq("pending"),
                "select": (
                    "clarification_id,user_id,conversation_id,original_message_id,final_request_id,"
                    "intent,intent_catalog_version,collected_slots_ciphertext,collected_slots_key_version,"
                    "missing_slots,current_slot,round_count,status,version,created_at,updated_at,expires_at"
                ),
                "limit": "1",
            },
        )
        return ClarificationRecord.from_row(result[0]) if isinstance(result, list) and result else None

    async def create_pending(
        self,
        *,
        clarification_id: str | UUID,
        user_id: str | UUID,
        conversation_id: str | UUID,
        original_message_id: str | UUID,
        intent: str,
        intent_catalog_version: str,
        collected_slots_ciphertext: str,
        collected_slots_key_version: int,
        missing_slots: tuple[str, ...],
        current_slot: str,
        round_count: int,
        expires_in_seconds: int,
    ) -> ClarificationRecord:
        return await self._record_rpc(
            "create_pending_clarification",
            {
                "p_clarification_id": _uuid(clarification_id, "clarification_id"),
                "p_user_id": _uuid(user_id, "user_id"),
                "p_conversation_id": _uuid(conversation_id, "conversation_id"),
                "p_original_message_id": _uuid(original_message_id, "original_message_id"),
                "p_intent": _bounded(intent, "intent", 128),
                "p_intent_catalog_version": _bounded(intent_catalog_version, "intent_catalog_version", 128),
                "p_collected_slots_ciphertext": collected_slots_ciphertext,
                "p_collected_slots_key_version": max(1, int(collected_slots_key_version)),
                "p_missing_slots": [_bounded(slot, "missing_slot", 128) for slot in missing_slots],
                "p_current_slot": _bounded(current_slot, "current_slot", 128),
                "p_round_count": max(1, int(round_count)),
                "p_expires_in_seconds": min(86_400, max(60, int(expires_in_seconds))),
            },
        )

    async def update_pending(
        self,
        *,
        clarification_id: str | UUID,
        user_id: str | UUID,
        conversation_id: str | UUID,
        expected_version: int,
        collected_slots_ciphertext: str,
        collected_slots_key_version: int,
        missing_slots: tuple[str, ...],
        current_slot: str | None,
        round_count: int,
    ) -> ClarificationRecord:
        return await self._record_rpc(
            "answer_pending_clarification",
            {
                "p_clarification_id": _uuid(clarification_id, "clarification_id"),
                "p_user_id": _uuid(user_id, "user_id"),
                "p_conversation_id": _uuid(conversation_id, "conversation_id"),
                "p_expected_version": max(1, int(expected_version)),
                "p_collected_slots_ciphertext": collected_slots_ciphertext,
                "p_collected_slots_key_version": max(1, int(collected_slots_key_version)),
                "p_missing_slots": [_bounded(slot, "missing_slot", 128) for slot in missing_slots],
                "p_current_slot": None if current_slot is None else _bounded(current_slot, "current_slot", 128),
                "p_round_count": max(1, int(round_count)),
            },
        )

    async def cancel_pending(
        self, *, clarification_id: str | UUID, user_id: str | UUID, conversation_id: str | UUID
    ) -> ClarificationRecord:
        return await self._record_rpc(
            "cancel_pending_clarification",
            {
                "p_clarification_id": _uuid(clarification_id, "clarification_id"),
                "p_user_id": _uuid(user_id, "user_id"),
                "p_conversation_id": _uuid(conversation_id, "conversation_id"),
            },
        )

    async def complete_pending(
        self,
        *,
        clarification_id: str | UUID,
        user_id: str | UUID,
        conversation_id: str | UUID,
        final_request_id: str | UUID,
    ) -> ClarificationRecord:
        return await self._record_rpc(
            "complete_pending_clarification",
            {
                "p_clarification_id": _uuid(clarification_id, "clarification_id"),
                "p_user_id": _uuid(user_id, "user_id"),
                "p_conversation_id": _uuid(conversation_id, "conversation_id"),
                "p_final_request_id": _uuid(final_request_id, "final_request_id"),
            },
        )

    async def expire_pending(self, *, max_age_seconds: int = 86_400) -> int:
        result = await self.client.rpc(
            "expire_pending_clarifications",
            {"p_max_age_seconds": max(60, int(max_age_seconds))},
        )
        return int(result or 0)

    async def _record_rpc(self, function: str, payload: dict[str, Any]) -> ClarificationRecord:
        try:
            result = await self.client.rpc(function, payload)
        except SupabaseError as exc:
            if exc.status_code == 409 or exc.error_code in {"40001", "23505"}:
                raise ClarificationConflict(
                    str(exc),
                    status_code=exc.status_code,
                    error_code=exc.error_code,
                ) from exc
            raise
        return ClarificationRecord.from_row(_one(result, "clarification transaction"))
