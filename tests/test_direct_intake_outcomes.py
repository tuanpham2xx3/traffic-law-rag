from traffic_rag.api.app import _direct_intake_result


def test_direct_intake_refusal_has_typed_terminal_outcome() -> None:
    result = _direct_intake_result(
        request_id="request-1",
        answer="Mình không thể hỗ trợ yêu cầu này.",
        applied_tags=[],
        route="unsafe",
        reason_code="prompt_injection",
        task_role="chore_hard",
        policy="refuse",
    )

    assert result["ok"] is False
    assert result["status"] == "refused"
    assert result["stage"] == "refused"
    assert result["outcome"]["type"] == "security_refusal"
    assert result["error"]["class"] == "security_refusal"


def test_direct_intake_clarification_has_actionable_payload() -> None:
    result = _direct_intake_result(
        request_id="request-clarification",
        answer="Bạn đang hỏi giấy tờ nào và dùng loại xe gì?",
        applied_tags=[],
        route="clarification",
        reason_code="missing_legal_situation",
        task_role="chore_hard",
    )

    assert result["ok"] is True
    assert result["status"] == "needs_clarification"
    assert result["clarification"]["question"] == result["answer"]
    assert result["clarification"]["slot"] == "legal_situation"


def test_direct_intake_safe_reply_remains_completed() -> None:
    result = _direct_intake_result(
        request_id="request-2",
        answer="Bạn cứ hỏi tiếp nhé.",
        applied_tags=[],
        route="onboarding",
        reason_code="conversation_permission",
        task_role="smalltalk",
    )

    assert result["ok"] is True
    assert result["status"] == "completed"
    assert result["outcome"] is None
    assert result["error"] is None
