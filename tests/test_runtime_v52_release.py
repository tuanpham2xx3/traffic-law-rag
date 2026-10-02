from traffic_rag.runtime.reviewed_general_answers import contextualize_reviewed_followup, reviewed_general_answer


def test_broad_alcohol_accident_question_has_reviewed_general_answer():
    result = reviewed_general_answer("Tôi uống bia say và gây tai nạn, phạt như nào?")

    assert result is not None
    assert result["ok"] is True
    assert result["status"] == "completed"
    assert "ô tô" in result["answer"].lower()
    assert "xe máy" in result["answer"].lower()
    assert "tai nạn" in result["answer"].lower()
    assert result["citations"]
    assert result["profile"] == "broad_alcohol_with_accident"


def test_unrelated_question_does_not_match_reviewed_alcohol_answer():
    assert reviewed_general_answer("Thủ tục đổi giấy phép lái xe thế nào?") is None


def test_broad_alcohol_question_without_measurement_has_general_answer():
    result = reviewed_general_answer("Tôi uống rượu rồi, phạt sao?")

    assert result is not None
    assert result["profile"] == "broad_alcohol_general"
    assert "ô tô" in result["answer"].lower()
    assert "xe máy" in result["answer"].lower()
    assert result["citations"]


def test_precise_alcohol_measurement_is_left_to_exact_legal_flow():
    assert reviewed_general_answer("Ô tô đo được 0,45 mg/L khí thở phạt sao?") is None


def test_vehicle_only_followup_is_joined_to_previous_alcohol_question():
    query = contextualize_reviewed_followup(
        "tôi đi xe máy",
        [{"role": "user", "content": "tôi uống rượu rồi, phạt sao"}],
    )

    assert query == "tôi uống rượu rồi, phạt sao tôi đi xe máy"
    result = reviewed_general_answer(query)
    assert result is not None
    assert result["profile"] == "broad_alcohol_motorcycle"
    assert len(result["citations"]) == 3


def test_vehicle_only_message_without_legal_context_is_unchanged():
    assert contextualize_reviewed_followup("tôi đi xe máy", []) == "tôi đi xe máy"
