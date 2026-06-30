"""Typed owner-scoped conversation-memory persistence."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Literal
from uuid import UUID

from traffic_rag.integrations.supabase import SupabaseError, SupabaseRestClient
from traffic_rag.repositories.chat_history import _uuid

MemoryWriteMode = Literal["append", "rebuild"]


class ConversationMemoryConflict(SupabaseError):
    """A retryable memory head, invalidation-generation, or lease conflict."""


@dataclass(frozen=True)
class ConversationMemoryWrite:
    memory_id: str | UUID
    user_id: str | UUID
    conversation_id: str | UUID
    compactor_version: str
    source_corpus_fingerprint: str
    covered_from_sequence: int
    covered_until_sequence: int
    memory_ciphertext: str
    memory_key_version: int
    memory_token_count: int
    source_links: tuple[Any, ...]
    source_verifier_version: str = "legacy-unknown"
    mode: MemoryWriteMode = "append"
    expected_head_id: str | UUID | None = None
    expected_head_version: int | None = None
    expected_invalidation_generation: int = 0
    # BE-14B compatibility. New callers should use expected_head_version.
    expected_previous_version: int | None = None

    def rpc_payload(self) -> dict[str, Any]:
        expected_version = (
            self.expected_head_version
            if self.expected_head_version is not None
            else self.expected_previous_version
        )
        return {
            "p_memory_id": _uuid(self.memory_id, "memory_id"),
            "p_user_id": _uuid(self.user_id, "user_id"),
            "p_conversation_id": _uuid(self.conversation_id, "conversation_id"),
            "p_mode": _bounded(self.mode, "mode", 7),
            "p_compactor_version": _bounded(self.compactor_version, "compactor_version", 128),
            "p_source_corpus_fingerprint": _bounded(
                self.source_corpus_fingerprint, "source_corpus_fingerprint", 256
            ),
            "p_source_verifier_version": _bounded(
                self.source_verifier_version, "source_verifier_version", 128
            ),
            "p_covered_from_sequence": max(1, int(self.covered_from_sequence)),
            "p_covered_until_sequence": max(1, int(self.covered_until_sequence)),
            "p_memory_ciphertext": self.memory_ciphertext,
            "p_memory_key_version": max(1, int(self.memory_key_version)),
            "p_memory_token_count": max(0, int(self.memory_token_count)),
            "p_expected_head_id": (
                None if self.expected_head_id is None else _uuid(self.expected_head_id, "expected_head_id")
            ),
            "p_expected_head_version": (
                None if expected_version is None else max(1, int(expected_version))
            ),
            "p_expected_invalidation_generation": max(
                0, int(self.expected_invalidation_generation)
            ),
            "p_source_links": [_link_payload(link) for link in self.source_links],
        }


@dataclass(frozen=True)
class MemoryRebuildJob:
    job_id: str
    user_id: str
    conversation_id: str
    trigger_kind: str
    trigger_identity: str
    target_corpus_fingerprint: str
    target_verifier_version: str
    invalidation_generation: int
    status: str
    attempts: int
    lease_owner: str | None = None
    base_memory_id: str | None = None
    base_memory_version: int | None = None
    last_error_code: str | None = None

    @classmethod
    def from_row(cls, row: dict[str, Any]) -> "MemoryRebuildJob":
        return cls(
            job_id=str(row["job_id"]),
            user_id=str(row["user_id"]),
            conversation_id=str(row["conversation_id"]),
            trigger_kind=str(row["trigger_kind"]),
            trigger_identity=str(row["trigger_identity"]),
            target_corpus_fingerprint=str(row["target_corpus_fingerprint"]),
            target_verifier_version=str(row["target_verifier_version"]),
            invalidation_generation=int(row.get("invalidation_generation", 0)),
            status=str(row["status"]),
            attempts=int(row.get("attempts", 0)),
            lease_owner=_optional_str(row.get("lease_owner")),
            base_memory_id=_optional_str(row.get("base_memory_id")),
            base_memory_version=(
                None if row.get("base_memory_version") is None else int(row["base_memory_version"])
            ),
            last_error_code=_optional_str(row.get("last_error_code")),
        )


class ConversationMemoryRepository:
    def __init__(self, client: SupabaseRestClient) -> None:
        self.client = client

    async def get_active_memory(
        self, *, user_id: str | UUID, conversation_id: str | UUID
    ) -> dict[str, Any] | None:
        result = await self.client.request(
            "GET",
            "conversation_memories",
            params={
                "user_id": self.client.eq(_uuid(user_id, "user_id")),
                "conversation_id": self.client.eq(_uuid(conversation_id, "conversation_id")),
                "status": self.client.eq("active"),
                "select": (
                    "memory_id,conversation_id,user_id,memory_version,compactor_version,"
                    "source_corpus_fingerprint,source_verifier_version,covered_from_sequence,"
                    "covered_until_sequence,memory_ciphertext,memory_key_version,"
                    "memory_token_count,status,stale_reason,invalidated_at,created_at"
                ),
                "limit": "1",
            },
        )
        return result[0] if isinstance(result, list) and result else None

    async def get_latest_memory(
        self, *, user_id: str | UUID, conversation_id: str | UUID
    ) -> dict[str, Any] | None:
        rows = await self.get_memory_versions(
            user_id=user_id, conversation_id=conversation_id, limit=1
        )
        return rows[0] if rows else None

    async def get_memory_versions(
        self,
        *,
        user_id: str | UUID,
        conversation_id: str | UUID,
        limit: int = 5,
    ) -> tuple[dict[str, Any], ...]:
        result = await self.client.request(
            "GET",
            "conversation_memories",
            params={
                "user_id": self.client.eq(_uuid(user_id, "user_id")),
                "conversation_id": self.client.eq(_uuid(conversation_id, "conversation_id")),
                "select": (
                    "memory_id,conversation_id,user_id,memory_version,compactor_version,"
                    "source_corpus_fingerprint,source_verifier_version,covered_from_sequence,"
                    "covered_until_sequence,memory_ciphertext,memory_key_version,"
                    "memory_token_count,status,stale_reason,invalidated_at,created_at"
                ),
                "order": "memory_version.desc",
                "limit": str(min(100, max(1, int(limit)))),
            },
        )
        return tuple(result) if isinstance(result, list) else ()

    async def list_active_invalidations(
        self, *, user_id: str | UUID, conversation_id: str | UUID
    ) -> tuple[dict[str, Any], ...]:
        result = await self.client.request(
            "GET",
            "conversation_memory_invalidations",
            params={
                "user_id": self.client.eq(_uuid(user_id, "user_id")),
                "conversation_id": self.client.eq(_uuid(conversation_id, "conversation_id")),
                "active": self.client.eq("true"),
                "select": (
                    "invalidation_id,user_id,conversation_id,source_message_id,"
                    "reason,generation,created_at"
                ),
                "order": "generation.asc",
                "limit": "100",
            },
        )
        return tuple(result) if isinstance(result, list) else ()

    async def write_memory(self, memory: ConversationMemoryWrite) -> dict[str, Any]:
        result = await self._rpc("write_owned_conversation_memory_v2", memory.rpc_payload())
        return _one(result, "conversation memory transaction")

    async def invalidate_source_and_enqueue_rebuild(
        self,
        *,
        user_id: str | UUID,
        conversation_id: str | UUID,
        source_message_id: str | UUID,
        reason: str,
        trigger_identity: str,
        target_corpus_fingerprint: str,
        target_verifier_version: str,
    ) -> MemoryRebuildJob:
        result = await self._rpc(
            "invalidate_memory_source_and_enqueue_rebuild",
            {
                "p_user_id": _uuid(user_id, "user_id"),
                "p_conversation_id": _uuid(conversation_id, "conversation_id"),
                "p_source_message_id": _uuid(source_message_id, "source_message_id"),
                "p_reason": _bounded(reason, "reason", 64),
                "p_trigger_identity": _bounded(trigger_identity, "trigger_identity", 128),
                "p_target_corpus_fingerprint": _bounded(
                    target_corpus_fingerprint, "target_corpus_fingerprint", 256
                ),
                "p_target_verifier_version": _bounded(
                    target_verifier_version, "target_verifier_version", 128
                ),
            },
        )
        return MemoryRebuildJob.from_row(_one(result, "memory invalidation"))

    async def enqueue_stale_rebuild(
        self,
        *,
        user_id: str | UUID,
        conversation_id: str | UUID,
        memory_id: str | UUID,
        memory_version: int,
        stale_reason: str,
        idempotency_key: str,
        target_corpus_fingerprint: str,
        target_verifier_version: str,
    ) -> MemoryRebuildJob:
        result = await self._rpc(
            "enqueue_stale_memory_rebuild",
            {
                "p_user_id": _uuid(user_id, "user_id"),
                "p_conversation_id": _uuid(conversation_id, "conversation_id"),
                "p_memory_id": _uuid(memory_id, "memory_id"),
                "p_memory_version": max(1, int(memory_version)),
                "p_stale_reason": _bounded(stale_reason, "stale_reason", 64),
                "p_idempotency_key": _bounded(idempotency_key, "idempotency_key", 128),
                "p_target_corpus_fingerprint": _bounded(
                    target_corpus_fingerprint, "target_corpus_fingerprint", 256
                ),
                "p_target_verifier_version": _bounded(
                    target_verifier_version, "target_verifier_version", 128
                ),
            },
        )
        return MemoryRebuildJob.from_row(_one(result, "stale memory enqueue"))

    async def claim_rebuild_jobs(
        self, *, lease_owner: str, limit: int = 10, lease_seconds: int = 60
    ) -> tuple[MemoryRebuildJob, ...]:
        result = await self._rpc(
            "claim_memory_rebuild_jobs",
            {
                "p_lease_owner": _bounded(lease_owner, "lease_owner", 128),
                "p_limit": min(100, max(1, int(limit))),
                "p_lease_seconds": min(3600, max(5, int(lease_seconds))),
            },
        )
        rows = result if isinstance(result, list) else []
        return tuple(MemoryRebuildJob.from_row(row) for row in rows)

    async def complete_rebuild_job(
        self, *, job_id: str | UUID, lease_owner: str
    ) -> MemoryRebuildJob:
        result = await self._rpc(
            "complete_memory_rebuild_job",
            {
                "p_job_id": _uuid(job_id, "job_id"),
                "p_lease_owner": _bounded(lease_owner, "lease_owner", 128),
            },
        )
        return MemoryRebuildJob.from_row(_one(result, "memory job completion"))

    async def fail_rebuild_job(
        self,
        *,
        job_id: str | UUID,
        lease_owner: str,
        error_code: str,
        retryable: bool,
        max_attempts: int = 3,
        retry_delay_seconds: int = 30,
    ) -> MemoryRebuildJob:
        result = await self._rpc(
            "fail_memory_rebuild_job",
            {
                "p_job_id": _uuid(job_id, "job_id"),
                "p_lease_owner": _bounded(lease_owner, "lease_owner", 128),
                "p_error_code": _bounded(error_code, "error_code", 64),
                "p_retryable": bool(retryable),
                "p_max_attempts": min(10, max(1, int(max_attempts))),
                "p_retry_delay_seconds": min(86400, max(1, int(retry_delay_seconds))),
            },
        )
        return MemoryRebuildJob.from_row(_one(result, "memory job failure"))

    async def purge_expired_checkpoints(
        self, *, keep_count: int = 5, max_age_days: int = 30, limit: int = 500
    ) -> int:
        result = await self._rpc(
            "purge_expired_memory_checkpoints",
            {
                "p_keep_count": min(100, max(1, int(keep_count))),
                "p_max_age_days": min(3650, max(1, int(max_age_days))),
                "p_limit": min(5000, max(1, int(limit))),
            },
        )
        return int(result or 0)

    async def _rpc(self, function: str, payload: dict[str, Any]) -> Any:
        try:
            return await self.client.rpc(function, payload)
        except SupabaseError as exc:
            if exc.error_code == "40001":
                raise ConversationMemoryConflict(
                    "conversation memory state changed",
                    status_code=exc.status_code,
                    error_code=exc.error_code,
                ) from exc
            raise


def _one(result: Any, operation: str) -> dict[str, Any]:
    if not isinstance(result, list) or not result or not isinstance(result[0], dict):
        raise RuntimeError(f"{operation} returned no result")
    return result[0]


def _bounded(value: str, field: str, maximum: int) -> str:
    text = str(value)
    if not text or len(text) > maximum:
        raise ValueError(f"{field} must contain 1-{maximum} characters")
    return text


def _optional_str(value: Any) -> str | None:
    return None if value is None else str(value)


def _link_payload(link: Any) -> dict[str, str]:
    if isinstance(link, dict):
        message_id = link.get("source_message_id")
        relation = str(link.get("relation") or "")
    else:
        message_id, relation = link
    return {
        "source_message_id": _uuid(message_id, "source_message_id"),
        "relation": _bounded(str(relation), "relation", 64),
    }
