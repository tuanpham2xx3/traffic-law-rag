from __future__ import annotations

from traffic_rag.runtime.conversation_memory import assemble_recent_context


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
