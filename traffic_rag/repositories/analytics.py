"""Owner-scoped product analytics persistence for BE-12A."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any
from uuid import UUID

from traffic_rag.integrations.supabase import SupabaseError, SupabaseRestClient
from traffic_rag.repositories.chat_history import _uuid


ALLOWED_FEEDBACK_CATEGORIES = {
    "incorrect",
    "outdated_law",
    "wrong_citation",
    "unclear",
    "irrelevant",
    "helpful",
}


class FeedbackAlreadySubmitted(RuntimeError):
    """The user already has a primary rating for this assistant message."""


def _nonnegative_int(value: Any) -> int:
    try:
        return max(0, int(value or 0))
    except (TypeError, ValueError):
        return 0


@dataclass(frozen=True)
class InteractionUsage:
    user_id: str | UUID
    conversation_id: str | UUID
    request_id: str | UUID
    model_id: str
    response_status: str
    task_role: str = "rag"
    prompt_tokens: int = 0
    output_tokens: int = 0
    cached_tokens: int = 0
    thought_tokens: int = 0
    total_tokens: int = 0
    provider_attempts: int = 0
    latency_ms: int | None = None
    cache_hit: bool = False
    quota_scope: str | None = None
    quota_used: int | None = None
    quota_limit: int | None = None
    estimated_cost: float | None = None

    def rpc_payload(self) -> dict[str, Any]:
        return {
            "p_user_id": _uuid(self.user_id, "user_id"),
            "p_conversation_id": _uuid(self.conversation_id, "conversation_id"),
            "p_request_id": _uuid(self.request_id, "request_id"),
            "p_model_id": str(self.model_id)[:160],
            "p_response_status": str(self.response_status)[:40],
            "p_prompt_tokens": _nonnegative_int(self.prompt_tokens),
            "p_output_tokens": _nonnegative_int(self.output_tokens),
            "p_cached_tokens": _nonnegative_int(self.cached_tokens),
            "p_total_tokens": _nonnegative_int(self.total_tokens),
            "p_thought_tokens": _nonnegative_int(self.thought_tokens),
            "p_provider_attempts": _nonnegative_int(self.provider_attempts),
            "p_task_role": str(self.task_role or "rag")[:80],
            "p_quota_scope": self.quota_scope,
            "p_quota_used": _nonnegative_int(self.quota_used) if self.quota_used is not None else None,
            "p_quota_limit": _nonnegative_int(self.quota_limit) if self.quota_limit is not None else None,
            "p_estimated_cost": self.estimated_cost,
            "p_latency_ms": _nonnegative_int(self.latency_ms) if self.latency_ms is not None else None,
            "p_cache_hit": bool(self.cache_hit),
        }

    def retry_payload(self) -> dict[str, Any]:
        return {
            key[2:]: value
            for key, value in self.rpc_payload().items()
            if key
            not in {
                "p_user_id",
            }
        }


@dataclass(frozen=True)
class FeedbackInput:
    user_id: str | UUID
    message_id: str | UUID | None
    request_id: str | UUID | None
    rating: str
    categories: tuple[str, ...] = ()
    comment_ciphertext: str | None = None
    comment_key_version: int | None = None
    content_expires_at: str | None = None

    def rpc_payload(self) -> dict[str, Any]:
        if self.rating not in {"like", "dislike"}:
            raise ValueError("invalid feedback rating")
        if len(set(self.categories)) != len(self.categories):
            raise ValueError("duplicate feedback categories")
        invalid = [item for item in self.categories if item not in ALLOWED_FEEDBACK_CATEGORIES]
        if invalid:
            raise ValueError("invalid feedback categories")
        if self.message_id is None and self.request_id is None:
            raise ValueError("message_id or request_id is required")
        return {
            "p_user_id": _uuid(self.user_id, "user_id"),
            "p_message_id": _uuid(self.message_id, "message_id") if self.message_id else None,
            "p_request_id": _uuid(self.request_id, "request_id") if self.request_id else None,
            "p_rating": self.rating,
            "p_categories": list(self.categories),
            "p_comment_ciphertext": self.comment_ciphertext,
            "p_comment_key_version": self.comment_key_version,
            "p_content_expires_at": self.content_expires_at,
        }

    def retry_payload(self) -> dict[str, Any]:
        payload = self.rpc_payload()
        payload.pop("p_user_id", None)
        payload["p_has_comment"] = bool(self.comment_ciphertext)
        payload.pop("p_comment_ciphertext", None)
        return {key[2:]: value for key, value in payload.items()}


class AnalyticsRepository:
    """Supabase product analytics repository.

    Service-role access still repeats owner predicates in every RPC payload so
    backend bugs cannot accidentally write cross-owner product data.
    """

    def __init__(self, client: SupabaseRestClient) -> None:
        self.client = client

    async def record_interaction_usage(self, usage: InteractionUsage) -> dict[str, Any]:
        result = await self.client.rpc("record_interaction_usage", usage.rpc_payload())
        if not isinstance(result, list) or not result:
            raise RuntimeError("usage reporting returned no result")
        return result[0]

    async def upsert_feedback(self, feedback: FeedbackInput) -> dict[str, Any]:
        try:
            result = await self.client.rpc("upsert_feedback", feedback.rpc_payload())
        except SupabaseError as exc:
            if exc.error_code == "23505":
                raise FeedbackAlreadySubmitted("feedback already submitted") from exc
            raise
        if not isinstance(result, list) or not result:
            raise RuntimeError("feedback reporting returned no result")
        return result[0]

    async def upsert_feedback_with_memory_lifecycle(
        self,
        feedback: FeedbackInput,
        *,
        conversation_id: str | UUID | None,
        trigger_identity: str,
        target_corpus_fingerprint: str,
        target_verifier_version: str,
    ) -> dict[str, Any]:
        payload = {
            **feedback.rpc_payload(),
            "p_conversation_id": (
                _uuid(conversation_id, "conversation_id") if conversation_id else None
            ),
            "p_trigger_identity": str(trigger_identity)[:128],
            "p_target_corpus_fingerprint": str(target_corpus_fingerprint)[:256],
            "p_target_verifier_version": str(target_verifier_version)[:128],
        }
        try:
            result = await self.client.rpc("upsert_feedback_and_invalidate_memory", payload)
        except SupabaseError as exc:
            if exc.error_code == "23505":
                raise FeedbackAlreadySubmitted("feedback already submitted") from exc
            raise
        if not isinstance(result, dict):
            raise RuntimeError("feedback memory transaction returned no result")
        return result

    async def summary_report(self, *, since: str | None = None, until: str | None = None) -> dict[str, Any]:
        result = await self.client.rpc(
            "summary_report",
            {"p_since": since, "p_until": until},
        )
        if isinstance(result, list):
            return result[0] if result else {}
        return result if isinstance(result, dict) else {}
