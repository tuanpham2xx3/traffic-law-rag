from traffic_rag.runtime.conversation_memory import (
    ActiveMemory,
    MemoryEligibilityReason,
    MemoryIdentity,
    evaluate_memory_eligibility,
    replay_memory_with_invalidations,
    select_retention_candidates,
    select_safe_checkpoint,
)


def _payload(source_id: str = "m1") -> dict:
    return {
        "schema_version": 1,
        "user_intent": "intent",
        "known_facts": [
            {"fact": "fact", "source_message_ids": [source_id], "confidence": "user_stated"}
        ],
        "verified_answers": [],
        "user_constraints": [],
        "open_questions": [],
        "entities": {},
    }


def _memory(**overrides) -> ActiveMemory:
    values = {
        "memory_id": "mem-1",
        "memory_version": 1,
        "covered_from_sequence": 1,
        "covered_until_sequence": 4,
        "status": "active",
        "payload": _payload(),
        "token_count": 10,
        "source_corpus_fingerprint": "corpus-a",
        "source_verifier_version": "verifier-a",
        "payload_schema_version": 1,
        "encryption_key_version": "key-a",
    }
    values.update(overrides)
    return ActiveMemory(**values)


def test_memory_eligibility_requires_exact_runtime_identity() -> None:
    expected = MemoryIdentity("corpus-a", "verifier-a", encryption_key_version="key-a")
    result = evaluate_memory_eligibility(_memory(), expected)
    assert result.usable
    assert result.memory is not None

    stale = evaluate_memory_eligibility(
        _memory(source_corpus_fingerprint="corpus-old"),
        expected,
    )
    assert not stale.usable
    assert stale.reason is MemoryEligibilityReason.CORPUS_MISMATCH

    unknown = evaluate_memory_eligibility(
        _memory(source_verifier_version=None),
        expected,
    )
    assert unknown.reason is MemoryEligibilityReason.VERIFIER_IDENTITY_MISSING


def test_row_eligibility_returns_normalized_memory_and_typed_status_reason() -> None:
    identity = MemoryIdentity("corpus-a", "verifier-a")
    row = {
        "memory_id": "mem-1",
        "memory_version": 1,
        "covered_from_sequence": 1,
        "covered_until_sequence": 2,
        "status": "active",
        "source_corpus_fingerprint": "corpus-a",
        "source_verifier_version": "verifier-a",
    }
    assert evaluate_memory_eligibility(row, _payload(), identity).usable
    row["status"] = "disputed"
    result = evaluate_memory_eligibility(row, _payload(), identity)
    assert result.reason is MemoryEligibilityReason.STATUS_NOT_ACTIVE


def test_replay_removes_all_items_and_links_from_invalidated_source() -> None:
    payload = _payload("bad")
    payload["known_facts"].append(
        {"fact": "safe", "source_message_ids": ["safe"], "confidence": "user_stated"}
    )
    replay = replay_memory_with_invalidations(
        payload,
        [
            {"source_message_id": "bad", "relation": "fact"},
            {"source_message_id": "safe", "relation": "fact"},
        ],
        {"bad"},
    )
    assert [item["fact"] for item in replay.payload["known_facts"]] == ["safe"]
    assert replay.source_links == ({"source_message_id": "safe", "relation": "fact"},)


def test_checkpoint_selection_rejects_stale_and_invalidated_sources() -> None:
    identity = MemoryIdentity("corpus-a", "verifier-a")
    old = _memory(memory_id="old", memory_version=1, covered_until_sequence=3, status="superseded")
    invalid = _memory(
        memory_id="new",
        memory_version=2,
        covered_until_sequence=5,
        payload=_payload("bad"),
        status="superseded",
    )
    stale = _memory(
        memory_id="stale",
        memory_version=3,
        covered_until_sequence=6,
        source_corpus_fingerprint="old-corpus",
    )
    selected = select_safe_checkpoint([old, invalid, stale], identity, invalidated_source_ids={"bad"})
    assert selected is not None
    assert selected.memory_id == "old"


def test_retention_keeps_active_protected_and_latest_safe_checkpoints() -> None:
    rows = [
        {"memory_id": "active", "memory_version": 5, "status": "active"},
        {"memory_id": "c4", "memory_version": 4, "status": "superseded"},
        {"memory_id": "c3", "memory_version": 3, "status": "superseded"},
        {"memory_id": "stale", "memory_version": 6, "status": "superseded", "stale_reason": "corpus"},
        {"memory_id": "job-base", "memory_version": 1, "status": "disputed"},
    ]
    selection = select_retention_candidates(
        rows,
        checkpoint_keep_count=1,
        protected_memory_ids={"job-base"},
    )
    assert set(selection.keep_memory_ids) == {"active", "c4", "job-base"}
    assert set(selection.purge_memory_ids) == {"c3", "stale"}
