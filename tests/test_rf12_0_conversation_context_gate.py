import json

from traffic_eval.gates.rf12_0_conversation_context_gate import (
    DECISION_READY_LIMITED,
    build_report,
)
from traffic_rag.conversation import (
    build_context_fingerprint,
    build_conversation_state,
    guard_context_answer,
    guard_direct_intake_placement,
    resolve_followup,
)
from traffic_rag.conversation.validator import contains_forbidden_plaintext


CHUNK_ID = "ND-168-2024::dieu_32::khoan_1::diem_b::0004"


def _state(conversation_id: str = "conversation-a"):
    return build_conversation_state(
        user_id="user-a",
        conversation_id=conversation_id,
        rows=[
            {"role": "user", "content": "Diem b khoan 1 Dieu 32?", "sequence_number": 1},
            {
                "role": "assistant",
                "content": "legal answer",
                "sequence_number": 2,
                "message_id": "assistant-1",
                "source_verdict": "passed",
                "citation_ids": [CHUNK_ID],
            },
        ],
    )


def test_followup_resolves_only_from_same_conversation_legal_seed() -> None:
    resolved = resolve_followup("Vay khoan do con hieu luc khong?", _state())
    missing = resolve_followup(
        "Vay khoan do con hieu luc khong?",
        build_conversation_state(user_id="user-a", conversation_id="conversation-b", rows=[]),
    )

    assert resolved.resolved is True
    assert resolved.seed is not None
    assert resolved.seed.seed_chunk_ids == (CHUNK_ID,)
    assert missing.needs_clarification is True
    assert missing.seed is None


def test_vehicle_scope_followup_uses_same_conversation_seed() -> None:
    resolution = resolve_followup("Vậy quy định đó áp dụng cho xe gì?", _state())

    assert resolution.resolved is True
    assert resolution.seed is not None
    assert resolution.seed.seed_chunk_ids == (CHUNK_ID,)


def test_direct_smalltalk_is_not_followup_resolved() -> None:
    resolution = resolve_followup("cam on", _state())
    placement = guard_direct_intake_placement(route="smalltalk", resolver_ran=resolution.is_followup)

    assert resolution.is_followup is False
    assert placement.passed is True


def test_context_guard_blocks_legal_followup_not_required_and_text_evidence() -> None:
    resolution = resolve_followup("Vay khoan do con hieu luc khong?", _state())

    assert guard_context_answer(
        resolution=resolution,
        source_verdict="not_required",
        citations=[],
        citation_audit_ran=False,
    ).passed is False
    assert guard_context_answer(
        resolution=resolution,
        source_verdict="passed",
        citations=[CHUNK_ID],
        used_assistant_text_as_evidence=True,
        citation_audit_ran=True,
    ).code == "assistant_text_used_as_legal_evidence"
    assert guard_context_answer(
        resolution=resolution,
        source_verdict="passed",
        citations=[CHUNK_ID],
        citation_audit_ran=True,
    ).passed is True


def test_context_fingerprint_changes_by_conversation_and_seed() -> None:
    first = build_context_fingerprint(
        conversation_id="conversation-a",
        resolved_legal_units=["ND-168-2024::dieu_32::khoan_1::diem_b"],
        seed_chunk_ids=[CHUNK_ID],
    )
    second = build_context_fingerprint(
        conversation_id="conversation-b",
        resolved_legal_units=["ND-168-2024::dieu_6::khoan_5"],
        seed_chunk_ids=["ND-168-2024::dieu_6::khoan_5::0001"],
    )

    assert first != second


def test_safe_artifacts_do_not_include_plaintext() -> None:
    state = _state()
    artifact = state.safe_artifact()

    assert contains_forbidden_plaintext(artifact, ["Diem b khoan", "legal answer"]) is False
    assert artifact["turns"][0]["content_sha256"]


def test_rf12_gate_writes_privacy_safe_limited_report_locally(tmp_path) -> None:
    report = build_report(out_dir=tmp_path)

    assert report["decision"] == DECISION_READY_LIMITED
    assert report["checks"]["artifacts_are_plaintext_safe"] is True
    assert report["checks"]["cache_hook_detected"] is True
    assert "production_like_persistent_history_not_exercised" in report["limited_reasons"]
    for path in tmp_path.iterdir():
        if path.is_file():
            text = path.read_text(encoding="utf-8")
            assert "Assistant legal answer plaintext" not in text
            assert "Vay khoan do con hieu luc khong?" not in text
    assert json.loads((tmp_path / "context_gate_report.json").read_text(encoding="utf-8"))["decision"]
