"""Rule-based decomposition of natural traffic-law scenarios."""

from __future__ import annotations

import re

from traffic_corpus.chunking.bm25 import strip_vietnamese_accents

from traffic_rag.query_understanding.scenario_schema import LegalIssue


def _no_driver_license(folded: str) -> bool:
    return (
        "khong co giay phep lai xe" in folded
        or "chua co giay phep lai xe" in folded
        or "khong co gplx" in folded
        or "chua co gplx" in folded
        or "khong co bang lai" in folded
        or "chua co bang lai" in folded
        or "khong bang lai" in folded
    )


def _expired_driver_license(folded: str) -> bool:
    return "het han" in folded and any(
        term in folded for term in ("giay phep lai xe", "gplx", "bang lai")
    )


def _rental_driver_license_condition(folded: str) -> bool:
    return (
        any(term in folded for term in ("cho thue xe tu lai", "thue xe tu lai"))
        and any(term in folded for term in ("giay phep lai xe", "gplx", "bang lai"))
        and any(term in folded for term in ("dieu kien", "dap ung", "duoc giao xe"))
    )


def _alcohol_violation(folded: str) -> bool:
    return (
        "nong do con" in folded
        or "say ruou" in folded
        or ("mg/l" in folded and any(term in folded for term in ("do ", "con", "ruou", "bia")))
        or ("mg/100" in folded and any(term in folded for term in ("do ", "con", "ruou", "bia")))
    )


def _speeding_violation(folded: str) -> bool:
    return (
        "qua toc do" in folded
        or "vuot toc do" in folded
        or "vuot toc" in folded
        or re.search(r"\bvuot\s+dung\s+\d+(?:[,.]\d+)?\s*km\s*/?\s*h\b", folded) is not None
        # This wording proves a speed-related legal question but not that the
        # stated number is the amount over the legal limit.
        or re.search(r"\bchay\s+qua\s+\d+(?:[,.]\d+)?\s*km\s*/?\s*h\b", folded) is not None
    )


def _wrong_way(folded: str) -> bool:
    return "di nguoc chieu" in folded


def _enter_expressway(folded: str) -> bool:
    return "cao toc" in folded and ("di vao" in folded or "vao duong" in folded or "vao cao toc" in folded)


def _wrong_lane_change(folded: str) -> bool:
    return "chuyen lan" in folded and ("sai" in folded or "khong dung" in folded or "khong co tin hieu" in folded)


def _stopping_on_carriageway(folded: str) -> bool:
    return ("dung" in folded or "do" in folded) and "phan duong xe chay" in folded


def _no_modification_declaration(folded: str) -> bool:
    return "cai tao" in folded and ("khong khai bao" in folded or "chua khai bao" in folded)


def _red_light_rule(folded: str) -> bool:
    return "den do" in folded and "cam di" in folded


def _red_light_violation(folded: str) -> bool:
    return (
        "vuot den do" in folded
        or "vuot tin hieu do" in folded
        or ("den do" in folded and "khong chap hanh" in folded)
        or ("tin hieu do" in folded and "khong chap hanh" in folded)
        or "khong chap hanh hieu lenh den tin hieu" in folded
        or (("di qua khi den tin hieu" in folded or "di qua khi tin hieu" in folded) and "do" in folded)
    )


def _expressway_vehicle_restriction(folded: str) -> bool:
    return "cao toc" in folded and ("co duoc" in folded or "bi cam" in folded or "loai xe nao" in folded)


def _license_points_recovery(folded: str) -> bool:
    return ("tru het diem" in folded or "phuc hoi diem" in folded) and ("gplx" in folded or "giay phep lai xe" in folded)


def _ownership_transfer_revocation(folded: str) -> bool:
    return ("ban xe" in folded or "chuyen quyen so huu" in folded) and "thu hoi" in folded and (
        "dang ky" in folded or "bien so" in folded
    )


def _identification_plate_management(folded: str) -> bool:
    return "bien so dinh danh" in folded and ("quan ly" in folded or "giu lai" in folded or "thu hoi" in folded)


def _turn_signal_rule(folded: str) -> bool:
    return "re" in folded and "phai bao tin hieu" in folded


def _missing_turn_signal(folded: str) -> bool:
    return ("xi nhan" in folded or "tin hieu bao re" in folded or "bao re" in folded) and (
        "khong bat" in folded or "khong co" in folded or "khong bao" in folded or "khong xi nhan" in folded
    )


def _two_passenger_exception(folded: str) -> bool:
    return "xe may" in folded and ("cho hai nguoi" in folded or "cho 2 nguoi" in folded) and (
        "truong hop nao" in folded or "duoc" in folded
    )


def _over_passenger_limit(folded: str) -> bool:
    """Detect explicit passenger counts above the motorcycle exception band."""
    return re.search(r"\bcho\s+(?:xe\s+may\s+)?(?:tu\s+)?(?:[3-9]|ba|bon|nam|sau|bay|tam|chin)\b", folded) is not None or "cho qua so nguoi" in folded


def _first_inspection_exemption(folded: str) -> bool:
    return "chua qua su dung" in folded and "kiem dinh" in folded and ("mien" in folded or "lan dau" in folded)


def _motorcycle_emission_under_5_years(folded: str) -> bool:
    return ("xe may" in folded or "mo to" in folded or "gan may" in folded) and "khi thai" in folded and (
        "duoi 5 nam" in folded or "duoi nam nam" in folded or "den 05 nam" in folded
    )


def _motorcycle_emission_over_5_years(folded: str) -> bool:
    return ("xe may" in folded or "mo to" in folded or "gan may" in folded) and "khi thai" in folded and (
        "tren 5 nam" in folded or "tren 05 nam" in folded or "qua 5 nam" in folded or "tu 5 nam" in folded
    )


def _priority_vehicle_list(folded: str) -> bool:
    return "xe uu tien" in folded and any(term in folded for term in ("gom", "loai nao", "danh sach", "nhung xe"))


def _pedestrian_crossing_rule(folded: str) -> bool:
    return "nguoi di bo" in folded and ("qua duong" in folded or "sang duong" in folded)


def _implementation_responsibility(folded: str) -> bool:
    return "trach nhiem thi hanh" in folded


def additive_retrieval_query(original_query: str, *parts: str) -> str:
    additions = " ".join(dict.fromkeys(part for part in parts if part))
    return original_query if not additions else f"{original_query} {additions}".strip()


def detect_conditions(query: str) -> tuple[str, ...]:
    folded = strip_vietnamese_accents(query)
    conditions: list[str] = []
    if "den do" in folded or "den tin hieu" in folded or "tin hieu do" in folded:
        conditions.append("đèn tín hiệu giao thông màu đỏ")
    return tuple(conditions)


def detect_exceptions(query: str) -> tuple[str, ...]:
    folded = strip_vietnamese_accents(query)
    exceptions: list[str] = []
    if "bien cho phep re phai" in folded or ("cho phep re phai" in folded and "bien" in folded):
        exceptions.append("có biển cho phép rẽ phải")
    return tuple(exceptions)


def detect_actions(query: str) -> tuple[str, ...]:
    folded = strip_vietnamese_accents(query)
    actions: list[str] = []
    if _red_light_rule(folded):
        actions.append("tín hiệu đèn đỏ là cấm đi")
    if "re phai" in folded and "den do" in folded:
        actions.append("rẽ phải khi đèn đỏ")
    elif _red_light_violation(folded):
        actions.append("không chấp hành hiệu lệnh đèn tín hiệu giao thông")
    if _turn_signal_rule(folded):
        actions.append("quy tac bao tin hieu khi chuyen huong")
    if _missing_turn_signal(folded):
        actions.append("không bật tín hiệu báo rẽ")
    if "khong doi mu" in folded or "khong mu" in folded:
        actions.append("không đội mũ bảo hiểm")
    if _over_passenger_limit(folded):
        actions.append("chở quá số người quy định")
    if _two_passenger_exception(folded):
        actions.append("ngoai le cho toi da hai nguoi tren xe may")
    if _speeding_violation(folded):
        actions.append("điều khiển xe chạy quá tốc độ quy định")
    if _expired_driver_license(folded):
        actions.append(
            "giấy phép lái xe hết hạn dưới một năm"
            if re.search(r"\bduoi\s+(?:0?1|mot)\s+nam\b", folded)
            else "giấy phép lái xe hết hạn"
        )
    elif _no_driver_license(folded):
        actions.append("không có giấy phép lái xe")
    if _rental_driver_license_condition(folded):
        actions.append("điều kiện giấy phép lái xe khi thuê xe tự lái")
    if "mat bang" in folded:
        actions.append("mất giấy phép lái xe")
    if _alcohol_violation(folded):
        actions.append("điều khiển xe có nồng độ cồn")
    if _wrong_way(folded):
        actions.append("đi ngược chiều")
    if _enter_expressway(folded):
        actions.append("đi vào đường cao tốc")
    if _wrong_lane_change(folded):
        actions.append("chuyển làn không đúng quy định")
    if _stopping_on_carriageway(folded):
        actions.append("dừng đỗ trên phần đường xe chạy")
    if _no_modification_declaration(folded):
        actions.append("không khai báo trước khi cải tạo xe")
    elif "cai tao" in folded:
        actions.append("cải tạo xe")
    if _license_points_recovery(folded):
        actions.append("đối tượng kiểm tra kiến thức pháp luật phục hồi điểm GPLX")
        actions.append("phục hồi điểm GPLX ô tô sau kiểm tra")
    if _ownership_transfer_revocation(folded):
        actions.append("thu hồi đăng ký biển số khi chuyển quyền sở hữu xe")
    if _identification_plate_management(folded):
        actions.append("quản lý biển số định danh khi chuyển quyền sở hữu xe")
    if _expressway_vehicle_restriction(folded):
        actions.append("xe không được đi trên đường cao tốc")
    if _first_inspection_exemption(folded):
        actions.append("mien kiem dinh lan dau cho xe chua qua su dung")
    if _motorcycle_emission_under_5_years(folded):
        actions.append("kiem dinh khi thai xe may duoi 5 nam")
    if _motorcycle_emission_over_5_years(folded):
        actions.append("kiem dinh khi thai xe may tren 5 nam")
    if _priority_vehicle_list(folded):
        actions.append("danh sach xe uu tien")
    if _pedestrian_crossing_rule(folded):
        actions.append("quy tac nguoi di bo qua duong")
    if _implementation_responsibility(folded):
        actions.append("trach nhiem thi hanh thong tu")
    return tuple(dict.fromkeys(actions))


def decompose_query(
    query: str,
    *,
    vehicle_type: tuple[str, ...],
    normalized_terms: tuple[str, ...] = (),
) -> tuple[LegalIssue, ...]:
    folded = strip_vietnamese_accents(query)
    conditions = detect_conditions(query)
    exceptions = detect_exceptions(query)
    issues: list[LegalIssue] = []

    def add_issue(
        action: str,
        *,
        actor: tuple[str, ...] = ("người điều khiển",),
        issue_conditions: tuple[str, ...] = (),
        issue_exceptions: tuple[str, ...] = (),
        issue_vehicle_type: tuple[str, ...] | None = None,
        source_span: str = "",
    ) -> None:
        issue_id = f"issue_{len(issues) + 1}"
        effective_vehicle_type = issue_vehicle_type if issue_vehicle_type is not None else vehicle_type
        query_parts = [*effective_vehicle_type, action, *issue_conditions, *issue_exceptions, *normalized_terms]
        issues.append(
            LegalIssue(
                issue_id=issue_id,
                action=action,
                vehicle_type=effective_vehicle_type,
                actor=actor,
                conditions=issue_conditions,
                exceptions=issue_exceptions,
                retrieval_query=additive_retrieval_query(query, *query_parts),
                source_span=source_span or action,
            )
        )

    if _red_light_rule(folded):
        add_issue(
            "tín hiệu đèn đỏ là cấm đi",
            actor=("người tham gia giao thông",),
            source_span="đèn đỏ cấm đi",
        )

    if "khong doi mu" in folded or "khong mu" in folded:
        passenger_signal = "cho ban" in folded or "nguoi ngoi sau" in folded or "nguoi duoc cho" in folded
        driver_signal = "toi" in folded or "nguoi dieu khien" in folded or "nguoi lai" in folded or not passenger_signal
        if driver_signal:
            add_issue("không đội mũ bảo hiểm", actor=("người điều khiển",), source_span="không đội mũ")
        if passenger_signal and ("cung khong doi mu" in folded or "nguoi ngoi sau" in folded):
            add_issue("không đội mũ bảo hiểm", actor=("người ngồi sau",), source_span="người ngồi sau không đội mũ")

    if "re phai" in folded and "den do" in folded:
        add_issue(
            "rẽ phải khi đèn đỏ",
            issue_conditions=conditions,
            issue_exceptions=exceptions,
            source_span="rẽ phải khi đèn đỏ",
        )
    elif _red_light_violation(folded):
        add_issue(
            "không chấp hành hiệu lệnh đèn tín hiệu giao thông",
            issue_conditions=conditions,
            source_span="vượt đèn đỏ",
        )

    if _turn_signal_rule(folded):
        add_issue(
            "quy tac bao tin hieu khi chuyen huong",
            source_span="phải báo tín hiệu",
        )

    if _missing_turn_signal(folded):
        add_issue("không bật tín hiệu báo rẽ", source_span="không bật xi nhan")

    if _over_passenger_limit(folded):
        add_issue("chở quá số người quy định", source_span="chở quá số người")

    if _two_passenger_exception(folded):
        add_issue(
            "ngoai le cho toi da hai nguoi tren xe may",
            source_span="chở hai người",
        )

    if _speeding_violation(folded):
        add_issue("điều khiển xe chạy quá tốc độ quy định", source_span="quá tốc độ")

    if _expired_driver_license(folded):
        expired_action = (
            "giấy phép lái xe hết hạn dưới một năm"
            if re.search(r"\bduoi\s+(?:0?1|mot)\s+nam\b", folded)
            else "giấy phép lái xe hết hạn"
        )
        add_issue(expired_action, source_span="giấy phép lái xe hết hạn")
    elif _no_driver_license(folded):
        add_issue("không có giấy phép lái xe", source_span="không có giấy phép lái xe")

    if _rental_driver_license_condition(folded):
        add_issue(
            "điều kiện giấy phép lái xe khi thuê xe tự lái",
            actor=("đơn vị cho thuê xe tự lái", "người thuê xe"),
            source_span="giấy phép lái xe của người thuê xe tự lái",
        )

    if "mat bang" in folded:
        add_issue("mất giấy phép lái xe", source_span="mất bằng")

    if _alcohol_violation(folded):
        add_issue("điều khiển xe có nồng độ cồn", source_span="nồng độ cồn")

    if _wrong_way(folded):
        add_issue("đi ngược chiều", source_span="đi ngược chiều")

    if _enter_expressway(folded) and not _expressway_vehicle_restriction(folded):
        add_issue("đi vào đường cao tốc", source_span="đi vào cao tốc")

    if _wrong_lane_change(folded):
        add_issue("chuyển làn không đúng quy định", source_span="chuyển làn")

    if _stopping_on_carriageway(folded):
        add_issue("dừng đỗ trên phần đường xe chạy", source_span="dừng đỗ trên phần đường xe chạy")

    if _no_modification_declaration(folded):
        add_issue(
            "không khai báo trước khi cải tạo xe",
            issue_vehicle_type=vehicle_type or ("xe ô tô",),
            source_span="cải tạo xe",
        )
    elif "cai tao" in folded:
        add_issue("cải tạo xe", source_span="cải tạo")
    elif "cai tao" in folded:
        add_issue("cải tạo xe", source_span="cải tạo")

    if _license_points_recovery(folded):
        add_issue(
            "đối tượng kiểm tra kiến thức pháp luật phục hồi điểm GPLX",
            issue_vehicle_type=vehicle_type or ("xe ô tô",),
            source_span="kiểm tra phục hồi điểm GPLX",
        )
        add_issue(
            "phục hồi điểm GPLX ô tô sau kiểm tra",
            issue_vehicle_type=vehicle_type or ("xe ô tô",),
            source_span="phục hồi điểm GPLX ô tô",
        )

    if _ownership_transfer_revocation(folded):
        add_issue(
            "thu hồi đăng ký biển số khi chuyển quyền sở hữu xe",
            actor=("chủ xe",),
            issue_vehicle_type=vehicle_type or ("xe ô tô",),
            source_span="thu hồi đăng ký biển số",
        )

    if _identification_plate_management(folded):
        add_issue(
            "quản lý biển số định danh khi chuyển quyền sở hữu xe",
            actor=("chủ xe",),
            issue_vehicle_type=vehicle_type or ("xe ô tô",),
            source_span="biển số định danh",
        )

    if _expressway_vehicle_restriction(folded):
        add_issue("xe không được đi trên đường cao tốc", source_span="xe máy có được đi vào cao tốc")

    if _first_inspection_exemption(folded):
        add_issue(
            "mien kiem dinh lan dau cho xe chua qua su dung",
            actor=("chu xe",),
            issue_vehicle_type=vehicle_type or ("xe ô tô",),
            source_span="miễn kiểm định lần đầu",
        )

    if _motorcycle_emission_under_5_years(folded):
        add_issue(
            "kiem dinh khi thai xe may duoi 5 nam",
            actor=("chu xe",),
            source_span="kiểm định khí thải",
        )

    if _motorcycle_emission_over_5_years(folded):
        add_issue(
            "kiem dinh khi thai xe may tren 5 nam",
            actor=("chu xe",),
            source_span="kiểm định khí thải xe máy trên 5 năm",
        )

    if _priority_vehicle_list(folded):
        add_issue(
            "danh sach xe uu tien",
            actor=("nguoi tham gia giao thong",),
            issue_vehicle_type=(),
            source_span="xe ưu tiên gồm những loại nào",
        )

    if _pedestrian_crossing_rule(folded):
        add_issue(
            "quy tac nguoi di bo qua duong",
            actor=("nguoi di bo",),
            issue_vehicle_type=(),
            source_span="người đi bộ qua đường",
        )

    if _implementation_responsibility(folded):
        add_issue(
            "trach nhiem thi hanh thong tu",
            actor=("van ban phap luat",),
            issue_vehicle_type=(),
            source_span="trách nhiệm thi hành",
        )

    return tuple(issues)


def legal_question_for_issue(issue: LegalIssue) -> str:
    actor = issue.actor[0] if issue.actor else "người tham gia giao thông"
    if issue.exceptions:
        return f"{actor} {issue.action} trong trường hợp {', '.join(issue.exceptions)} có bị xử phạt không"
    return f"{actor} {issue.action} có bị xử phạt không"
