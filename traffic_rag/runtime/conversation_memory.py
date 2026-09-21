"""BE-14 server-owned conversation context and deterministic memory."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from enum import Enum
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
    source_corpus_fingerprint: str | None = None
    source_verifier_version: str | None = None
    payload_schema_version: int = 1
    encryption_key_version: str | None = None


@dataclass(frozen=True)
class MemoryIdentity:
    """Trust identity that must match before persisted memory can be used."""

    corpus_fingerprint: str
    verifier_version: str
    payload_schema_version: int = 1
    encryption_key_version: str | None = None


class MemoryEligibilityReason(str, Enum):
    ELIGIBLE = "eligible"
    MISSING = "missing"
    STATUS_NOT_ACTIVE = "status_not_active"
    INVALID_PAYLOAD = "invalid_payload"
    CORPUS_IDENTITY_MISSING = "corpus_identity_missing"
    CORPUS_MISMATCH = "corpus_mismatch"
    VERIFIER_IDENTITY_MISSING = "verifier_identity_missing"
    VERIFIER_MISMATCH = "verifier_mismatch"
    SCHEMA_MISMATCH = "schema_mismatch"
    KEY_VERSION_MISSING = "key_version_missing"
    KEY_VERSION_MISMATCH = "key_version_mismatch"


@dataclass(frozen=True)
class MemoryEligibility:
    usable: bool
    reason: MemoryEligibilityReason
    memory: ActiveMemory | None = None

    @property
    def eligible(self) -> bool:
        """Compatibility/readability alias."""

        return self.usable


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


@dataclass(frozen=True)
class InvalidationAwareReplay:
    payload: dict[str, Any]
    source_links: tuple[dict[str, str], ...]
    removed_source_ids: tuple[str, ...]


@dataclass(frozen=True)
class RetentionSelection:
    keep_memory_ids: tuple[str, ...]
    purge_memory_ids: tuple[str, ...]


def approx_token_count(value: str) -> int:
    """Small deterministic estimator used only for prompt budgeting."""

    text = str(value or "")
    return max(1, (len(text) + 3) // 4) if text else 0


def sanitize_dialogue_text(value: str, *, max_chars: int = MAX_MESSAGE_CHARS) -> str:
    text = " ".join(str(value or "").replace("\x00", "").split())
    # Normalize legacy UTF-8 decoded as Windows-1252/Latin-1 before history
    # is reused as context. This fixes old rows without mutating the database.
    if any(mark in text for mark in ("Ã", "Ä", "Æ", "Ð", "á»", "Â", "TrÆ", "TrÃ")):
        try:
            text = text.encode("latin1").decode("utf-8")
        except (UnicodeEncodeError, UnicodeDecodeError):
            pass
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
        source_corpus_fingerprint=str(row.get("source_corpus_fingerprint") or "") or None,
        source_verifier_version=str(row.get("source_verifier_version") or "") or None,
        payload_schema_version=_safe_int(row.get("payload_schema_version")) or 1,
        encryption_key_version=str(row.get("encryption_key_version") or "") or None,
    )


def evaluate_memory_eligibility(
    row_or_memory: dict[str, Any] | ActiveMemory | None,
    payload_or_expected: dict[str, Any] | MemoryIdentity | None,
    current_identity: MemoryIdentity | None = None,
    *,
    require_key_version: bool = False,
    allowed_statuses: tuple[str, ...] = ("active",),
) -> MemoryEligibility:
    """Fail closed when a persisted memory's trust identity is stale or unknown."""

    if isinstance(row_or_memory, dict):
        row = row_or_memory
        if str(row.get("status") or "") not in allowed_statuses:
            return MemoryEligibility(False, MemoryEligibilityReason.STATUS_NOT_ACTIVE)
        # normalize_active_memory deliberately accepts only read-path heads.
        # Checkpoints are represented directly as ActiveMemory by callers.
        payload = payload_or_expected if isinstance(payload_or_expected, dict) else {}
        memory = normalize_active_memory(row, payload)
        expected = current_identity
        if memory is None:
            return MemoryEligibility(False, MemoryEligibilityReason.INVALID_PAYLOAD)
    else:
        memory = row_or_memory
        expected = payload_or_expected if isinstance(payload_or_expected, MemoryIdentity) else current_identity
    if memory is None:
        return MemoryEligibility(False, MemoryEligibilityReason.MISSING)
    if expected is None:
        raise TypeError("current memory identity is required")
    if memory.status not in allowed_statuses:
        return MemoryEligibility(False, MemoryEligibilityReason.STATUS_NOT_ACTIVE)
    if validate_memory_payload(memory.payload) is None:
        return MemoryEligibility(False, MemoryEligibilityReason.INVALID_PAYLOAD)
    if not memory.source_corpus_fingerprint:
        return MemoryEligibility(False, MemoryEligibilityReason.CORPUS_IDENTITY_MISSING)
    if memory.source_corpus_fingerprint != expected.corpus_fingerprint:
        return MemoryEligibility(False, MemoryEligibilityReason.CORPUS_MISMATCH)
    if not memory.source_verifier_version:
        return MemoryEligibility(False, MemoryEligibilityReason.VERIFIER_IDENTITY_MISSING)
    if memory.source_verifier_version != expected.verifier_version:
        return MemoryEligibility(False, MemoryEligibilityReason.VERIFIER_MISMATCH)
    if memory.payload_schema_version != expected.payload_schema_version:
        return MemoryEligibility(False, MemoryEligibilityReason.SCHEMA_MISMATCH)
    if require_key_version or expected.encryption_key_version is not None:
        if not memory.encryption_key_version:
            return MemoryEligibility(False, MemoryEligibilityReason.KEY_VERSION_MISSING)
        if memory.encryption_key_version != expected.encryption_key_version:
            return MemoryEligibility(False, MemoryEligibilityReason.KEY_VERSION_MISMATCH)
    return MemoryEligibility(True, MemoryEligibilityReason.ELIGIBLE, memory)


def replay_memory_with_invalidations(
    payload: dict[str, Any],
    source_links: list[dict[str, Any]] | tuple[dict[str, Any], ...],
    invalidated_source_ids: set[str] | list[str] | tuple[str, ...],
) -> InvalidationAwareReplay:
    """Remove every derived item linked to an invalid source, deterministically."""

    normalized = validate_memory_payload(payload)
    if normalized is None:
        normalized = validate_memory_payload({"schema_version": 1}) or {}
    invalid = {str(value) for value in invalidated_source_ids if str(value or "")}
    for key in ("known_facts", "verified_answers", "user_constraints", "open_questions"):
        normalized[key] = [
            item
            for item in normalized.get(key) or []
            if not invalid.intersection(_string_list(item.get("source_message_ids")))
        ]
    links = [
        {"source_message_id": str(link.get("source_message_id")), "relation": str(link.get("relation"))}
        for link in source_links
        if isinstance(link, dict)
        and str(link.get("source_message_id") or "") not in invalid
        and str(link.get("source_message_id") or "")
        and str(link.get("relation") or "")
    ]
    # user_intent in schema v1 has no source field. Clear it if it exactly came
    # from a removed fact; retaining an unattributable derived value is unsafe.
    removed_facts = {
        compact_item_text(str(item.get("fact") or ""))
        for item in (validate_memory_payload(payload) or {}).get("known_facts") or []
        if invalid.intersection(_string_list(item.get("source_message_ids")))
    }
    if normalized.get("user_intent") in removed_facts:
        normalized["user_intent"] = ""
    return InvalidationAwareReplay(
        payload=_dedupe_payload(normalized),
        source_links=tuple(_dedupe_links(links)),
        removed_source_ids=tuple(sorted(invalid)),
    )


def select_safe_checkpoint(
    memories: list[ActiveMemory],
    expected_identity: MemoryIdentity,
    *,
    invalidated_source_ids: set[str] | list[str] | tuple[str, ...] = (),
    at_or_before_sequence: int | None = None,
) -> ActiveMemory | None:
    """Pick the newest eligible checkpoint that contains no invalid source."""

    invalid = {str(value) for value in invalidated_source_ids if str(value or "")}
    candidates: list[ActiveMemory] = []
    for memory in memories:
        if not evaluate_memory_eligibility(
            memory,
            expected_identity,
            allowed_statuses=("active", "superseded", "checkpoint"),
        ).usable:
            continue
        if at_or_before_sequence is not None and memory.covered_until_sequence > at_or_before_sequence:
            continue
        source_ids = _payload_source_ids(memory.payload)
        if source_ids.intersection(invalid):
            continue
        candidates.append(memory)
    return max(
        candidates,
        key=lambda item: (item.covered_until_sequence, item.memory_version, item.memory_id),
        default=None,
    )


def select_retention_candidates(
    rows: list[dict[str, Any]],
    *,
    checkpoint_keep_count: int = 5,
    protected_memory_ids: set[str] | list[str] | tuple[str, ...] = (),
) -> RetentionSelection:
    """Keep active/protected rows plus the newest bounded safe checkpoints."""

    protected = {str(value) for value in protected_memory_ids if str(value or "")}
    keep = set(protected)
    checkpoints: list[tuple[int, str]] = []
    all_ids: set[str] = set()
    for row in rows:
        memory_id = str(row.get("memory_id") or "")
        if not memory_id:
            continue
        all_ids.add(memory_id)
        status = str(row.get("status") or "")
        if status == "active":
            keep.add(memory_id)
        elif status in {"superseded", "checkpoint"} and not row.get("stale_reason"):
            checkpoints.append((_safe_int(row.get("memory_version")) or 0, memory_id))
    checkpoints.sort(key=lambda item: (item[0], item[1]), reverse=True)
    keep.update(memory_id for _, memory_id in checkpoints[: max(0, int(checkpoint_keep_count))])
    return RetentionSelection(tuple(sorted(keep & all_ids)), tuple(sorted(all_ids - keep)))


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
    links: list[dict[str, str]] = _payload_source_links(payload)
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


def _payload_source_links(payload: dict[str, Any]) -> list[dict[str, str]]:
    links: list[dict[str, str]] = []
    for key, relation in (
        ("known_facts", "fact"),
        ("verified_answers", "verified_answer"),
        ("user_constraints", "constraint"),
        ("open_questions", "open_question"),
    ):
        for item in payload.get(key) or []:
            if not isinstance(item, dict):
                continue
            for source_message_id in _string_list(item.get("source_message_ids")):
                links.append(
                    {
                        "source_message_id": source_message_id,
                        "relation": relation,
                    }
                )
    return _dedupe_links(links)


def _string_list(value: Any) -> list[str]:
    if isinstance(value, str):
        return [value] if value else []
    if not isinstance(value, (list, tuple)):
        return []
    return [str(item) for item in value if str(item or "")]


def _payload_source_ids(payload: dict[str, Any]) -> set[str]:
    normalized = validate_memory_payload(payload) or {}
    result: set[str] = set()
    for key in ("known_facts", "verified_answers", "user_constraints", "open_questions"):
        for item in normalized.get(key) or []:
            result.update(_string_list(item.get("source_message_ids")))
    return result


def _safe_int(value: Any) -> int | None:
    try:
        result = int(value)
    except (TypeError, ValueError):
        return None
    return result if result > 0 else None
