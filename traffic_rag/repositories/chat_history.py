"""Owner-scoped conversation and message persistence."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Protocol
from uuid import UUID

from traffic_rag.integrations.supabase import SupabaseRestClient


def _uuid(value: str | UUID, field: str) -> str:
    try:
        return str(UUID(str(value)))
    except (TypeError, ValueError) as exc:
        raise ValueError(f"{field} must be a UUID") from exc


@dataclass(frozen=True)
class FirstMessage:
    idempotency_key: str
    request_id: str | UUID
    message_id: str | UUID
    content_ciphertext: str
    content_key_version: int
    title: str | None = None
    content_expires_at: str | None = None


class ChatHistoryStore(Protocol):
    async def list_conversations(
        self, *, user_id: str | UUID, limit: int = 50, before: str | None = None
    ) -> list[dict[str, Any]]: ...

    async def get_conversation(
        self, *, user_id: str | UUID, conversation_id: str | UUID
    ) -> dict[str, Any] | None: ...

    async def rename_conversation(
        self, *, user_id: str | UUID, conversation_id: str | UUID, title: str
    ) -> dict[str, Any] | None: ...

    async def delete_conversation(
        self, *, user_id: str | UUID, conversation_id: str | UUID
    ) -> bool: ...

    async def list_messages(
        self, *, user_id: str | UUID, conversation_id: str | UUID, limit: int = 200
    ) -> list[dict[str, Any]]: ...

    async def begin_ask(
        self,
        *,
        user_id: str | UUID,
        conversation_id: str | UUID,
        create_conversation: bool,
        message: FirstMessage,
    ) -> dict[str, Any]: ...

    async def append_message(
        self,
        *,
        user_id: str | UUID,
        conversation_id: str | UUID,
        message_id: str | UUID,
        role: str,
        content_ciphertext: str,
        content_key_version: int,
        status: str,
        request_id: str | UUID | None = None,
        model_id: str | None = None,
        task_role: str | None = None,
        source_verdict: str | None = None,
        citation_ids: list[str] | None = None,
        content_expires_at: str | None = None,
    ) -> dict[str, Any]: ...


class ChatHistoryRepository:
    """All methods require the authenticated owner ID explicitly.

    The SQL functions also repeat the owner check, even though production uses
    RLS, because service-role requests bypass RLS.
    """

    def __init__(self, client: SupabaseRestClient) -> None:
        self.client = client

    async def list_conversations(
        self, *, user_id: str | UUID, limit: int = 50, before: str | None = None
    ) -> list[dict[str, Any]]:
        owner = _uuid(user_id, "user_id")
        limit = max(1, min(limit, 100))
        params = {
            "user_id": self.client.eq(owner),
            "deleted_at": "is.null",
            "select": "conversation_id,title,created_at,updated_at",
            "order": "updated_at.desc,conversation_id.desc",
            "limit": str(limit),
        }
        if before:
            params["updated_at"] = f"lt.{before}"
        result = await self.client.request("GET", "conversations", params=params)
        return result if isinstance(result, list) else []

    async def get_conversation(
        self, *, user_id: str | UUID, conversation_id: str | UUID
    ) -> dict[str, Any] | None:
        owner = _uuid(user_id, "user_id")
        conversation = _uuid(conversation_id, "conversation_id")
        result = await self.client.request(
            "GET",
            "conversations",
            params={
                "user_id": self.client.eq(owner),
                "conversation_id": self.client.eq(conversation),
                "deleted_at": "is.null",
                "select": "conversation_id,title,created_at,updated_at",
                "limit": "1",
            },
        )
        return result[0] if isinstance(result, list) and result else None

    async def rename_conversation(
        self, *, user_id: str | UUID, conversation_id: str | UUID, title: str
    ) -> dict[str, Any] | None:
        owner = _uuid(user_id, "user_id")
        conversation = _uuid(conversation_id, "conversation_id")
        title = title.strip()
        if not title or len(title) > 160:
            raise ValueError("title must contain 1-160 characters")
        result = await self.client.request(
            "PATCH",
            "conversations",
            params={
                "user_id": self.client.eq(owner),
                "conversation_id": self.client.eq(conversation),
                "deleted_at": "is.null",
            },
            json={"title": title},
            prefer="return=representation",
        )
        return result[0] if isinstance(result, list) and result else None

    async def delete_conversation(
        self, *, user_id: str | UUID, conversation_id: str | UUID
    ) -> bool:
        result = await self.client.rpc(
            "tombstone_owned_conversation",
            {
                "p_user_id": _uuid(user_id, "user_id"),
                "p_conversation_id": _uuid(conversation_id, "conversation_id"),
            },
        )
        return bool(result)

    async def list_messages(
        self, *, user_id: str | UUID, conversation_id: str | UUID, limit: int = 200
    ) -> list[dict[str, Any]]:
        owner = _uuid(user_id, "user_id")
        conversation = _uuid(conversation_id, "conversation_id")
        result = await self.client.request(
            "GET",
            "messages",
            params={
                "user_id": self.client.eq(owner),
                "conversation_id": self.client.eq(conversation),
                "select": (
                    "message_id,conversation_id,request_id,role,content_ciphertext,"
                    "content_key_version,status,model_id,task_role,source_verdict,"
                    "citation_ids,sequence_number,created_at,content_expires_at"
                ),
                "order": "sequence_number.asc,created_at.asc,message_id.asc",
                "limit": str(max(1, min(limit, 500))),
            },
        )
        return result if isinstance(result, list) else []

    async def create_with_first_message(
        self, *, user_id: str | UUID, message: FirstMessage
    ) -> dict[str, Any]:
        key = message.idempotency_key.strip()
        if not key or len(key) > 128:
            raise ValueError("idempotency_key must contain 1-128 characters")
        result = await self.client.rpc(
            "create_conversation_with_first_message",
            {
                "p_user_id": _uuid(user_id, "user_id"),
                "p_idempotency_key": key,
                "p_request_id": _uuid(message.request_id, "request_id"),
                "p_message_id": _uuid(message.message_id, "message_id"),
                "p_content_ciphertext": message.content_ciphertext,
                "p_content_key_version": message.content_key_version,
                "p_title": message.title,
                "p_content_expires_at": message.content_expires_at,
            },
        )
        if not isinstance(result, list) or not result:
            raise RuntimeError("conversation transaction returned no result")
        return result[0]

    async def begin_ask(
        self,
        *,
        user_id: str | UUID,
        conversation_id: str | UUID,
        create_conversation: bool,
        message: FirstMessage,
    ) -> dict[str, Any]:
        key = message.idempotency_key.strip()
        if not key or len(key) > 128:
            raise ValueError("idempotency_key must contain 1-128 characters")
        result = await self.client.rpc(
            "begin_owned_ask",
            {
                "p_user_id": _uuid(user_id, "user_id"),
                "p_conversation_id": _uuid(conversation_id, "conversation_id"),
                "p_create_conversation": bool(create_conversation),
                "p_idempotency_key": key,
                "p_request_id": _uuid(message.request_id, "request_id"),
                "p_message_id": _uuid(message.message_id, "message_id"),
                "p_content_ciphertext": message.content_ciphertext,
                "p_content_key_version": message.content_key_version,
                "p_title": message.title,
                "p_content_expires_at": message.content_expires_at,
            },
        )
        if not isinstance(result, list) or not result:
            raise RuntimeError("ask transaction returned no result")
        return result[0]

    async def append_message(
        self,
        *,
        user_id: str | UUID,
        conversation_id: str | UUID,
        message_id: str | UUID,
        role: str,
        content_ciphertext: str,
        content_key_version: int,
        status: str,
        request_id: str | UUID | None = None,
        model_id: str | None = None,
        task_role: str | None = None,
        source_verdict: str | None = None,
        citation_ids: list[str] | None = None,
        content_expires_at: str | None = None,
    ) -> dict[str, Any]:
        if role not in {"user", "assistant"}:
            raise ValueError("invalid message role")
        result = await self.client.rpc(
            "append_owned_message",
            {
                "p_user_id": _uuid(user_id, "user_id"),
                "p_conversation_id": _uuid(conversation_id, "conversation_id"),
                "p_message_id": _uuid(message_id, "message_id"),
                "p_request_id": _uuid(request_id, "request_id") if request_id else None,
                "p_role": role,
                "p_content_ciphertext": content_ciphertext,
                "p_content_key_version": content_key_version,
                "p_status": status,
                "p_model_id": model_id,
                "p_task_role": task_role,
                "p_source_verdict": source_verdict,
                "p_citation_ids": citation_ids or [],
                "p_content_expires_at": content_expires_at,
            },
        )
        if not isinstance(result, list) or not result:
            raise RuntimeError("message transaction returned no result")
        return result[0]
