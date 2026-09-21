from traffic_rag.query_understanding.query_decomposer import decompose_query, detect_actions


def test_decomposer_splits_driver_passenger_helmet_and_red_light():
    issues = decompose_query(
        "Tôi đi xe máy không đội mũ, chở bạn cũng không đội mũ, lại vượt đèn đỏ thì phạt sao?",
        vehicle_type=("xe mô tô", "xe gắn máy"),
        normalized_terms=("không đội mũ bảo hiểm", "đèn tín hiệu giao thông"),
    )

    assert [issue.issue_id for issue in issues] == ["issue_1", "issue_2", "issue_3"]
    assert issues[0].actor == ("người điều khiển",)
    assert issues[1].actor == ("người ngồi sau",)
    assert issues[2].action == "không chấp hành hiệu lệnh đèn tín hiệu giao thông"
    assert all(issue.retrieval_query.startswith("Tôi đi xe máy") for issue in issues)


def test_decomposer_keeps_exception_scope_on_right_turn_issue_only():
    issues = decompose_query(
        "Tôi đi xe máy rẽ phải khi đèn đỏ, có biển cho phép rẽ phải nhưng không bật xi nhan thì bị phạt không?",
        vehicle_type=("xe mô tô", "xe gắn máy"),
        normalized_terms=("tín hiệu báo rẽ",),
    )

    assert len(issues) == 2
    assert issues[0].action == "rẽ phải khi đèn đỏ"
    assert issues[0].exceptions == ("có biển cho phép rẽ phải",)
    assert issues[1].action == "không bật tín hiệu báo rẽ"
    assert issues[1].exceptions == ()


def test_decomposer_splits_four_passengers_and_red_light() -> None:
    issues = decompose_query(
        "toi cho xe may 4 nguoi va vuot den do",
        vehicle_type=("xe may",),
    )

    assert len(issues) == 2
    assert issues[0].source_span
    assert issues[1].source_span
    assert len(detect_actions("toi cho xe may 4 nguoi va vuot den do")) == 2


def test_decomposer_recognizes_reviewed_aliases_without_guessing_speed_band() -> None:
    assert "điều khiển xe chạy quá tốc độ quy định" in detect_actions("xe may chay qua 20 km/h bi xu phat sao")
    assert "điều khiển xe có nồng độ cồn" in detect_actions("toi lai o to do 0.40 mg/l khi tho thi sao")
    assert "không có giấy phép lái xe" in detect_actions("chua co GPLX lai xe may bi phat sao")
def test_free_form_alcohol_wording_seeds_canonical_legal_retrieval_terms() -> None:
    from traffic_rag.query_understanding.situation_parser import parse_situation

    for query in ("say ruou phat nhu nao", "uống bia rồi lái xe bị phạt sao?", "tôi uống rượu và lái xe"):
        issue = parse_situation(query).issues[0]
        assert "nồng độ cồn" in issue.retrieval_query
        assert "Nghị định 168/2024" in issue.retrieval_query
