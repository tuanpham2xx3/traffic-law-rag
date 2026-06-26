"""Apply human rejection notes to Gold v2 cases and rebuild approval workbook."""

from __future__ import annotations

import csv
import hashlib
import json
from pathlib import Path
from typing import Any

import yaml


ROOT = Path(__file__).resolve().parents[1]
GOLD_FILES = [
    ROOT / "evals" / "gold" / "dev.yaml",
    ROOT / "evals" / "gold" / "validation.yaml",
    ROOT / "evals" / "gold" / "test.yaml",
]
WORKBOOK = ROOT / "evals" / "gold" / "human-approval-workbook.csv"
POLISHED = ROOT / "evals" / "gold" / "human-approval-workbook.dedup-polished.csv"
MANIFEST = ROOT / "evals" / "gold" / "manifest.json"

FIELDS = [
    "id",
    "split",
    "domain",
    "reasoning_type",
    "difficulty",
    "question",
    "expected_answer",
    "expected_doc_ids",
    "relevant_chunk_ids",
    "a3_status",
    "a4_status",
    "decision",
    "reviewer",
    "notes",
]

REFUSAL = "Không đủ dữ liệu đáng tin cậy trong phạm vi tài liệu hiện có để trả lời chính xác yêu cầu này."

UPDATES: dict[str, str] = {
    "gqv2_rag_law_ttatgtdb_stop_vehicle_definition": (
        "Dừng xe là trạng thái đứng yên tạm thời trong khoảng thời gian cần thiết để cho người lên, xuống xe, "
        "xếp dỡ hàng hóa, kiểm tra kỹ thuật hoặc hoạt động khác. Khi dừng xe không được tắt máy và không được "
        "rời khỏi vị trí lái, trừ trường hợp rời khỏi vị trí lái để đóng, mở cửa xe, xếp dỡ hàng hóa, kiểm tra "
        "kỹ thuật xe nhưng phải dùng phanh đỗ xe hoặc biện pháp an toàn khác."
    ),
    "gqv2_rag_unanswerable_toll_fee_2026": REFUSAL,
    "gqv2_rag_unanswerable_foreign_license_conversion": REFUSAL,
    "gqv2_val_driver_license_expired_not_effective": (
        "GPLX hạng A3 cấp trước ngày Luật Trật tự, an toàn giao thông đường bộ 2024 có hiệu lực, nếu chưa đổi "
        "hoặc cấp lại, được tiếp tục điều khiển xe mô tô ba bánh, các loại xe quy định cho GPLX hạng A1 cũ "
        "và các xe tương tự. Phạm vi GPLX hạng A1 cũ gồm xe mô tô hai bánh có dung tích xi-lanh từ 50 cm3 "
        "đến dưới 175 cm3 hoặc có công suất động cơ điện từ 04 kW đến dưới 14 kW."
    ),
    "gqv2_new_dev_015_unresolved_violation_registration": (
        "Không được làm đăng ký cho phương tiện vi phạm cho đến khi tổ chức, cá nhân thực hiện xong yêu cầu "
        "của cơ quan có thẩm quyền về vụ việc vi phạm hành chính đó."
    ),
    "gqv2_new_dev_025_who_may_take_recovery_test": (
        "Không được tham gia kiểm tra kiến thức để phục hồi điểm nếu GPLX chưa bị trừ hết điểm. Người được "
        "tham gia theo quy định là người có GPLX đã bị trừ hết điểm."
    ),
    "gqv2_slot_055": (
        "Không bắt buộc phải đổi. Luật chỉ khuyến khích đổi giấy phép lái xe không thời hạn được cấp trước "
        "ngày 01/7/2012 sang giấy phép lái xe theo quy định của Luật."
    ),
    "gqv2_slot_056": REFUSAL,
    "gqv2_slot_057": REFUSAL,
    "gqv2_slot_058": REFUSAL,
    "gqv2_slot_059": REFUSAL,
    "gqv2_slot_060": REFUSAL,
    "gqv2_slot_061": REFUSAL,
    "gqv2_slot_062": REFUSAL,
    "gqv2_slot_063": REFUSAL,
    "gqv2_slot_064": REFUSAL,
    "gqv2_slot_065": REFUSAL,
    "gqv2_slot_066": REFUSAL,
    "gqv2_slot_067": REFUSAL,
    "gqv2_slot_072": (
        "Không. Việc miễn kiểm định chỉ áp dụng khi di chuyển giữa cửa khẩu, nơi sản xuất/lắp ráp và kho, "
        "cảng, cửa hàng hoặc chiều ngược lại, với chứng nhận phù hợp."
    ),
}


def previous_rows() -> dict[str, dict[str, str]]:
    path = POLISHED if POLISHED.exists() else WORKBOOK
    with path.open(encoding="utf-8-sig", newline="") as handle:
        return {row["id"]: row for row in csv.DictReader(handle)}


def write_workbook(cases: list[dict[str, Any]], previous: dict[str, dict[str, str]], path: Path) -> None:
    with path.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=FIELDS)
        writer.writeheader()
        for case in cases:
            review = case.get("review") or {}
            prev = previous.get(str(case["id"]), {})
            changed = str(case["id"]) in UPDATES
            writer.writerow(
                {
                    "id": case["id"],
                    "split": case["split"],
                    "domain": case["domain"],
                    "reasoning_type": case["reasoning_type"],
                    "difficulty": case["difficulty"],
                    "question": case["question"],
                    "expected_answer": case["expected_answer"],
                    "expected_doc_ids": " | ".join(map(str, case.get("expected_doc_ids") or [])),
                    "relevant_chunk_ids": " | ".join(map(str, case.get("relevant_chunk_ids") or [])),
                    "a3_status": review.get("devil_advocate_status"),
                    "a4_status": review.get("source_check_status"),
                    "decision": "" if changed else prev.get("decision", ""),
                    "reviewer": "" if changed else prev.get("reviewer", ""),
                    "notes": "Reset for re-review after human rejection fix." if changed else prev.get("notes", ""),
                }
            )


def main() -> int:
    previous = previous_rows()
    found: set[str] = set()
    all_cases: list[dict[str, Any]] = []
    datasets: list[tuple[Path, dict[str, Any]]] = []

    for path in GOLD_FILES:
        dataset = yaml.safe_load(path.read_text(encoding="utf-8"))
        for case in dataset.get("cases") or []:
            case_id = str(case["id"])
            if case_id in UPDATES:
                case["expected_answer"] = UPDATES[case_id]
                case["status"] = "source_verified"
                review = dict(case.get("review") or {})
                review["human_approval"] = "pending"
                review["reviewer"] = None
                case["review"] = review
                provenance = case.get("source_provenance") or {}
                provenance["last_correction"] = "human-rejection-fix-2026-06-26"
                case["source_provenance"] = provenance
                found.add(case_id)
            all_cases.append(case)
        path.write_text(yaml.safe_dump(dataset, allow_unicode=True, sort_keys=False), encoding="utf-8")
        datasets.append((path, dataset))

    missing = set(UPDATES) - found
    if missing:
        raise SystemExit(f"missing update targets: {sorted(missing)}")

    write_workbook(all_cases, previous, WORKBOOK)
    write_workbook(all_cases, previous, POLISHED)

    if MANIFEST.exists():
        manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
        for path, dataset in datasets:
            split = next(iter({case["split"] for case in dataset.get("cases") or []}))
            manifest["splits"][split]["sha256"] = hashlib.sha256(path.read_bytes()).hexdigest()
        manifest["last_human_rejection_fix"] = "2026-06-26"
        manifest["human_rejection_fixed_case_count"] = len(found)
        MANIFEST.write_text(json.dumps(manifest, ensure_ascii=False, indent=2, sort_keys=True), encoding="utf-8")

    print(f"updated {len(found)} cases")
    for case_id in sorted(found):
        print(case_id)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
