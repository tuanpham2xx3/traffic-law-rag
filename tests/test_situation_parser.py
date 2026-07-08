from traffic_rag.query_understanding.situation_parser import parse_situation
from traffic_rag.query_understanding.scenario_router import build_scenario_route


def test_situation_parser_extracts_right_turn_signal_scenario():
    parsed = parse_situation(
        "Tôi đi xe máy rẽ phải khi đèn đỏ, có biển cho phép rẽ phải nhưng không bật xi nhan thì bị phạt không?",
        query_date="2026-07-07",
    )

    assert parsed.query_type == "natural_scenario_lookup"
    assert parsed.vehicle_type == ("xe mô tô", "xe gắn máy")
    assert "rẽ phải khi đèn đỏ" in parsed.actions
    assert "không bật tín hiệu báo rẽ" in parsed.actions
    assert parsed.exceptions == ("có biển cho phép rẽ phải",)
    assert len(parsed.legal_issues) == 2
    assert parsed.retrieval_queries
    assert all(query.startswith("Tôi đi xe máy") for query in parsed.retrieval_queries)
    assert not any("800.000" in issue for issue in parsed.legal_issues)


def test_situation_parser_exact_citation_bypasses_scenario_parse():
    parsed = parse_situation("điểm b khoản 1 Điều 32 Nghị định 168 quy định gì?")

    assert parsed.query_type == "exact_citation_lookup"
    assert "legal_citation_detected_bypass" in parsed.parser_warnings
    assert parsed.retrieval_queries == ()


def test_situation_parser_missing_vehicle_fails_closed():
    parsed = parse_situation("Không bật xi nhan khi rẽ thì bị phạt không?")

    assert parsed.confidence == "low"
    assert parsed.needs_clarification is True
    assert "vehicle_type" in parsed.missing_fields


def test_situation_parser_ambiguous_ontology_fails_closed():
    parsed = parse_situation("Tôi mất bằng lái xe thì có bị phạt không?")

    assert parsed.confidence == "low"
    assert parsed.needs_clarification is True
    assert any(warning.startswith("ambiguous_ontology:mất bằng") for warning in parsed.parser_warnings)


def test_situation_parser_detects_no_driver_license_action():
    parsed = parse_situation("Xe máy không có giấy phép lái xe bị phạt bao nhiêu?")

    assert "không có giấy phép lái xe" in parsed.actions
    assert parsed.missing_fields == ()
    assert len(parsed.issues) == 1
    assert parsed.needs_clarification is False


def test_situation_parser_keeps_passenger_helmet_as_single_issue():
    parsed = parse_situation("Người ngồi sau xe máy không đội mũ bảo hiểm có bị tính trong mức phạt không?")

    assert len(parsed.issues) == 1
    assert parsed.issues[0].actor == ("người ngồi sau",)
    assert parsed.actions == ("không đội mũ bảo hiểm",)


def test_scenario_router_decomposes_red_light_rule_and_penalty():
    route = build_scenario_route("Đèn đỏ cấm đi và xe máy vượt đèn đỏ bị phạt thế nào?")

    assert route.decision == "scenario_decomposed"
    assert route.parse is not None
    assert [issue.action for issue in route.parse.issues] == [
        "tín hiệu đèn đỏ là cấm đi",
        "không chấp hành hiệu lệnh đèn tín hiệu giao thông",
    ]


def test_scenario_router_decomposes_gplx_points_recovery_without_doc_only_bypass():
    route = build_scenario_route("Bị trừ hết điểm GPLX ô tô thì cần kiểm tra và được phục hồi điểm khi nào?")

    assert route.decision == "scenario_decomposed"
    assert route.parse is not None
    assert [issue.action for issue in route.parse.issues] == [
        "đối tượng kiểm tra kiến thức pháp luật phục hồi điểm GPLX",
        "phục hồi điểm GPLX ô tô sau kiểm tra",
    ]


def test_scenario_router_decomposes_registration_and_plate_management():
    route = build_scenario_route("Bán xe phải thu hồi đăng ký, biển số và biển số định danh được quản lý thế nào?")

    assert route.decision == "scenario_decomposed"
    assert route.parse is not None
    assert route.parse.missing_fields == ()
    assert [issue.action for issue in route.parse.issues] == [
        "thu hồi đăng ký biển số khi chuyển quyền sở hữu xe",
        "quản lý biển số định danh khi chuyển quyền sở hữu xe",
    ]


def test_scenario_router_routes_expressway_permission_as_rule_not_penalty():
    route = build_scenario_route("Xe máy có được đi vào cao tốc không và có loại xe nào bị cấm?")

    assert route.decision == "scenario_decomposed"
    assert route.parse is not None
    assert [issue.action for issue in route.parse.issues] == ["xe không được đi trên đường cao tốc"]


def test_scenario_router_decomposes_clear_rf2_action_families():
    queries = [
        "Ô tô có nồng độ cồn cao bị phạt thế nào?",
        "Xe máy đi vào đường cao tốc bị xử lý thế nào?",
        "Ô tô chuyển làn sai quy định bị phạt sao?",
        "Ô tô cải tạo nhưng chưa khai báo bị xử phạt thế nào?",
    ]

    for query in queries:
        route = build_scenario_route(query)
        assert route.decision == "scenario_decomposed"
        assert route.parse is not None
        assert route.parse.missing_fields == ()
        assert route.parse.actions


def test_scenario_router_decomposes_rf2_route_mismatch_patterns():
    cases = {
        "Xe máy chở từ ba người trở lên bị phạt bao nhiêu?": ["chở quá số người quy định"],
        "Rẽ phải phải báo tín hiệu và xe máy không báo rẽ bị phạt thế nào?": [
            "quy tac bao tin hieu khi chuyen huong",
            "không bật tín hiệu báo rẽ",
        ],
        "Xe máy được chở hai người trong trường hợp nào?": ["ngoai le cho toi da hai nguoi tren xe may"],
        "Xe máy rẽ không xi nhan có trường hợp ngoại lệ nào trong quy định phạt không?": [
            "không bật tín hiệu báo rẽ"
        ],
        "Xe chưa qua sử dụng có được miễn kiểm định lần đầu không và trừ xe nào?": [
            "mien kiem dinh lan dau cho xe chua qua su dung"
        ],
        "Chủ xe máy dưới 5 năm có phải đưa xe đi kiểm định khí thải không?": [
            "kiem dinh khi thai xe may duoi 5 nam"
        ],
        "Người đi bộ được qua đường ở đâu?": ["quy tac nguoi di bo qua duong"],
        "Thông tư 65 quy định trách nhiệm thi hành như thế nào?": ["trach nhiem thi hanh thong tu"],
    }

    for query, expected_actions in cases.items():
        route = build_scenario_route(query)
        assert route.decision == "scenario_decomposed"
        assert route.parse is not None
        assert route.parse.missing_fields == ()
        assert [issue.action for issue in route.parse.issues] == expected_actions


def test_situation_parser_routes_wrong_way_when_vehicle_is_known():
    route = build_scenario_route("Xe máy đi ngược chiều bị phạt bao nhiêu?")

    assert route.decision == "scenario_decomposed"
    assert route.parse is not None
    assert "đi ngược chiều" in route.parse.actions
    assert route.parse.parser_warnings == ()


def test_situation_parser_keeps_wrong_way_without_vehicle_closed():
    route = build_scenario_route("Đi ngược chiều bị phạt bao nhiêu?")

    assert route.decision == "fallback_safe_router"
    assert route.parse is not None
    assert "vehicle_type" in route.parse.missing_fields
