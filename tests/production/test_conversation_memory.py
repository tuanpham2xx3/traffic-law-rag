from __future__ import annotations

from traffic_rag.runtime.conversation_memory import (
    ActiveMemory,
    assemble_recent_context,
    build_deterministic_memory,
    should_compact_messages,
)


def test_recent_context_is_bounded_and_redacts_secret_like_text() -> None:
    rows = [
        {
            "message_id": "m1",
            "sequence_number": 1,
            "role": "user",
            "content": "hello",
            "status": "submitted",
        },
        {
            "message_id": "m2",
            "sequence_number": 2,
            "role": "assistant",
            "content": "GEMINI_API_KEY=fake-secret should not be reused",
            "status": "completed",
            "source_verdict": "passed",
        },
        {
            "message_id": "m3",
            "sequence_number": 3,
            "role": "user",
            "content": "current question",
            "status": "submitted",
        },
    ]

    context = assemble_recent_context(
        rows,
        exclude_message_id="m3",
        token_budget=30,
        message_limit=6,
    )

    payload = list(context.messages)
    assert [item["message_id"] for item in payload] == ["m1", "m2"]
    assert "fake-secret" not in str(payload)
    assert "[redacted]" in str(payload)
    assert context.covered_until_sequence == 2
    assert context.token_count <= 30


def test_recent_context_keeps_whole_newest_messages_under_budget() -> None:
    rows = [
        {"message_id": f"m{index}", "sequence_number": index, "role": "user", "content": f"message {index}"}
        for index in range(1, 10)
    ]

    context = assemble_recent_context(rows, token_budget=24, message_limit=3)

    assert [item["sequence_number"] for item in context.messages] == [7, 8, 9]
    assert all("message" in item["content"] for item in context.messages)


def test_deterministic_compaction_keeps_only_verified_assistant_answers() -> None:
    rows = [
        {"message_id": "u1", "sequence_number": 1, "role": "user", "content": "Muc phat vuot den do?"},
        {
            "message_id": "a1",
            "sequence_number": 2,
            "role": "assistant",
            "content": "Verified legal answer.",
            "status": "completed",
            "source_verdict": "passed",
            "citation_ids": ["chunk-1"],
        },
        {
            "message_id": "a2",
            "sequence_number": 3,
            "role": "assistant",
            "content": "Unverified answer.",
            "status": "completed",
            "source_verdict": "source_verification_failed",
            "citation_ids": ["chunk-2"],
        },
    ]

    candidate = build_deterministic_memory(rows, force=True)

    assert candidate.should_compact
    assert candidate.covered_until_sequence == 3
    assert candidate.payload["verified_answers"] == [
        {
            "summary": "Verified legal answer.",
            "source_message_ids": ["a1"],
            "citation_ids": ["chunk-1"],
            "source_verdict": "passed",
            "effective_date": None,
            "status": "accepted",
        }
    ]
    assert {"source_message_id": "a1", "relation": "verified_answer"} in candidate.source_links
    assert all(link["source_message_id"] != "a2" for link in candidate.source_links)


def test_compaction_threshold_uses_uncovered_sequences_only() -> None:
    rows = [
        {"message_id": f"m{index}", "sequence_number": index, "role": "user", "content": "short"}
        for index in range(1, 7)
    ]
    rows.append(
        {
            "message_id": "a7",
            "sequence_number": 7,
            "role": "assistant",
            "content": "Verified.",
            "status": "completed",
            "source_verdict": "passed",
            "citation_ids": ["chunk-1"],
        }
    )

    assert should_compact_messages(rows, covered_until_sequence=2, message_threshold=4)
    assert not should_compact_messages(rows, covered_until_sequence=7, message_threshold=4, token_threshold=10_000)


def test_compaction_does_not_run_without_verified_answer() -> None:
    rows = [
        {"message_id": f"m{index}", "sequence_number": index, "role": "user", "content": "short"}
        for index in range(1, 7)
    ]

    assert not should_compact_messages(rows, covered_until_sequence=0, message_threshold=4)


def test_incremental_compaction_carries_forward_source_links() -> None:
    previous = ActiveMemory(
        memory_id="memory-v1",
        memory_version=1,
        covered_from_sequence=1,
        covered_until_sequence=2,
        status="active",
        payload={
            "schema_version": 1,
            "user_intent": "first question",
            "known_facts": [
                {
                    "fact": "first question",
                    "source_message_ids": ["user-1"],
                    "confidence": "user_stated",
                }
            ],
            "verified_answers": [
                {
                    "summary": "first answer",
                    "source_message_ids": ["assistant-1"],
                    "citation_ids": ["chunk-1"],
                    "source_verdict": "passed",
                    "effective_date": None,
                    "status": "accepted",
                }
            ],
            "user_constraints": [],
            "open_questions": [],
            "entities": {},
        },
        token_count=20,
    )
    rows = [
        {
            "message_id": "user-2",
            "sequence_number": 3,
            "role": "user",
            "content": "second question",
        },
        {
            "message_id": "assistant-2",
            "sequence_number": 4,
            "role": "assistant",
            "content": "second answer",
            "status": "completed",
            "source_verdict": "passed",
            "citation_ids": ["chunk-2"],
        },
    ]

    draft = build_deterministic_memory(rows, previous_memory=previous, force=True)

    assert {
        (link["source_message_id"], link["relation"]) for link in draft.source_links
    } == {
        ("user-1", "fact"),
        ("assistant-1", "verified_answer"),
        ("user-2", "fact"),
        ("user-2", "open_question"),
        ("assistant-2", "verified_answer"),
    }
