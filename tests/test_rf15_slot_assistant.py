from traffic_rag.query_understanding.rf15_planner import extract_situation
from traffic_rag.query_understanding.rf15_slot_assistant import SlotAssistResult, fuse_slot_assist, needs_situation_assist, needs_slot_assist, validate_slot_assist_response


def test_slot_assistant_response_requires_bounded_structured_slots() -> None:
    value = validate_slot_assist_response({
        "slots": {"vehicle_type": {"value": "motorcycle", "source_span": "xe Vision", "confidence": 0.97}},
        "candidate_actions": [],
        "missing_slots": [],
        "suggested_question": None,
    })
    assert value["slots"]["vehicle_type"]["value"] == "motorcycle"


def test_slot_fusion_accepts_only_span_grounded_non_conflicting_values() -> None:
    situation = extract_situation("xe Vision vua vuot den do")
    assert needs_slot_assist(situation) is True
    fused, trace = fuse_slot_assist(
        query="xe Vision vua vuot den do",
        situation=situation,
        result=SlotAssistResult(
            candidate_slots={"vehicle_type": {"value": "motorcycle", "source_span": "xe Vision", "confidence": 0.97}},
            candidate_actions=(),
            missing_slots=(),
            suggested_question=None,
            meta={},
        ),
    )
    assert fused.vehicle_type == "motorcycle"
    assert trace["accepted_slots"] == ["vehicle_type"]


def test_slot_fusion_rejects_an_unsupported_span_and_keeps_rule_value() -> None:
    situation = extract_situation("xe may vuot den do")
    fused, trace = fuse_slot_assist(
        query="xe may vuot den do",
        situation=situation,
        result=SlotAssistResult(
            candidate_slots={"vehicle_type": {"value": "car", "source_span": "xe tai", "confidence": 0.98}},
            candidate_actions=(),
            missing_slots=(),
            suggested_question=None,
            meta={},
        ),
    )
    assert fused.vehicle_type == "motorcycle"
    assert trace["rejected_slots"]["vehicle_type"] == "source_span_not_in_user_message"


def test_action_fusion_accepts_only_user_grounded_actions() -> None:
    situation = extract_situation("toi cho xe may 4 nguoi va vuot den do")
    _, trace = fuse_slot_assist(
        query="toi cho xe may 4 nguoi va vuot den do",
        situation=situation,
        result=SlotAssistResult(
            candidate_slots={},
            candidate_actions=({"type": "over_passenger_limit", "source_span": "cho xe may 4 nguoi", "confidence": 0.98},),
            missing_slots=(),
            suggested_question=None,
            meta={},
        ),
    )
    assert trace["accepted_actions"] == ["over_passenger_limit"]


def test_colloquial_traffic_question_requests_llm_interpretation_when_rules_miss() -> None:
    situation = extract_situation("say rồi lái xe có sao không")
    assert situation.violation_type == "alcohol"
    assert needs_situation_assist("say rồi lái xe có sao không", situation) is True


def test_unrelated_conversation_does_not_request_legal_interpretation() -> None:
    situation = extract_situation("hãy viết một bài thơ mùa thu")
    assert situation.violation_type is None
    assert needs_situation_assist("hãy viết một bài thơ mùa thu", situation) is False
