from traffic_rag.query_understanding.rf15_continuation import resolve_reply, resumed_query, storage_slots


def test_rf15_speed_followup_accepts_only_deterministic_excess_speed() -> None:
    stored = storage_slots(
        original_message="toi lai xe may vuot den do va chay qua toc do",
        pending={
            "case_id": "vehicle_motorcycle",
            "issue_id": "issue_2",
            "clarification_key": "rf15.speeding.speed_excess_kmh",
            "missing_slots": ["speed_excess_kmh"],
        },
    )
    accepted, resume = resolve_reply(stored_slots=stored, message="toi vuot 25 km/h")
    assert resume == {
        "case_id": "vehicle_motorcycle",
        "issue_id": "issue_2",
        "clarification_key": "rf15.speeding.speed_excess_kmh",
        "missing_slots": ["speed_excess_kmh"],
    }
    assert "vuot toc do 25 km/h" in resumed_query(accepted).casefold()


def test_rf15_speed_followup_refuses_unparsed_value() -> None:
    stored = storage_slots(
        original_message="toi lai xe may chay qua toc do",
        pending={"case_id": "vehicle_motorcycle", "issue_id": "issue_1", "clarification_key": "x", "missing_slots": ["speed_excess_kmh"]},
    )
    _, resume = resolve_reply(stored_slots=stored, message="nhanh lam")
    assert resume is None
