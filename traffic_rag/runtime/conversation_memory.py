"""BE-14 server-owned conversation context and deterministic memory."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from typing import Any


ALLOWED_ROLES = {"user", "assistant", "memory"}
DEFAULT_RECENT_MESSAGE_LIMIT = 6
DEFAULT_CONTEXT_TOKEN_BUDGET = 1_000
DEFAULT_MEMORY_TOKEN_BUDGET = 800
DEFAULT_COMPACTION_MESSAGE_THRESHOLD = 8
DEFAULT_COMPACTION_TOKEN_THRESHOLD = 900
COMPACTOR_VERSION = "deterministic-memory-v1"
MAX_MESSAGE_CHARS = 1_200
MAX_MEMORY_ITEM_CHARS = 360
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
class ActiveMemory:
    memory_id: str
    memory_version: int
    covered_from_sequence: int
    covered_until_sequence: int
    status: str
    payload: dict[str, Any]
    token_count: int


@dataclass(frozen=True)
class AssembledContext:
    messages: tuple[dict[str, Any], ...]
    token_count: int
    covered_until_sequence: int | None
    policy: str = "server_built_recent_messages_v1"
    compaction_status: str = "disabled"


@dataclass(frozen=True)
class DeterministicMemoryDraft:
    payload: dict[str, Any]
    source_links: tuple[dict[str, str], ...]
    covered_from_sequence: int
    covered_until_sequence: int
    token_count: int
    should_compact: bool
    reason: str


def approx_token_count(value: str) -> int:
    """Small deterministic estimator used only for prompt budgeting."""

    text = str(value or "")
    return max(1, (len(text) + 3) // 4) if text else 0


def sanitize_dialogue_text(value: str, *, max_chars: int = MAX_MESSAGE_CHARS) -> str:
    text = " ".join(str(value or "").replace("\x00", "").split())
    for pattern in SECRET_PATTERNS:
        text = pattern.sub("[redacted]", text)
    return text[: max(0, max_chars)]


def compact_item_text(value: str) -> str:
    return sanitize_dialogue_text(value, max_chars=MAX_MEMORY_ITEM_CHARS)


def normalize_dialogue_message(row: dict[str, Any]) -> DialogueMessage | None:
    role = str(row.get("role") or "")
    if role not in ALLOWED_ROLES:
        return None
    content = sanitize_dialogue_text(str(row.get("content") or ""))
    if not content:
        return None
    return DialogueMessage(
        role=role,
        content=content,
        message_id=str(row.get("message_id") or "") or None,
        sequence_number=_safe_int(row.get("sequence_number")),
        status=str(row.get("status") or "") or None,
        source_verdict=str(row.get("source_verdict") or "") or None,
    )


def normalize_active_memory(row: dict[str, Any], payload: dict[str, Any]) -> ActiveMemory | None:
    if str(row.get("status") or "") != "active":
        return None
    memory_id = str(row.get("memory_id") or "")
    normalized_payload = validate_memory_payload(payload)
    version = _safe_int(row.get("memory_version"))
    covered_from = _safe_int(row.get("covered_from_sequence"))
    covered_until = _safe_int(row.get("covered_until_sequence"))
    if not memory_id or normalized_payload is None or version is None or covered_from is None or covered_until is None:
        return None
    if covered_until < covered_from:
        return None
    return ActiveMemory(
        memory_id=memory_id,
        memory_version=version,
        covered_from_sequence=covered_from,
        covered_until_sequence=covered_until,
        status="active",
        payload=normalized_payload,
        token_count=_safe_int(row.get("memory_token_count")) or memory_payload_token_count(normalized_payload),
    )


def validate_memory_payload(payload: dict[str, Any]) -> dict[str, Any] | None:
    if not isinstance(payload, dict) or payload.get("schema_version") != 1:
        return None
    normalized: dict[str, Any] = {
        "schema_version": 1,
        "user_intent": compact_item_text(str(payload.get("user_intent") or "")),
        "known_facts": [],
        "verified_answers": [],
        "user_constraints": [],
        "open_questions": [],
        "entities": {},
    }
    for item in payload.get("known_facts") or []:
        if not isinstance(item, dict):
            continue
        source_ids = _string_list(item.get("source_message_ids"))
        fact = compact_item_text(str(item.get("fact") or ""))
        if fact and source_ids and str(item.get("confidence") or "user_stated") == "user_stated":
            normalized["known_facts"].append(
                {"fact": fact, "source_message_ids": source_ids, "confidence": "user_stated"}
            )
    for item in payload.get("verified_answers") or []:
        if not isinstance(item, dict):
            continue
        source_ids = _string_list(item.get("source_message_ids"))
        citations = _string_list(item.get("citation_ids"))
        summary = compact_item_text(str(item.get("summary") or ""))
        if (
            summary
            and source_ids
            and citations
            and str(item.get("source_verdict") or "") == "passed"
            and str(item.get("status") or "") == "accepted"
        ):
            normalized["verified_answers"].append(
                {
                    "summary": summary,
                    "source_message_ids": source_ids,
                    "citation_ids": citations,
                    "source_verdict": "passed",
                    "effective_date": item.get("effective_date") if item.get("effective_date") else None,
                    "status": "accepted",
                }
            )
    for item in payload.get("user_constraints") or []:
        if not isinstance(item, dict):
            continue
        source_ids = _string_list(item.get("source_message_ids"))
        constraint = compact_item_text(str(item.get("constraint") or ""))
        if constraint and source_ids:
            normalized["user_constraints"].append({"constraint": constraint, "source_message_ids": source_ids})
    for item in payload.get("open_questions") or []:
        if not isinstance(item, dict):
            continue
        source_ids = _string_list(item.get("source_message_ids"))
        question = compact_item_text(str(item.get("question") or ""))
        if question and source_ids:
            normalized["open_questions"].append({"question": question, "source_message_ids": source_ids})
    entities = payload.get("entities")
    if isinstance(entities, dict):
        normalized["entities"] = {
            str(key)[:80]: compact_item_text(str(value))
            for key, value in entities.items()
            if value not in (None, "", [], {})
        }
    return _dedupe_payload(normalized)


def memory_payload_token_count(payload: dict[str, Any]) -> int:
    return approx_token_count(json.dumps(validate_memory_payload(payload) or {}, ensure_ascii=False, sort_keys=True))


def memory_context_message(active_memory: ActiveMemory, *, token_budget: int = DEFAULT_MEMORY_TOKEN_BUDGET) -> dict[str, Any] | None:
    if active_memory.status != "active":
        return None
    payload = validate_memory_payload(active_memory.payload)
    if payload is None:
        return None
    token_count = memory_payload_token_count(payload)
    if token_count > max(1, token_budget):
        return None
    return {
        "role": "memory",
        "content": "Structured conversation memory JSON: "
        + json.dumps(payload, ensure_ascii=False, sort_keys=True),
        "message_id": active_memory.memory_id,
        "sequence_number": active_memory.covered_until_sequence,
        "status": "memory_active",
        "source_verdict": "memory_active",
        "memory_version": active_memory.memory_version,
        "covered_until_sequence": active_memory.covered_until_sequence,
    }


def assemble_recent_context(
    rows: list[dict[str, Any]],
    *,
    exclude_message_id: str | None = None,
    active_memory: ActiveMemory | None = None,
    token_budget: int = DEFAULT_CONTEXT_TOKEN_BUDGET,
    memory_token_budget: int = DEFAULT_MEMORY_TOKEN_BUDGET,
    message_limit: int = DEFAULT_RECENT_MESSAGE_LIMIT,
) -> AssembledContext:
    """Return bounded, server-owned dialogue context."""

    memory_message = memory_context_message(active_memory, token_budget=memory_token_budget) if active_memory else None
    memory_covered = active_memory.covered_until_sequence if active_memory and memory_message else 0
    normalized: list[DialogueMessage] = []
    for row in rows:
        if exclude_message_id and str(row.get("message_id") or "") == exclude_message_id:
            continue
        sequence_number = _safe_int(row.get("sequence_number"))
        if memory_covered and sequence_number is not None and sequence_number <= memory_covered:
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
    messages = []
    for message in selected:
        if message.sequence_number is not None:
            covered = max(covered or 0, message.sequence_number)
        messages.append(
            {
                "role": message.role,
                "content": message.content,
                "message_id": message.message_id,
                "sequence_number": message.sequence_number,
                "status": message.status,
                "source_verdict": message.source_verdict,
            }
        )
    if memory_message is not None:
        messages.insert(0, memory_message)
        used += approx_token_count(str(memory_message["content"])) + 4
        covered = max(covered or 0, memory_covered)
    return AssembledContext(
        messages=tuple(messages),
        token_count=used,
        covered_until_sequence=covered,
        compaction_status="active" if memory_message is not None else ("omitted" if active_memory else "disabled"),
    )


def build_deterministic_memory(
    rows: list[dict[str, Any]],
    *,
    previous_memory: ActiveMemory | None = None,
    force: bool = False,
    message_threshold: int = DEFAULT_COMPACTION_MESSAGE_THRESHOLD,
    token_threshold: int = DEFAULT_COMPACTION_TOKEN_THRESHOLD,
) -> DeterministicMemoryDraft:
    normalized = [message for row in rows if (message := normalize_dialogue_message(row)) is not None]
    normalized.sort(key=lambda item: (item.sequence_number is None, item.sequence_number or 0, item.message_id or ""))
    previous_covered = previous_memory.covered_until_sequence if previous_memory else 0
    candidates = [
        message
        for message in normalized
        if message.sequence_number is not None and message.sequence_number > previous_covered
    ]
    if not candidates:
        return _empty_draft(previous_covered + 1, previous_covered, "no_new_messages")
    uncompacted_tokens = sum(approx_token_count(message.content) for message in candidates)
    has_verified_assistant = any(
        message.role == "assistant"
        and message.status == "completed"
        and message.source_verdict == "passed"
        and _string_list(_row_by_message_id(rows, message.message_id).get("citation_ids"))
        for message in candidates
    )
    if not force and not has_verified_assistant:
        return _empty_draft(
            candidates[0].sequence_number or previous_covered + 1,
            candidates[-1].sequence_number or previous_covered,
            "no_verified_answer",
        )
    should_compact = force or len(candidates) >= max(1, message_threshold) or uncompacted_tokens >= max(1, token_threshold)
    if not should_compact:
        return _empty_draft(
            candidates[0].sequence_number or previous_covered + 1,
            candidates[-1].sequence_number or previous_covered,
            "below_threshold",
        )

    payload = validate_memory_payload(previous_memory.payload) if previous_memory else None
    if payload is None:
        payload = {
            "schema_version": 1,
            "user_intent": "",
            "known_facts": [],
            "verified_answers": [],
            "user_constraints": [],
            "open_questions": [],
            "entities": {},
        }
    links: list[dict[str, str]] = []
    for message in candidates:
        if not message.message_id:
            continue
        if message.role == "user":
            text = compact_item_text(message.content)
            if not text:
                continue
            if not payload["user_intent"]:
                payload["user_intent"] = text
            payload["known_facts"].append(
                {
                    "fact": text,
                    "source_message_ids": [message.message_id],
                    "confidence": "user_stated",
                }
            )
            payload["open_questions"].append({"question": text, "source_message_ids": [message.message_id]})
            links.append({"source_message_id": message.message_id, "relation": "fact"})
            links.append({"source_message_id": message.message_id, "relation": "open_question"})
        elif message.role == "assistant" and message.status == "completed" and message.source_verdict == "passed":
            citation_ids = _string_list(_row_by_message_id(rows, message.message_id).get("citation_ids"))
            if not citation_ids:
                continue
            payload["verified_answers"].append(
                {
                    "summary": compact_item_text(message.content),
                    "source_message_ids": [message.message_id],
                    "citation_ids": citation_ids,
                    "source_verdict": "passed",
                    "effective_date": None,
                    "status": "accepted",
                }
            )
            links.append({"source_message_id": message.message_id, "relation": "verified_answer"})
    payload = validate_memory_payload(payload) or payload
    return DeterministicMemoryDraft(
        payload=payload,
        source_links=tuple(_dedupe_links(links)),
        covered_from_sequence=candidates[0].sequence_number or previous_covered + 1,
        covered_until_sequence=candidates[-1].sequence_number or previous_covered,
        token_count=memory_payload_token_count(payload),
        should_compact=True,
        reason="forced" if force else "threshold_crossed",
    )


def should_compact_messages(
    rows: list[dict[str, Any]],
    *,
    covered_until_sequence: int | None = None,
    message_threshold: int = DEFAULT_COMPACTION_MESSAGE_THRESHOLD,
    token_threshold: int = DEFAULT_COMPACTION_TOKEN_THRESHOLD,
) -> bool:
    previous_memory = None
    if covered_until_sequence:
        previous_memory = ActiveMemory(
            memory_id="previous",
            memory_version=1,
            covered_from_sequence=1,
            covered_until_sequence=max(1, int(covered_until_sequence)),
            status="active",
            payload={
                "schema_version": 1,
                "user_intent": "",
                "known_facts": [],
                "verified_answers": [],
                "user_constraints": [],
                "open_questions": [],
                "entities": {},
            },
            token_count=0,
        )
    return build_deterministic_memory(
        rows,
        previous_memory=previous_memory,
        message_threshold=message_threshold,
        token_threshold=token_threshold,
    ).should_compact


def _empty_draft(covered_from: int, covered_until: int, reason: str) -> DeterministicMemoryDraft:
    return DeterministicMemoryDraft(
        payload={
            "schema_version": 1,
            "user_intent": "",
            "known_facts": [],
            "verified_answers": [],
            "user_constraints": [],
            "open_questions": [],
            "entities": {},
        },
        source_links=(),
        covered_from_sequence=max(1, covered_from),
        covered_until_sequence=max(0, covered_until),
        token_count=0,
        should_compact=False,
        reason=reason,
    )


def _row_by_message_id(rows: list[dict[str, Any]], message_id: str | None) -> dict[str, Any]:
    for row in rows:
        if str(row.get("message_id") or "") == str(message_id or ""):
            return row
    return {}


def _dedupe_payload(payload: dict[str, Any]) -> dict[str, Any]:
    for key in ("known_facts", "verified_answers", "user_constraints", "open_questions"):
        seen: set[str] = set()
        values = []
        for item in payload.get(key) or []:
            marker = repr(sorted(item.items())) if isinstance(item, dict) else repr(item)
            if marker in seen:
                continue
            seen.add(marker)
            values.append(item)
        payload[key] = values[-80:]
    return payload


def _dedupe_links(links: list[dict[str, str]]) -> list[dict[str, str]]:
    seen: set[tuple[str, str]] = set()
    result: list[dict[str, str]] = []
    for link in links:
        marker = (str(link.get("source_message_id") or ""), str(link.get("relation") or ""))
        if not all(marker) or marker in seen:
            continue
        seen.add(marker)
        result.append({"source_message_id": marker[0], "relation": marker[1]})
    return result


def _string_list(value: Any) -> list[str]:
    if isinstance(value, str):
        return [value] if value else []
    if not isinstance(value, (list, tuple)):
        return []
    return [str(item) for item in value if str(item or "")]


def _safe_int(value: Any) -> int | None:
    try:
        result = int(value)
    except (TypeError, ValueError):
        return None
    return result if result > 0 else None
