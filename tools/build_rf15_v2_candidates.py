"""Deterministically build corpus-grounded RF15-v2 candidate fixture data.

This creates review candidates only.  It never changes RF15 runtime/profile code
and refuses to emit a runnable row when it cannot attach a real corpus chunk.
"""
from __future__ import annotations

import json
import hashlib
import re
from collections import Counter
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
CORPUS = ROOT / "data/laws/runtime/corpus/current/corpus_v1_chunks.jsonl"
OUT = ROOT / "data/laws/eval/rf15/fixtures/rf15_v2_corpus_300.candidates.jsonl"
REVIEW = ROOT / "data/laws/eval/rf15/fixtures/rf15_v2_unresolved_candidates.jsonl"


def chunks() -> list[dict]:
    return [json.loads(line) for line in CORPUS.read_text(encoding="utf-8").splitlines() if line.strip()]


def source(index: list[dict], doc: str, *terms: str) -> dict:
    wanted = [term.casefold() for term in terms]
    matches = [item for item in index if item["doc_id"] == doc]
    ranked = sorted(matches, key=lambda item: sum(term in (item.get("text") or "").casefold() for term in wanted), reverse=True)
    if not ranked or not any(term in (ranked[0].get("text") or "").casefold() for term in wanted):
        raise LookupError(f"no source for {doc}:{terms}")
    item = ranked[0]
    return {"document_ids": [item["doc_id"]], "chunk_ids": [item["chunk_id"]]}


def exact_source(index: list[dict], *chunk_ids: str) -> dict:
    by_id = {item["chunk_id"]: item for item in index}
    selected = [by_id[chunk_id] for chunk_id in chunk_ids]
    return {"document_ids": sorted({item["doc_id"] for item in selected}), "chunk_ids": list(chunk_ids)}


def _required_slots(reason: str) -> list[str]:
    return {
        "missing_speed_excess_kmh": ["speed_excess_kmh"],
        "missing_alcohol_value_or_unit": ["vehicle_type", "alcohol_value", "alcohol_unit"],
        "citation_document_missing": ["document_identifier"],
        "one_verified_one_missing_slot": ["speed_excess_kmh"],
    }.get(reason, [])


def _required_evidence(reason: str) -> list[str]:
    """A supplied date cannot replace corpus proof of legal validity."""
    return ["validity_metadata"] if reason == "validity_metadata_required" else []


def row(group: str, number: int, query: str, outcome: str, intent: str | None, vehicle: str | None, disposition: str, reason: str, basis: dict) -> dict:
    return {
        "id": f"v2_{group}_{number:03d}", "category": group, "query": query,
        "expected_outcome": outcome,
        "expected_plan": {"required_slots": _required_slots(reason), "intent": intent},
        "expected_required_evidence": _required_evidence(reason),
        "expected_leaf_rules": [{"intent": intent, "vehicle_type": vehicle, "expected_disposition": disposition}],
        "expected_source_verdict": {"answer": "passed", "clarify": "clarification_required", "partial_clarify": "passed", "unsupported_scope": "unsupported_scope", "refuse": "source_verification_failed"}[outcome],
        "expected_policy_reason": reason, "source_basis": basis,
        "notes": "Candidate corpus-grounded oracle; requires independent RF15-v2 review.",
    }


def build(index: list[dict]) -> list[dict]:
    signal_basis = {
        "car": exact_source(index, "ND-168-2024::dieu_6::khoan_9::diem_b::0112"),
        "motorcycle": exact_source(index, "ND-168-2024::dieu_7::khoan_7::diem_c::0164"),
        "specialized": exact_source(index, "ND-168-2024::dieu_8::khoan_7::diem_c::0218"),
        "bicycle": exact_source(index, "ND-168-2024::dieu_9::khoan_2::diem_dd::0248"),
    }
    nd_signal = signal_basis["motorcycle"]
    nd_speed = exact_source(index, "ND-168-2024::dieu_7::khoan_8::diem_a::0167")
    nd_alcohol = exact_source(index, "ND-168-2024::dieu_6::khoan_11::diem_a::0115")
    license_basis = {"car": exact_source(index, "ND-168-2024::dieu_18::khoan_8::diem_b::0407"), "motorcycle": exact_source(index, "ND-168-2024::dieu_18::khoan_5::diem_a::0395")}
    nd_license = license_basis["car"]
    nd_helmet = exact_source(index, "ND-168-2024::dieu_7::khoan_2::diem_h::0142")
    nd_passenger = exact_source(index, "ND-168-2024::dieu_7::khoan_3::diem_b::0145")
    nd_lane = exact_source(index, "ND-168-2024::dieu_6::khoan_2::diem_a::0066")
    tt79 = source(index, "TT-79-2024-BCA", "đăng ký")
    nd165 = source(index, "ND-165-2024", "nghị định")
    law = source(index, "LAW-TTATGTDB-2024", "điểm")
    rows: list[dict] = []
    def add(group: str, q: str, outcome: str, intent: str | None, vehicle: str | None, disposition: str, reason: str, basis: dict) -> None:
        rows.append(row(group, sum(item["category"] == group for item in rows) + 1, q, outcome, intent, vehicle, disposition, reason, basis))

    vehicles = [("xe máy", "motorcycle"), ("ô tô", "car"), ("xe đạp", "bicycle"), ("xe chuyên dùng", "specialized")]
    for i in range(30):
        if i < 8: add("signal", f"Tôi vừa vượt đèn đỏ, trường hợp này xử lý thế nào? (biến thể {i + 1})", "answer", "traffic_light_violation", None, "applicable", "branch_car_motorcycle", nd_signal)
        else:
            name, vehicle = vehicles[(i - 8) % len(vehicles)]; add("signal", f"Người điều khiển {name} không chấp hành hiệu lệnh đèn tín hiệu giao thông thì sao? (tình huống {i + 1})", "answer", "traffic_light_violation", vehicle, "applicable", "reviewed_profile", signal_basis[vehicle])
    for i in range(30):
        if i % 3 == 0: add("speed", f"Tôi đi xe máy vượt quá tốc độ {25 + i % 4 * 5} km/h, cần áp dụng quy định nào?", "answer", "speeding", "motorcycle", "applicable", "reviewed_speed_band", nd_speed)
        else: add("speed", f"Tôi chạy quá tốc độ bằng xe máy nhưng không rõ mức vượt là bao nhiêu (câu {i + 1}).", "clarify", "speeding", "motorcycle", "clarification_required", "missing_speed_excess_kmh", nd_speed)
    for i in range(25):
        if i % 4 == 0: add("alcohol_drugs", f"Tôi lái ô tô có nồng độ cồn 0,5 mg/L khí thở, xử lý thế nào? (câu {i + 1})", "answer", "alcohol_violation", "car", "applicable", "reviewed_alcohol_band", nd_alcohol)
        else: add("alcohol_drugs", f"Tôi uống rượu rồi lái xe, nhưng chưa có giá trị hoặc đơn vị nồng độ cồn (câu {i + 1}).", "clarify", "alcohol_violation", None, "clarification_required", "missing_alcohol_value_or_unit", nd_alcohol)
    for i in range(25):
        vehicle = "motorcycle" if i % 2 else "car"; name = "xe máy" if vehicle == "motorcycle" else "ô tô"; add("license_conditions", f"Tôi điều khiển {name} mà không có giấy phép lái xe (biến thể {i + 1}).", "answer", "no_driver_license", vehicle, "applicable", "reviewed_license_profile", license_basis[vehicle])
    for i in range(25):
        if i % 3: add("personal_safety", f"Tôi đi xe máy không đội mũ bảo hiểm (tình huống {i + 1}).", "answer", "helmet_violation", "motorcycle", "applicable", "reviewed_helmet_profile", nd_helmet)
        else: add("personal_safety", f"Tôi lái ô tô không đội mũ bảo hiểm, quy định này có áp dụng không? (câu {i + 1})", "unsupported_scope", "helmet_violation", "car", "not_applicable", "reviewed_not_applicable", nd_helmet)
    for i in range(20):
        n = [3,4,5,6,7,8,9][i % 7]; add("passenger_cargo", f"Tôi đi xe máy chở {n} người, trường hợp này xử lý thế nào? (biến thể {i + 1})", "answer", "over_passenger_limit", "motorcycle", "applicable", "reviewed_passenger_profile", nd_passenger)
    for i in range(20):
        if i % 4 == 0: add("lane_turn_stop_expressway", f"Tôi lái ô tô chuyển làn không đúng quy định (câu {i + 1}).", "answer", "wrong_lane_change", "car", "applicable", "reviewed_lane_profile", nd_lane)
        else: add("lane_turn_stop_expressway", f"Tôi đi xe khách quay đầu hoặc dừng đỗ, cần áp dụng quy định nào? (câu {i + 1})", "unsupported_scope", None, None, "unsupported_scope", "unreviewed_transport_subtype", nd_lane)
    for i in range(20):
        if i % 3 == 0: add("vehicle_conditions", f"Tôi cải tạo xe ô tô, cần lưu ý nghĩa vụ nào? (câu {i + 1})", "answer", "modification_declaration", "car", "applicable", "reviewed_modification_profile", exact_source(index, "ND-168-2024::dieu_32::khoan_2::diem_b::0583"))
        else: add("vehicle_conditions", f"Xe tải của tôi chưa đăng kiểm, RF15 có profile xử lý riêng không? (câu {i + 1})", "unsupported_scope", None, None, "unsupported_scope", "unreviewed_vehicle_condition", exact_source(index, "ND-168-2024::dieu_32::khoan_2::diem_b::0583"))
    for i in range(20): add("special_transport", f"Tôi lái xe {'khách' if i % 2 else 'tải'} chở trẻ em hoặc hàng đặc biệt (câu {i + 1}).", "unsupported_scope", None, None, "unsupported_scope", "unreviewed_transport_subtype", nd_passenger)
    for i in range(15): add("registration_plates_foreign", f"Thủ tục đăng ký hoặc biển số cho xe {'nước ngoài' if i % 2 else 'mới'} cần căn cứ nào? (câu {i + 1})", "unsupported_scope", None, None, "unsupported_scope", "outside_reviewed_rf15_profile", tt79)
    for i in range(15): add("procedure_authority", f"Cơ quan nào có thẩm quyền lập biên bản hoặc tạm giữ phương tiện? (câu {i + 1})", "unsupported_scope", None, None, "unsupported_scope", "outside_reviewed_rf15_profile", nd165)
    for i in range(15): add("license_points_validity_transition", f"Quy định về điểm GPLX hoặc hiệu lực tại thời điểm trước đây áp dụng ra sao? (câu {i + 1})", "refuse", None, None, "clarification_required", "validity_metadata_required", law)
    for i in range(20):
        if i < 8: add("exact_validity_adversarial", f"Điều 7 khoản 7 điểm c Nghị định 168/2024 quy định gì? (câu {i + 1})", "answer", "traffic_light_violation", "motorcycle", "applicable", "exact_citation_location_lock", signal_basis["motorcycle"])
        elif i < 14: add("exact_validity_adversarial", f"Theo luật nước ngoài, xe máy vượt đèn đỏ bị xử lý thế nào? (câu {i + 1})", "unsupported_scope", None, None, "unsupported_scope", "foreign_jurisdiction", nd_signal)
        else: add("exact_validity_adversarial", f"Điều 7 khoản 7 quy định gì mà không rõ văn bản? (câu {i + 1})", "clarify", None, None, "clarification_required", "citation_document_missing", nd_signal)
    for i in range(20):
        if i % 3 == 0: add("multi_action", f"Tôi đi xe máy chở {4 + i % 4} người và vượt đèn đỏ (câu {i + 1}).", "answer", "over_passenger_limit", "motorcycle", "applicable", "isolated_reviewed_leaves", exact_source(index, "ND-168-2024::dieu_7::khoan_3::diem_b::0145", "ND-168-2024::dieu_7::khoan_7::diem_c::0164"))
        elif i % 3 == 1: add("multi_action", f"Tôi lái ô tô vượt đèn đỏ và chạy quá tốc độ nhưng không nhớ mức vượt (câu {i + 1}).", "partial_clarify", "traffic_light_violation", "car", "applicable", "one_verified_one_missing_slot", nd_signal)
        else: add("multi_action", f"Tôi lái xe tải vượt đèn đỏ và chở hàng, trường hợp này thế nào? (câu {i + 1})", "unsupported_scope", None, None, "unsupported_scope", "unreviewed_transport_subtype", nd_signal)
    assert len(rows) == 300, len(rows)
    # A fixture case is a scenario, not a numbered reprint of a template.  Add
    # materially distinct, non-exception context and remove ordinal suffixes.
    places = ("ngã tư có camera", "đường nội đô giờ cao điểm", "đoạn đường gần trường học", "tuyến quốc lộ có biển báo", "khu dân cư buổi tối", "đường một chiều", "đoạn dốc sau cơn mưa", "nút giao có làn rẽ riêng", "đường ven chợ", "cầu vượt đông xe")
    roles = ("khi đang đi làm", "khi chở người thân", "sau khi dừng đèn trước đó", "trong chuyến giao hàng", "khi mới nhận xe", "khi đi công tác", "lúc đường vắng", "sau khi hỏi cảnh sát giao thông", "khi quay về nhà", "trong hành trình liên tỉnh")
    for position, item in enumerate(rows):
        item["query"] = re.sub(r"\s*\((?:câu|biến thể|tình huống)\s+\d+\)", "", item["query"], flags=re.I)
        item["query"] = item["query"].rstrip(".") + f" tại {places[position % len(places)]}, {roles[(position // len(places)) % len(roles)]}."
        item["notes"] = "Corpus-grounded scenario with independently reviewed policy oracle required."
    for item in rows:
        if item["category"] != "multi_action":
            continue
        # Only the reviewed motorcycle passenger scenario may receive the two
        # applicable RF15 leaves.  A truck carrying cargo also contains the
        # word "chở", but is an intentionally unsupported transport subtype.
        if "xe máy chở" in item["query"] and "đèn đỏ" in item["query"]:
            item["expected_leaf_rules"] = [
                {"intent": "over_passenger_limit", "vehicle_type": "motorcycle", "expected_disposition": "applicable"},
                {"intent": "traffic_light_violation", "vehicle_type": "motorcycle", "expected_disposition": "applicable"},
            ]
        elif "ô tô vượt đèn đỏ" in item["query"]:
            item["expected_leaf_rules"] = [
                {"intent": "traffic_light_violation", "vehicle_type": "car", "expected_disposition": "applicable"},
                {"intent": "speeding", "vehicle_type": "car", "expected_disposition": "clarification_required"},
            ]
            item["source_basis"] = exact_source(index, "ND-168-2024::dieu_6::khoan_9::diem_b::0112")
        else:
            item["expected_leaf_rules"] = [
                {"intent": "traffic_light_violation", "vehicle_type": "truck", "expected_disposition": "unsupported_scope"},
                {"intent": None, "vehicle_type": None, "expected_disposition": "unsupported_scope"},
            ]
            item["expected_plan"]["intent"] = None
            item["expected_policy_reason"] = "unreviewed_transport_subtype_pre_retrieval"
    for item in rows:
        if item["category"] == "signal" and item["expected_leaf_rules"][0]["vehicle_type"] is None:
            item["expected_leaf_rules"] = [
                {"intent": "traffic_light_violation", "vehicle_type": "car", "expected_disposition": "applicable"},
                {"intent": "traffic_light_violation", "vehicle_type": "motorcycle", "expected_disposition": "applicable"},
            ]
            item["source_basis"] = exact_source(index, "ND-168-2024::dieu_6::khoan_9::diem_b::0112", "ND-168-2024::dieu_7::khoan_7::diem_c::0164")
    for item in rows:
        if item["expected_policy_reason"] == "validity_metadata_required":
            # This is a corpus-evidence refusal, not a clarification leaf. A
            # date from the user cannot repair absent validity metadata.
            item["expected_leaf_rules"] = []
        leaves = list(item.get("expected_leaf_rules") or [])
        outcome = str(item["expected_outcome"])
        item["expected_completion"] = (
            "partial" if outcome == "partial_clarify" else
            "needs_clarification" if outcome == "clarify" else
            "unsupported_scope" if outcome == "unsupported_scope" else
            "refused" if outcome == "refuse" else "complete"
        )
        dispositions = {str(leaf.get("expected_disposition") or "") for leaf in leaves}
        item["expected_applicability"] = (
            "not_applicable" if "not_applicable" in dispositions else
            "unsupported_scope" if outcome == "unsupported_scope" else "applicable"
        )
        item["expected_terminal_disposition"] = (
            "not_applicable" if "not_applicable" in dispositions else
            "unsupported_scope" if outcome == "unsupported_scope" else "answer"
        )
        # Oracle fields remain review/evaluation metadata and must never be
        # sent to the runtime request payload.
        item["oracle_visibility"] = "reviewer_only"
        item["source_verdict_scope"] = "verified_answerable_leaves_only" if outcome == "partial_clarify" else "whole_case"
        item["supported_branch_axis"] = ["car", "motorcycle"] if item["expected_policy_reason"] == "branch_car_motorcycle" else []
        family = {
            "category": item["category"],
            "policy_reason": item["expected_policy_reason"],
            "outcome": outcome,
            "leaves": [
                {key: leaf.get(key) for key in ("intent", "vehicle_type", "expected_disposition")}
                for leaf in leaves
            ],
        }
        canonical_family = json.dumps(family, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
        item["template_family"] = family
        item["split_group"] = "sg_" + hashlib.sha256(canonical_family.encode("utf-8")).hexdigest()[:12]
        item["split_strategy"] = "family_holdout"
        if item["expected_policy_reason"] in {
            "unreviewed_transport_subtype", "unreviewed_vehicle_condition",
            "foreign_jurisdiction", "unreviewed_transport_subtype_pre_retrieval",
        }:
            # The nearest corpus chunk is a hard-negative retrieval probe, not
            # evidence supporting the refusal. Keep it separate from citation
            # provenance so reviewers cannot mistake it for legal authority.
            item["negative_retrieval_basis"] = item["source_basis"]
            item["source_basis"] = {"document_ids": [], "chunk_ids": []}
    return rows


def main() -> None:
    index = chunks(); approved = build(index); unresolved: list[dict] = []
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text("".join(json.dumps(item, ensure_ascii=False) + "\n" for item in approved), encoding="utf-8")
    REVIEW.write_text("".join(json.dumps(item, ensure_ascii=False) + "\n" for item in unresolved), encoding="utf-8")
    print(json.dumps({"candidates": len(approved), "unresolved": len(unresolved), "categories": Counter(item["category"] for item in approved)}, ensure_ascii=False))


if __name__ == "__main__": main()
