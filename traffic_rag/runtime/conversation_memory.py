"""BE-14 server-owned conversation context assembly.

This module intentionally starts with deterministic recent-message assembly.
Model-assisted rolling compaction is a later BE-14 slice; until then, the
backend must still own and bound all dialogue context that reaches the model.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any


ALLOWED_ROLES = {"user", "assistant"}
DEFAULT_RECENT_MESSAGE_LIMIT = 6
DEFAULT_CONTEXT_TOKEN_BUDGET = 1_000
MAX_MESSAGE_CHARS = 1_200
SECRET_PATTERNS = (
    re.compile(r"(?i)\b[A-Z0-9_]*(?:API[_-]?KEY|SECRET|TOKEN|JWT|PASSWORD)[A-Z0-9_]*\s*[:=]\s*\S+"),
    re.compile(r"(?i)\bBearer\s+[A-Za-z0-9._~+/=-]+"),
)


@dataclass(frozen=True)
class DialogueMessage:
    role: str
    content: str
    message_id: str | None = None
    sequence_number: int | None = None
    status: str | None = None
    source_verdict: str | None = None


@dataclass(frozen=True)
class AssembledContext:
    messages: tuple[dict[str, Any], ...]
    token_count: int
    covered_until_sequence: int | None
    policy: str = "server_built_recent_messages_v1"
    compaction_status: str = "disabled"


def approx_token_count(value: str) -> int:
    """Small deterministic estimator used only for prompt budgeting."""

    text = str(value or "")
    return max(1, (len(text) + 3) // 4) if text else 0


def sanitize_dialogue_text(value: str, *, max_chars: int = MAX_MESSAGE_CHARS) -> str:
    text = " ".join(str(value or "").replace("\x00", "").split())
    for pattern in SECRET_PATTERNS:
        text = pattern.sub("[redacted]", text)
    return text[:max(0, max_chars)]


def normalize_dialogue_message(row: dict[str, Any]) -> DialogueMessage | None:
    role = str(row.get("role") or "")
    if role not in ALLOWED_ROLES:
        return None
    content = sanitize_dialogue_text(str(row.get("content") or ""))
    if not content:
        return None
    sequence_number = _safe_int(row.get("sequence_number"))
    return DialogueMessage(
        role=role,
        content=content,
        message_id=str(row.get("message_id") or "") or None,
        sequence_number=sequence_number,
        status=str(row.get("status") or "") or None,
        source_verdict=str(row.get("source_verdict") or "") or None,
    )


def assemble_recent_context(
    rows: list[dict[str, Any]],
    *,
    exclude_message_id: str | None = None,
    token_budget: int = DEFAULT_CONTEXT_TOKEN_BUDGET,
    message_limit: int = DEFAULT_RECENT_MESSAGE_LIMIT,
) -> AssembledContext:
    """Return bounded, server-owned recent dialogue context.

    The assembler keeps whole message boundaries, prefers newest server-loaded
    messages, and never includes the current question because that is passed to
    the model separately.
    """

    normalized: list[DialogueMessage] = []
    for row in rows:
        if exclude_message_id and str(row.get("message_id") or "") == exclude_message_id:
            continue
        message = normalize_dialogue_message(row)
        if message is not None:
            normalized.append(message)
    normalized.sort(key=lambda item: (item.sequence_number is None, item.sequence_number or 0, item.message_id or ""))

    selected: list[DialogueMessage] = []
    used = 0
    for message in reversed(normalized):
        if len(selected) >= max(1, message_limit):
            break
        cost = approx_token_count(message.content) + 4
        if selected and used + cost > max(1, token_budget):
            break
        if not selected and cost > max(1, token_budget):
            clipped_chars = max(120, max(1, token_budget) * 4)
            message = DialogueMessage(
                role=message.role,
                content=sanitize_dialogue_text(message.content, max_chars=clipped_chars),
                message_id=message.message_id,
                sequence_number=message.sequence_number,
                status=message.status,
                source_verdict=message.source_verdict,
            )
            cost = approx_token_count(message.content) + 4
        selected.append(message)
        used += cost
    selected.reverse()
    covered = None
    for message in selected:
        if message.sequence_number is not None:
            covered = max(covered or 0, message.sequence_number)
    return AssembledContext(
        messages=tuple(
            {
                "role": message.role,
                "content": message.content,
                "message_id": message.message_id,
                "sequence_number": message.sequence_number,
                "status": message.status,
                "source_verdict": message.source_verdict,
            }
            for message in selected
        ),
        token_count=used,
        covered_until_sequence=covered,
    )


def _safe_int(value: Any) -> int | None:
    try:
        result = int(value)
    except (TypeError, ValueError):
        return None
    return result if result > 0 else None
