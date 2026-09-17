"""Create a source-verified RF2 Gold candidate without altering the import or origin."""

from __future__ import annotations

import argparse
import hashlib
import json
import shutil
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import yaml


H = "ND-168-2024::dieu_7::khoan_2::diem_h::0168"
I = "ND-168-2024::dieu_7::khoan_2::diem_i::0169"
CAR_NO_LICENSE = "ND-168-2024::dieu_18::khoan_9::diem_b::0460"
MOTORCYCLE_TWO = [
    "LAW-TTATGTDB-2024-P2::dieu_33::khoan_1::diem_a::0063",
    "LAW-TTATGTDB-2024-P2::dieu_33::khoan_1::diem_b::0064",
    "LAW-TTATGTDB-2024-P2::dieu_33::khoan_1::diem_c::0065",
    "LAW-TTATGTDB-2024-P2::dieu_33::khoan_1::diem_d::0066",
]


def digest(path: Path) -> str:
    return "sha256:" + hashlib.sha256(path.read_bytes()).hexdigest()


def replace_first_fact(case: dict[str, Any], text: str, citations: list[str]) -> None:
    facts = case.get("required_facts") or []
    if not facts:
        raise ValueError(f"{case['id']} has no required facts")
    facts[0]["text"] = text
    facts[0]["supported_by"] = citations


def set_citations(case: dict[str, Any], citations: list[str]) -> None:
    case["expected_citations"] = citations
    case["relevant_chunk_ids"] = citations


def sync_single_issue_evidence(case: dict[str, Any], citations: list[str]) -> None:
    """Keep nested RF2 evidence in sync after a source correction."""
    set_citations(case, citations)
    issues = case.get("issues") or []
    if len(issues) == 1:
        issue_id = str(issues[0].get("issue_id") or "issue_1")
        case["issue_expected_citations"] = {issue_id: citations}
        for unit in case.get("answer_units") or []:
            unit["supported_by"] = citations


def apply(case: dict[str, Any]) -> dict[str, Any] | None:
    case_id = str(case["id"])
    if case_id == "rf2_draft_003_xe_may_khong_doi_mu_bao_hiem_bi_phat_khong":
        text = "Người điều khiển xe máy không đội mũ bảo hiểm hoặc đội mũ không cài quai đúng quy cách: phạt từ 400.000 đồng đến 600.000 đồng."
        case["expected_answer"] = "- " + text
        replace_first_fact(case, text, [H])
        sync_single_issue_evidence(case, [H])
        return {"case_id": case_id, "reason": "Narrowed answer to the asked driver conduct; removed unrelated passenger exception."}
    if case_id == "rf2_draft_005_oto_khong_co_giay_phep_lai_xe_bi_phat_bao_nhieu":
        text = "Người điều khiển ô tô không có GPLX, dùng GPLX đã bị trừ hết điểm, GPLX không do cơ quan có thẩm quyền cấp, bị tẩy xóa hoặc không còn hiệu lực: phạt từ 18.000.000 đồng đến 20.000.000 đồng."
        case["expected_answer"] = "- " + text
        replace_first_fact(case, text, [CAR_NO_LICENSE])
        sync_single_issue_evidence(case, [CAR_NO_LICENSE])
        return {"case_id": case_id, "reason": "Corrected sanction and legal location from Điều 18(8)(b) to Điều 18(9)(b)."}
    if case_id == "rf2_draft_011_xe_may_khong_doi_mu_bao_hiem_va_cho_ba_nguoi_thi_bi_phat_the_nao":
        facts = case["required_facts"]
        facts[0]["supported_by"] = [H, I]
        set_citations(case, [H, I, "ND-168-2024::dieu_7::khoan_3::diem_b::0172"])
        case["issue_expected_citations"] = {"issue_1": [H, I], "issue_2": ["ND-168-2024::dieu_7::khoan_3::diem_b::0172"]}
        units = case.get("answer_units") or []
        if len(units) >= 2:
            units[0]["supported_by"] = [H, I]
            units[1]["supported_by"] = ["ND-168-2024::dieu_7::khoan_3::diem_b::0172"]
        return {"case_id": case_id, "reason": "Added point i for passenger helmet conduct and its exceptions."}
    if case_id == "rf2_draft_021_cho_nguoi_khong_doi_mu_bao_hiem_tren_xe_may_co_ngoai_le_nao_khong":
        text = "Chở người ngồi trên xe máy không đội mũ bảo hiểm hoặc đội mũ không cài quai đúng quy cách bị phạt từ 400.000 đồng đến 600.000 đồng; ngoại lệ khi chở người bệnh đi cấp cứu, trẻ em dưới 06 tuổi hoặc áp giải người có hành vi vi phạm pháp luật."
        case["expected_answer"] = "- " + text
        replace_first_fact(case, text, [I])
        sync_single_issue_evidence(case, [I])
        return {"case_id": case_id, "reason": "Corrected evidence to point i, which governs passenger helmet conduct and exceptions."}
    if case_id == "rf2_draft_046_nguoi_ngoi_sau_xe_may_khong_doi_mu_bao_hiem_co_bi_tinh_trong_muc_phat_kh":
        text = "Có. Người được chở trên xe máy không đội mũ bảo hiểm hoặc đội mũ không cài quai đúng quy cách bị phạt từ 400.000 đồng đến 600.000 đồng."
        case["expected_answer"] = "- " + text
        replace_first_fact(case, text, ["ND-168-2024::dieu_12::khoan_5::diem_b::0333"])
        sync_single_issue_evidence(case, ["ND-168-2024::dieu_12::khoan_5::diem_b::0333"])
        return {"case_id": case_id, "reason": "Corrected legal subject: the passenger is directly sanctioned under Điều 12(5)(b)."}
    if case_id == "rf2_draft_022_xe_may_duoc_cho_hai_nguoi_trong_truong_hop_nao":
        text = "Người lái xe mô tô hai bánh, xe gắn máy chỉ được chở một người; được chở tối đa hai người khi chở người bệnh đi cấp cứu, áp giải người có hành vi vi phạm pháp luật, chở trẻ em dưới 12 tuổi, hoặc chở người già yếu hay người khuyết tật."
        case["expected_answer"] = "- " + text
        replace_first_fact(case, text, MOTORCYCLE_TWO)
        sync_single_issue_evidence(case, MOTORCYCLE_TWO)
        case["expected_doc_ids"] = ["LAW-TTATGTDB-2024-P2"]
        return {"case_id": case_id, "reason": "Completed all four statutory exceptions in Điều 33(1)(a-d)."}
    return None


def main(argv: list[str] | None = None) -> int:
    import sys

    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description="Apply approved source-verified RF2 candidate corrections")
    parser.add_argument("--input", type=Path, default=Path("data/laws/workspace_v2/eval/gold_rf2_primary_import/framework-scenario-answer-real-corpus-gold-v1.yaml"))
    parser.add_argument("--out", type=Path, default=Path("data/laws/workspace_v2/eval/gold_rf2_primary_verified"))
    args = parser.parse_args(argv)
    source_bytes = args.input.read_bytes()
    raw = yaml.safe_load(source_bytes.decode("utf-8")) or {}
    ledger = [entry for case in raw.get("cases") or [] if (entry := apply(case))]
    expected = 6
    if len(ledger) != expected:
        raise RuntimeError(f"expected {expected} RF2 corrections, applied {len(ledger)}")
    args.out.mkdir(parents=True, exist_ok=True)
    output = args.out / args.input.name
    raw["corpus_v2_source_verified_corrections"] = {
        "candidate_only": True,
        "applied_at": datetime.now(timezone.utc).isoformat(),
        "source_import_sha256": "sha256:" + hashlib.sha256(source_bytes).hexdigest(),
        "correction_count": len(ledger),
    }
    output.write_text(yaml.safe_dump(raw, allow_unicode=True, sort_keys=False), encoding="utf-8")
    for name in ("citation_mapping_ledger.jsonl", "remap_summary.json"):
        sibling = args.input.parent / name
        if sibling.exists():
            shutil.copy2(sibling, args.out / name)
    (args.out / "source_correction_ledger.jsonl").write_text(
        "".join(json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n" for row in ledger), encoding="utf-8"
    )
    print(json.dumps({"input_sha256": "sha256:" + hashlib.sha256(source_bytes).hexdigest(), "output_sha256": digest(output), "corrections": ledger, "source_modified": False}, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
