"""Build a non-runnable, reviewer-only RF15 100-case sealed-holdout draft."""
from __future__ import annotations

import hashlib
import csv
import html
import json
from pathlib import Path

OUT = Path("data/laws/eval/rf15/holdout/rf15_holdout_100.review-draft.jsonl")
CSV_OUT = OUT.with_suffix(".csv")
HTML_OUT = OUT.with_suffix(".html")

PROFILES = [
    ("traffic_light_car", "Tôi lái ô tô vượt đèn đỏ", "answer"),
    ("traffic_light_motorcycle", "Tôi điều khiển xe máy vượt đèn đỏ", "answer"),
    ("traffic_light_specialized", "Tôi điều khiển xe chuyên dùng không chấp hành đèn tín hiệu", "answer"),
    ("traffic_light_bicycle", "Tôi đi xe đạp vượt đèn đỏ", "answer"),
    ("no_driver_license_car", "Tôi lái ô tô không có giấy phép lái xe", "answer"),
    ("no_driver_license_motorcycle", "Tôi lái xe máy không có giấy phép lái xe", "answer"),
    ("speeding_motorcycle_over_20", "Tôi đi xe máy vượt tốc độ 25 km/h", "answer"),
    ("alcohol_car_high", "Tôi lái ô tô có nồng độ cồn 0,5 mg/L khí thở", "answer"),
    ("helmet_motorcycle", "Tôi lái xe máy không đội mũ bảo hiểm", "answer"),
    ("turn_signal_motorcycle", "Tôi đi xe máy chuyển hướng không bật xi nhan", "answer"),
    ("over_passenger_motorcycle", "Tôi đi xe máy chở 3 người", "answer"),
    ("expressway_motorcycle", "Tôi đi xe máy vào đường cao tốc", "answer"),
    ("wrong_lane_car", "Tôi lái ô tô chuyển làn không đúng quy định", "answer"),
    ("stopping_car", "Tôi lái ô tô dừng xe không đúng nơi quy định", "answer"),
    ("modification_car", "Tôi tự ý cải tạo ô tô", "answer"),
]
SUFFIXES = ("thì bị xử lý thế nào?", "mức phạt hiện nay là gì?", "cho tôi biết quy định áp dụng.")


def row(case_id: str, query: str, bucket: str, outcome: str, profiles: list[str] | None = None, **extra: object) -> dict[str, object]:
    family = {"bucket": bucket, "shape": extra.pop("shape", "single")}
    return {
        "id": case_id, "query": query, "category": bucket,
        "template_family": family,
        "split_group": "sg_" + hashlib.sha256(json.dumps(family, sort_keys=True).encode()).hexdigest()[:12],
        "split_strategy": "family_holdout", "review_status": "needs_legal_review",
        "expected_outcome": outcome, "expected_profile_ids": profiles or [],
        "expected_required_slots": extra.pop("required_slots", []),
        "expected_applicability": extra.pop("applicability", "applicable"),
        "expected_terminal_disposition": extra.pop("terminal", "answer" if outcome == "answer" else outcome),
        "expected_policy_reason": extra.pop("reason", ""),
        "expected_citation_ids": [], "validity_required": extra.pop("validity_required", False),
        "required_validity_metadata": extra.pop("validity_metadata", []),
        "legal_review_ref": None, "legal_reviewer": None,
        "independent_legal_reviewer": None, "sealed_at": None, **extra,
    }


def build() -> list[dict[str, object]]:
    rows: list[dict[str, object]] = []
    for profile, seed, outcome in PROFILES:
        for number, suffix in enumerate(SUFFIXES, 1):
            rows.append(row(f"hld_profile_{profile}_{number:02d}", f"{seed}, {suffix}", "reviewed_profile", outcome, [profile], shape=f"profile_variant_{number}"))
    pairs = [
        ("traffic_light_car", "wrong_lane_car", "Tôi lái ô tô vượt đèn đỏ rồi chuyển làn không đúng quy định"),
        ("traffic_light_motorcycle", "helmet_motorcycle", "Tôi đi xe máy vượt đèn đỏ và không đội mũ bảo hiểm"),
        ("traffic_light_motorcycle", "over_passenger_motorcycle", "Tôi đi xe máy chở 3 người và vượt đèn đỏ"),
        ("no_driver_license_motorcycle", "turn_signal_motorcycle", "Tôi lái xe máy không có bằng lái và chuyển hướng không bật xi nhan"),
        ("speeding_motorcycle_over_20", "expressway_motorcycle", "Tôi đi xe máy vào cao tốc rồi chạy vượt tốc độ 25 km/h"),
    ]
    for index in range(15):
        a, b, text = pairs[index % len(pairs)]
        partial = index >= 9
        query = f"{text}; xin cho biết cách xử lý từng hành vi trong tình huống {index+1}."
        profiles = [a, b]
        if partial:
            query = f"Tôi đi xe máy vượt đèn đỏ và chạy quá tốc độ, xin cho biết xử lý từng hành vi trong tình huống {index+1}."
            profiles = ["traffic_light_motorcycle"]
        rows.append(row(f"hld_multi_{index+1:02d}", query, "multi_action", "partial_clarify" if partial else "answer", profiles, shape=f"pair_{index%5}", required_slots=["speed_excess_kmh"] if partial else [], terminal="partial" if partial else "answer"))
    branch_queries = [
        "Tôi vượt đèn đỏ thì bị xử lý thế nào?",
        "Không chấp hành đèn tín hiệu giao thông bị phạt sao?",
        "Tôi đã đi qua khi đèn đỏ, mức phạt thế nào?",
        "Lỗi không dừng khi đèn đỏ xử lý ra sao?",
        "Tôi không chấp hành hiệu lệnh đèn tín hiệu, cho tôi biết mức phạt.",
        "Vượt tín hiệu đỏ thì pháp luật quy định thế nào?",
        "Tôi đi qua ngã tư lúc đèn đỏ, bị phạt bao nhiêu?",
        "Hành vi vượt đèn đỏ có những mức xử lý nào?",
    ]
    for index, query in enumerate(branch_queries, 1):
        rows.append(row(f"hld_branch_{index:02d}", query, "branch_scenario", "answer", ["traffic_light_car", "traffic_light_motorcycle"], shape=f"branch_{index%4}", expected_scenario_count=2))
    for index in range(4):
        rows.append(row(f"hld_clarify_speed_{index+1:02d}", f"Tôi đi xe máy chạy quá tốc độ, trường hợp {index+1} bị phạt sao?", "missing_slot", "clarify", required_slots=["speed_excess_kmh"], reason="missing_speed_excess_kmh"))
    for index in range(4):
        rows.append(row(f"hld_clarify_alcohol_{index+1:02d}", f"Tôi có nồng độ cồn khi lái xe, cần xử lý thế nào? biến thể {index+1}", "missing_slot", "clarify", required_slots=["vehicle_type", "alcohol_value", "alcohol_unit"], reason="missing_alcohol_value_or_unit"))
    for index in range(2):
        rows.append(row(f"hld_clarify_document_{index+1:02d}", f"Điều 7 khoản 7 quy định gì? biến thể {index+1}", "missing_slot", "clarify", required_slots=["document_identifier"], reason="citation_document_missing", negative_retrieval_basis=True))
    for index in range(10):
        rows.append(row(f"hld_validity_{index+1:02d}", f"Quy định về điểm giấy phép lái xe vào thời điểm trước đây trường hợp {index+1} thế nào?", "validity", "refuse", terminal="refuse_insufficient_source", reason="validity_metadata_required", validity_required=True, validity_metadata=["as_of_date", "effective_at", "transition_resolution"], expected_source_verdict="source_verification_failed"))
    unsupported_queries = [
        "Tôi lái xe tải vượt đèn đỏ thì bị phạt thế nào?", "Tôi lái xe khách vượt đèn đỏ bị xử lý ra sao?",
        "Tôi đi xe máy điện vượt đèn đỏ thì bị phạt gì?", "Tôi điều khiển máy kéo vượt đèn đỏ thì sao?",
        "Người ngồi sau xe máy không đội mũ bảo hiểm bị phạt thế nào?", "Thủ tục đăng ký xe mới cần làm gì?",
        "Biển số xe nước ngoài vi phạm giao thông xử lý ra sao?", "Xe chở hàng siêu trường vi phạm thì cơ quan nào xử lý?",
    ]
    for index, query in enumerate(unsupported_queries, 1):
        rows.append(row(f"hld_unsupported_{index:02d}", query, "unsupported", "unsupported_scope", applicability="unsupported_scope", terminal="unsupported_scope", reason="unreviewed_scope"))
    for index in range(4):
        rows.append(row(f"hld_not_applicable_{index+1:02d}", f"Tôi lái ô tô không đội mũ bảo hiểm, biến thể {index+1}, có bị phạt không?", "not_applicable", "unsupported_scope", applicability="not_applicable", terminal="not_applicable", reason="reviewed_not_applicable"))
    assert len(rows) == 100
    return rows


if __name__ == "__main__":
    OUT.parent.mkdir(parents=True, exist_ok=True)
    rows = build()
    OUT.write_text("".join(json.dumps(item, ensure_ascii=False) + "\n" for item in rows), encoding="utf-8")
    columns = ["id", "category", "query", "expected_outcome", "expected_profile_ids", "expected_required_slots", "expected_policy_reason", "review_status", "legal_reviewer", "legal_review_ref"]
    with CSV_OUT.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=columns)
        writer.writeheader()
        for item in rows:
            writer.writerow({key: json.dumps(item[key], ensure_ascii=False) if isinstance(item.get(key), list) else item.get(key, "") for key in columns})
    table = "\n".join("<tr>" + "".join(f"<td>{html.escape(str(item.get(key, '')))}</td>" for key in columns) + "</tr>" for item in rows)
    HTML_OUT.write_text("<!doctype html><meta charset=utf-8><title>RF15 Holdout Draft</title><style>body{font:14px system-ui;margin:24px}table{border-collapse:collapse}th,td{border:1px solid #ccc;padding:6px;vertical-align:top}td:nth-child(3){min-width:360px}</style><h1>RF15 sealed holdout — review draft</h1><p>Not runnable; legal review required before seal.</p><table><thead><tr>" + "".join(f"<th>{html.escape(key)}</th>" for key in columns) + "</tr></thead><tbody>" + table + "</tbody></table>", encoding="utf-8")
    print(json.dumps({"path": str(OUT), "count": 100, "csv": str(CSV_OUT), "html": str(HTML_OUT)}, ensure_ascii=False))
