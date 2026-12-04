"""Immutable corrected question derivative after independent semantic review."""
from __future__ import annotations

import hashlib
import json
from copy import deepcopy
from pathlib import Path

from tools.data.all33_answer_units import ROOT
from tools.data.verify_train432_replacement_allocation import verify as verify_allocation
from tools.data.render_train432_replacement_review import render

FLOW = ROOT / "reports/train432-ready-to-train-v1"
OUT = FLOW / "03-replacement-questions-v2"

FACTS = {
    "07f8334ca12b090fe467c63c": ["Phương tiện và trang bị của Tổ Cảnh sát giao thông phải được quản lý, sử dụng theo quy định.", "Phải thống kê cụ thể trong Sổ theo dõi, quản lý theo mẫu quy định của Bộ Công an."],
    "760b950002116cf93cec1f28": ["Việc bàn giao phải ghi vào sổ theo quy định.", "Người giao và người nhận phải ký, ghi rõ họ tên.", "Người giao và người nhận chịu trách nhiệm trước Thủ trưởng đơn vị về việc bàn giao."],
    "07a0321008cb0fb30c8495a7": ["Phải ghi kết quả tiếp nhận vào sổ theo dõi.", "Phải ký giao nhận.", "Phải lưu kết quả trong hồ sơ xử phạt vi phạm hành chính theo quy định."],
    "fbb3af18d556877aa01f6493": ["Nêu rõ lực lượng và số lượng cần huy động.", "Nêu rõ thời gian huy động.", "Nêu rõ tuyến và địa bàn huy động.", "Nêu trách nhiệm và nhiệm vụ cụ thể của Cảnh sát giao thông và lực lượng được huy động."],
    "e86cac33b6dba81cc8f45486": ["Người nước ngoài điều khiển xe cơ giới nước ngoài phải đi theo đoàn khi tham gia giao thông tại Việt Nam.", "Phải có người điều khiển phương tiện đi phía trước để hướng dẫn.", "Phương tiện hướng dẫn là ô tô hoặc mô tô phù hợp với phương tiện được sử dụng trong đoàn."],
    "822a0199b62eda747f82b9f9": ["Người nước ngoài điều khiển xe cơ giới nước ngoài được đi trên tuyến đường, đoạn đường ghi trong văn bản chấp thuận của cơ quan có thẩm quyền.", "Thời gian lưu hành phải theo văn bản chấp thuận đó."],
    "6511666ea0a60c494ac360d7": ["Lưu trữ toàn bộ lịch sử các giao dịch đã thực hiện trên phần mềm ứng dụng hỗ trợ kết nối vận tải.", "Thời gian lưu trữ tối thiểu 02 năm."],
    "f0f648fb70b9d9ba1b1e6465": ["Chỉ cho phép lái xe thực hiện nhiều thao tác để nhận chuyến khi xe dừng.", "Khi xe đang di chuyển, lái xe chỉ phải thao tác một nút bấm để nhận chuyến xe."],
    "f96dc1c1c1c56b1d4c6fe62f": ["Đối với xe đạp, xe đạp máy: đi xe bằng một bánh.", "Đối với xe xích lô: đi xe bằng hai bánh."],
    "ef142b2f61a5d10925538e79": ["Xe đạp, xe đạp máy đi dàn hàng ngang từ 03 xe trở lên.", "Xe thô sơ khác đi dàn hàng ngang từ 02 xe trở lên."],
    "dbfee7f80278bc73333700f4": ["Ngoại lệ là trường hợp chở người bệnh đi cấp cứu."],
    "e179f6cd9a19e6b78eee368a": ["Người điều khiển xe đạp, xe đạp máy sử dụng ô (dù).", "Người điều khiển xe đạp, xe đạp máy dùng tay cầm và sử dụng điện thoại hoặc các thiết bị điện tử khác.", "Chở người ngồi trên xe đạp, xe đạp máy sử dụng ô (dù)."],
    "c494ae44a086a836982bf9da": ["Dừng xe đẩy làm quầy hàng lưu động trên đường gây cản trở giao thông."],
    "fb78363d070251e2a2a6d0b6": ["Mức phạt tiền từ 100.000 đồng đến 200.000 đồng đối với các hành vi thiếu bộ phận được nêu tại khoản 1 Điều 15, với loại xe quy định phải có bộ phận này."],
}

REPAIRS = {
    "822a0199b62eda747f82b9f9": {
        "query": "Theo Nghị định 151/2024/NĐ-CP, người nước ngoài điều khiển xe cơ giới nước ngoài được đi trên những tuyến đường và trong thời gian nào tại Việt Nam?",
        "expected_answer": "Được đi trên các tuyến đường, đoạn đường và trong thời gian lưu hành ghi trong văn bản chấp thuận của cơ quan có thẩm quyền.",
    },
    "6511666ea0a60c494ac360d7": {
        "query": "Theo điểm e khoản 1 Điều 75 Nghị định 158/2024/NĐ-CP, đơn vị cung cấp ứng dụng kết nối vận tải phải lưu những giao dịch nào và tối thiểu bao lâu?",
        "expected_answer": "Phải lưu toàn bộ lịch sử các giao dịch đã thực hiện trên phần mềm ứng dụng hỗ trợ kết nối vận tải, tối thiểu 02 năm.",
    },
    "f0f648fb70b9d9ba1b1e6465": {
        "query": "Theo điểm i khoản 1 Điều 75 Nghị định 158/2024/NĐ-CP, đơn vị cung cấp ứng dụng kết nối vận tải phải thiết kế thao tác nhận chuyến thế nào khi xe dừng và khi đang chạy?",
    },
    "f96dc1c1c1c56b1d4c6fe62f": {
        "query": "Theo Nghị định 168/2024/NĐ-CP, những cách đi xe bằng số bánh bất thường nào được liệt kê đối với xe đạp, xe đạp máy và xe xích lô?",
    },
    "e179f6cd9a19e6b78eee368a": {
        "query": "Theo điểm h khoản 1 Điều 9 Nghị định 168/2024/NĐ-CP, những hành vi liên quan đến ô, điện thoại và thiết bị điện tử nào của người đi xe đạp, xe đạp máy được liệt kê là vi phạm?",
        "expected_answer": "Các hành vi gồm: người điều khiển sử dụng ô (dù); dùng tay cầm và sử dụng điện thoại hoặc thiết bị điện tử khác; chở người ngồi trên xe sử dụng ô (dù).",
    },
}


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def load(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def build(output_dir: Path = OUT, repairs: dict | None = None, facts: dict | None = None, extra_inputs: list[Path] | None = None) -> dict:
    if output_dir.exists():
        raise FileExistsError(f"immutable_output_exists:{output_dir}")
    repairs = REPAIRS if repairs is None else repairs
    facts = FACTS if facts is None else facts
    if verify_allocation()["gate"] != "PASS_FROZEN_REPLACEMENT_ALLOCATION":
        raise ValueError("allocation_not_verified")
    old_path = FLOW / "03-replacement-questions/questions.jsonl"
    alloc_path = FLOW / "02-allocation-v2/allocation.jsonl"
    scopes_path = FLOW / "01-source-effect-closure/replacement-scope-dispositions.jsonl"
    packet_path = ROOT / "reports/train432-pretrain-v3/11-reserve-alltrain-secondary-screen-v3/review-packets.jsonl"
    old = {q["primary_scope_id"]: q for q in load(old_path)}
    scopes = {r["scope_id"]: r for r in load(scopes_path)}
    packets = {r["scope_id"]: r["scope"] for r in load(packet_path)}
    output = []
    source_paths = set()
    for allocation in load(alloc_path):
        sid = allocation["scope_id"]
        scope = scopes[sid]
        short = sid.split("::")[-1]
        question = deepcopy(old[sid])
        question.update(repairs.get(short, {}))
        question.update(id=allocation["allocation_id"], split=allocation["split"], displaces_query_id=allocation["displaces_query_id"], required_facts=facts[short])
        source_path = ROOT / "data/laws/unified37/v1" / scope["source_markdown"]
        source_paths.add(source_path)
        raw = source_path.read_bytes()
        text = raw.decode("utf-8-sig")
        if sha(raw) != scope["source_markdown_sha256"]:
            raise ValueError(f"source_changed:{sid}")
        parents = packets[sid]["parent_witnesses"]
        for witness in parents:
            if text[witness["char_start"]:witness["char_end"]] != witness["raw_quote"]:
                raise ValueError(f"parent_offset_mismatch:{sid}")
        question["positive_evidence"][0]["parent_context_witnesses"] = parents
        question["positive_evidence"][0]["citation"]["official_pdf_pages"] = scope["physical_pdf_pages"]
        question["review_receipt"] = {"author": "Codex /root", "independent_review": False, "source_quote_hash_verified": True, "semantic_review_gate": "PENDING_INDEPENDENT_REVIEW"}
        question["authoring_limits"] = "Source-relative selected provision. ND158 Article75 clause2 imports points e/i for operator suppliers too; clause1 question does not assert exclusivity. No fine inferred from an isolated violation leaf."
        output.append(question)
    output_dir.mkdir(parents=True)
    qpath = output_dir / "questions.jsonl"
    qpath.write_text("".join(json.dumps(q, ensure_ascii=False, sort_keys=True) + "\n" for q in output), encoding="utf-8")
    status = {"gate": "HOLD_INDEPENDENT_REVIEW_PENDING", "questions": 14, "independent_pass": 0, "holds": 14, "provider_calls": 0, "training_authorized": False, "evaluation_metrics_authorized": False, "current_law_validity_certified": False}
    spath = output_dir / "STATUS.json"
    spath.write_text(json.dumps(status, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    review_path = render(output_dir)
    inputs = [old_path, alloc_path, scopes_path, packet_path, *sorted(source_paths), *(extra_inputs or [])]
    manifest = {"schema": "train432-replacement-question-manifest-v2", "input_hashes": {p.relative_to(ROOT).as_posix(): sha(p.read_bytes()) for p in inputs}, "output_hashes": {p.name: sha(p.read_bytes()) for p in (qpath, spath, review_path)}, "rows": len(output), "reviewer_independent": False}
    (output_dir / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return status


if __name__ == "__main__":
    print(json.dumps(build(), ensure_ascii=False, indent=2))
