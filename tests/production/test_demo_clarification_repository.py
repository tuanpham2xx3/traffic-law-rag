from __future__ import annotations

import json
import sqlite3
import uuid

import pytest

from traffic_rag.repositories.clarification import ClarificationConflict
from traffic_rag.repositories.demo_clarification import DemoClarificationRepository
from traffic_rag.repositories.demo_chat_history import DemoChatHistoryRepository
from traffic_rag.security.content_encryption import ContentCipher
from traffic_rag.storage.sqlite import StorageError


OWNER_A = "a" * 64
OWNER_B = "b" * 64
CASE_ID = "vehicle_motorcycle"
ISSUE_ID = "issue_speeding"


class Clock:
    def __init__(self, now: float = 1_800_000_000.0) -> None:
        self.now = now

    def __call__(self) -> float:
        return self.now


def _repo(
    tmp_path,
    *,
    key: bytes = b"k" * 32,
    clock: Clock | None = None,
) -> DemoClarificationRepository:
    repository = DemoClarificationRepository(
        path=tmp_path / "demo.sqlite3",
        cipher=ContentCipher(key=key, key_version=1),
        clock=clock or Clock(),
    )
    repository.migrate()
    return repository


def _envelope(
    repository: DemoClarificationRepository,
    *,
    owner: str,
    conversation_id: str,
    clarification_id: str,
    case_id: str = CASE_ID,
    issue_id: str = ISSUE_ID,
    speed: str | None = None,
) -> str:
    slots = {
        "__original_message": "Tôi đi xe máy và chạy quá tốc độ",
        "__rf15_case_id": case_id,
        "__rf15_issue_id": issue_id,
        "__rf15_clarification_key": "rf15.speeding.speed_excess_kmh",
        "__rf15_missing_slots": "speed_excess_kmh",
    }
    if speed is not None:
        slots["__rf15_speed_excess_kmh"] = speed
    return repository.cipher.encrypt(
        json.dumps(slots, ensure_ascii=False, sort_keys=True),
        aad=(
            f"{owner}:{conversation_id}:{clarification_id}:"
            "clarification_slots"
        ),
    )


async def _create(
    repository: DemoClarificationRepository,
    *,
    owner: str = OWNER_A,
    conversation_id: str | None = None,
    clarification_id: str | None = None,
    round_count: int = 1,
):
    conversation = conversation_id or str(uuid.uuid4())
    clarification = clarification_id or str(uuid.uuid4())
    record = await repository.create_pending(
        clarification_id=clarification,
        user_id=owner,
        conversation_id=conversation,
        original_message_id=str(uuid.uuid4()),
        intent="rf15_leaf_v1",
        intent_catalog_version="rf15-mi-v2",
        collected_slots_ciphertext=_envelope(
            repository,
            owner=owner,
            conversation_id=conversation,
            clarification_id=clarification,
        ),
        collected_slots_key_version=1,
        missing_slots=("speed_excess_kmh",),
        current_slot="speed_excess_kmh",
        round_count=round_count,
        expires_in_seconds=None,
    )
    return record


def test_migration_is_additive_idempotent_and_uses_wal(tmp_path) -> None:
    repository = _repo(tmp_path)
    repository.migrate()

    with sqlite3.connect(repository.path) as conn:
        versions = conn.execute(
            "SELECT version FROM demo_clarification_schema_migrations"
        ).fetchall()
        journal_mode = conn.execute("PRAGMA journal_mode").fetchone()[0]
        tables = {
            row[0]
            for row in conn.execute(
                "SELECT name FROM sqlite_master WHERE type = 'table'"
            )
        }

    assert versions == [(1,)]
    assert str(journal_mode).lower() == "wal"
    assert "demo_pending_clarifications" in tables


@pytest.mark.asyncio
async def test_additive_schema_coexists_with_old_demo_history_repository(tmp_path) -> None:
    repository = _repo(tmp_path)
    history = DemoChatHistoryRepository(
        path=repository.path,
        cipher=repository.cipher,
    )

    history.migrate()
    repository.migrate()
    history.migrate()

    assert await history.list_conversations(user_id=OWNER_A) == []
    with sqlite3.connect(repository.path) as conn:
        tables = {
            row[0]
            for row in conn.execute(
                "SELECT name FROM sqlite_master WHERE type = 'table'"
            )
        }
    assert {"conversations", "messages", "demo_pending_clarifications"} <= tables


@pytest.mark.asyncio
async def test_encrypted_leaf_resumes_after_restart_and_is_owner_scoped(tmp_path) -> None:
    repository = _repo(tmp_path)
    conversation_id = str(uuid.uuid4())
    created = await _create(repository, conversation_id=conversation_id)

    restarted = _repo(tmp_path)
    resumed = await restarted.resume_pending(
        user_id=OWNER_A,
        conversation_id=conversation_id,
        case_id=CASE_ID,
        issue_id=ISSUE_ID,
    )

    assert resumed is not None
    assert resumed.clarification_id == created.clarification_id
    assert (
        await restarted.resume_pending(
            user_id=OWNER_B,
            conversation_id=conversation_id,
            case_id=CASE_ID,
            issue_id=ISSUE_ID,
        )
        is None
    )
    assert (
        await restarted.resume_pending(
            user_id=OWNER_A,
            conversation_id=conversation_id,
            case_id=CASE_ID,
            issue_id="another_issue",
        )
        is None
    )

    on_disk = b"".join(
        path.read_bytes()
        for path in (
            repository.path,
            repository.path.with_name(f"{repository.path.name}-wal"),
            repository.path.with_name(f"{repository.path.name}-shm"),
        )
        if path.exists()
    )
    assert "Tôi đi xe máy".encode("utf-8") not in on_disk
    assert CASE_ID.encode("utf-8") not in on_disk
    assert ISSUE_ID.encode("utf-8") not in on_disk
    assert b"203.0.113.10" not in on_disk


@pytest.mark.asyncio
async def test_existing_generic_clarification_contract_remains_supported(tmp_path) -> None:
    repository = _repo(tmp_path)
    conversation_id = str(uuid.uuid4())
    clarification_id = str(uuid.uuid4())
    aad = (
        f"{OWNER_A}:{conversation_id}:{clarification_id}:"
        "clarification_slots"
    )
    created = await repository.create_pending(
        clarification_id=clarification_id,
        user_id=OWNER_A,
        conversation_id=conversation_id,
        original_message_id=str(uuid.uuid4()),
        intent="speeding_penalty",
        intent_catalog_version="clarification-catalog-v1",
        collected_slots_ciphertext=repository.cipher.encrypt(
            json.dumps({"vehicle_type": "motorcycle"}),
            aad=aad,
        ),
        collected_slots_key_version=1,
        missing_slots=("excess_speed_range",),
        current_slot="excess_speed_range",
        round_count=1,
        expires_in_seconds=1_800,
    )
    ready = await repository.update_pending(
        clarification_id=created.clarification_id,
        user_id=OWNER_A,
        conversation_id=conversation_id,
        expected_version=created.version,
        collected_slots_ciphertext=repository.cipher.encrypt(
            json.dumps(
                {
                    "vehicle_type": "motorcycle",
                    "excess_speed_range": "from_10_to_20",
                }
            ),
            aad=aad,
        ),
        collected_slots_key_version=1,
        missing_slots=(),
        current_slot=None,
        round_count=2,
    )

    assert ready.status == "ready"
    assert ready.intent == "speeding_penalty"
    assert ready.missing_slots == ()


@pytest.mark.asyncio
async def test_update_ready_then_complete_uses_cas_and_final_request(tmp_path) -> None:
    repository = _repo(tmp_path)
    conversation_id = str(uuid.uuid4())
    created = await _create(repository, conversation_id=conversation_id)
    envelope = _envelope(
        repository,
        owner=OWNER_A,
        conversation_id=conversation_id,
        clarification_id=created.clarification_id,
        speed="25",
    )

    ready = await repository.update_pending(
        clarification_id=created.clarification_id,
        user_id=OWNER_A,
        conversation_id=conversation_id,
        expected_version=created.version,
        collected_slots_ciphertext=envelope,
        collected_slots_key_version=1,
        missing_slots=(),
        current_slot=None,
        round_count=2,
    )
    final_request_id = str(uuid.uuid4())
    completed = await repository.complete_pending(
        clarification_id=created.clarification_id,
        user_id=OWNER_A,
        conversation_id=conversation_id,
        final_request_id=final_request_id,
    )

    assert ready.status == "ready"
    assert ready.version == 2
    assert completed.status == "completed"
    assert completed.version == 3
    assert completed.final_request_id == final_request_id
    assert (
        await repository.get_active_pending(
            user_id=OWNER_A,
            conversation_id=conversation_id,
        )
        is None
    )
    with pytest.raises(ClarificationConflict, match="version or owner"):
        await repository.update_pending(
            clarification_id=created.clarification_id,
            user_id=OWNER_A,
            conversation_id=conversation_id,
            expected_version=created.version,
            collected_slots_ciphertext=envelope,
            collected_slots_key_version=1,
            missing_slots=(),
            current_slot=None,
            round_count=2,
        )


@pytest.mark.asyncio
async def test_cancel_and_create_supersede_remove_old_resume_state(tmp_path) -> None:
    repository = _repo(tmp_path)
    conversation_id = str(uuid.uuid4())
    first = await _create(repository, conversation_id=conversation_id)
    second = await _create(repository, conversation_id=conversation_id)

    first_after = await repository.get_record(
        clarification_id=first.clarification_id,
        user_id=OWNER_A,
        conversation_id=conversation_id,
    )
    active = await repository.get_active_pending(
        user_id=OWNER_A,
        conversation_id=conversation_id,
    )
    assert first_after is not None and first_after.status == "superseded"
    assert active is not None and active.clarification_id == second.clarification_id

    cancelled = await repository.cancel_pending(
        clarification_id=second.clarification_id,
        user_id=OWNER_A,
        conversation_id=conversation_id,
    )
    assert cancelled.status == "cancelled"
    assert (
        await repository.resume_pending(
            user_id=OWNER_A,
            conversation_id=conversation_id,
        )
        is None
    )


@pytest.mark.asyncio
async def test_expiry_is_lazy_restart_safe_and_terminal(tmp_path) -> None:
    clock = Clock()
    repository = _repo(tmp_path, clock=clock)
    conversation_id = str(uuid.uuid4())
    created = await _create(repository, conversation_id=conversation_id)

    clock.now += 1_801
    restarted = _repo(tmp_path, clock=clock)
    assert (
        await restarted.get_active_pending(
            user_id=OWNER_A,
            conversation_id=conversation_id,
        )
        is None
    )
    expired = await restarted.get_record(
        clarification_id=created.clarification_id,
        user_id=OWNER_A,
        conversation_id=conversation_id,
    )
    assert expired is not None
    assert expired.status == "expired"
    assert expired.version == 2


@pytest.mark.asyncio
async def test_explicit_supersede_and_maintenance_expiry_are_terminal(tmp_path) -> None:
    clock = Clock()
    repository = _repo(tmp_path, clock=clock)
    first_conversation = str(uuid.uuid4())
    first = await _create(repository, conversation_id=first_conversation)

    replacement_id = str(uuid.uuid4())
    superseded = await repository.supersede_pending(
        clarification_id=first.clarification_id,
        user_id=OWNER_A,
        conversation_id=first_conversation,
        superseded_by_id=replacement_id,
    )
    assert superseded.status == "superseded"
    assert (
        await repository.get_active_pending(
            user_id=OWNER_A,
            conversation_id=first_conversation,
        )
        is None
    )

    second_conversation = str(uuid.uuid4())
    second = await _create(repository, conversation_id=second_conversation)
    clock.now += 61
    assert await repository.expire_pending(max_age_seconds=60) == 1
    expired = await repository.get_record(
        clarification_id=second.clarification_id,
        user_id=OWNER_A,
        conversation_id=second_conversation,
    )
    assert expired is not None and expired.status == "expired"


@pytest.mark.asyncio
async def test_max_rounds_leaf_scope_and_owner_mutations_fail_closed(tmp_path) -> None:
    repository = _repo(tmp_path)
    conversation_id = str(uuid.uuid4())
    created = await _create(repository, conversation_id=conversation_id)

    with pytest.raises(ValueError, match="between 1 and 3"):
        await _create(
            repository,
            conversation_id=str(uuid.uuid4()),
            round_count=4,
        )
    with pytest.raises(ValueError, match="between 1 and 3"):
        await repository.update_pending(
            clarification_id=created.clarification_id,
            user_id=OWNER_A,
            conversation_id=conversation_id,
            expected_version=created.version,
            collected_slots_ciphertext=created.collected_slots_ciphertext,
            collected_slots_key_version=1,
            missing_slots=("speed_excess_kmh",),
            current_slot="speed_excess_kmh",
            round_count=4,
        )

    wrong_leaf = _envelope(
        repository,
        owner=OWNER_A,
        conversation_id=conversation_id,
        clarification_id=created.clarification_id,
        issue_id="another_issue",
    )
    with pytest.raises(ClarificationConflict, match="leaf scope"):
        await repository.update_pending(
            clarification_id=created.clarification_id,
            user_id=OWNER_A,
            conversation_id=conversation_id,
            expected_version=1,
            collected_slots_ciphertext=wrong_leaf,
            collected_slots_key_version=1,
            missing_slots=("speed_excess_kmh",),
            current_slot="speed_excess_kmh",
            round_count=2,
        )
    with pytest.raises(ClarificationConflict, match="not active"):
        await repository.cancel_pending(
            clarification_id=created.clarification_id,
            user_id=OWNER_B,
            conversation_id=conversation_id,
        )
    with pytest.raises(ValueError, match="domain-separated HMAC"):
        await repository.get_active_pending(
            user_id="203.0.113.10",
            conversation_id=conversation_id,
        )


@pytest.mark.asyncio
async def test_wrong_key_and_ciphertext_swap_fail_closed(tmp_path) -> None:
    repository = _repo(tmp_path)
    conversation_id = str(uuid.uuid4())
    created = await _create(repository, conversation_id=conversation_id)

    wrong_key = _repo(tmp_path, key=b"x" * 32)
    with pytest.raises(StorageError, match="could not be decrypted"):
        await wrong_key.get_active_pending(
            user_id=OWNER_A,
            conversation_id=conversation_id,
        )

    other_id = str(uuid.uuid4())
    swapped = _envelope(
        repository,
        owner=OWNER_A,
        conversation_id=conversation_id,
        clarification_id=other_id,
    )
    with pytest.raises(ValueError, match="could not be decrypted"):
        await repository.update_pending(
            clarification_id=created.clarification_id,
            user_id=OWNER_A,
            conversation_id=conversation_id,
            expected_version=1,
            collected_slots_ciphertext=swapped,
            collected_slots_key_version=1,
            missing_slots=("speed_excess_kmh",),
            current_slot="speed_excess_kmh",
            round_count=2,
        )
