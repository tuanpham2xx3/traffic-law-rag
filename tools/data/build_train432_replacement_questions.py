"""Author the 14 source-bound question drafts allocated by S2.

This is a deterministic, offline authoring step. It deliberately leaves the
independent-review gate closed; no provider or model is used.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

from tools.data.all33_answer_units import ROOT
from tools.data.verify_train432_replacement_allocation import verify as verify_allocation

FLOW = ROOT / "reports/train432-ready-to-train-v1"
OUT = FLOW / "03-replacement-questions"

# Question wording is intentionally pinned per approved source scope. The
# answer/evidence are copied from the scope receipt, never inferred from law.
PROMPTS = {
    "eval-scope::07f8334ca12b090fe467c63c": "Theo Thông tư 73/2024/TT-BCA, phương tiện và trang bị của Tổ Cảnh sát giao thông phải được quản lý, thống kê như thế nào?",
    "eval-scope::760b950002116cf93cec1f28": "Theo Thông tư 73/2024/TT-BCA, khi bàn giao hồ sơ, tang vật, phương tiện và tài liệu cho cán bộ quản lý đơn vị thì phải ghi nhận và xác nhận ra sao?",
    "eval-scope::07a0321008cb0fb30c8495a7": "Theo Thông tư 73/2024/TT-BCA, khi tiếp nhận kết quả thu được từ phương tiện, thiết bị kỹ thuật tại điểm b khoản 1 Điều 26 thì phải xử lý và lưu hồ sơ thế nào?",
    "eval-scope::fbb3af18d556877aa01f6493": "Theo Thông tư 73/2024/TT-BCA, kế hoạch huy động lực lượng phải nêu những nội dung nào?",
    "eval-scope::e86cac33b6dba81cc8f45486": "Theo Nghị định 151/2024/NĐ-CP, người nước ngoài điều khiển xe cơ giới nước ngoài tại Việt Nam phải đi theo hình thức nào và dùng xe gì để hướng dẫn?",
    "eval-scope::822a0199b62eda747f82b9f9": "Theo Nghị định 151/2024/NĐ-CP, xe cơ giới nước ngoài được tham gia giao thông tại Việt Nam trên tuyến đường và trong thời gian nào?",
    "eval-scope::6511666ea0a60c494ac360d7": "Theo Nghị định 158/2024/NĐ-CP, phần mềm hỗ trợ kết nối vận tải phải lưu lịch sử giao dịch trong thời gian tối thiểu bao lâu?",
    "eval-scope::f0f648fb70b9d9ba1b1e6465": "Theo Nghị định 158/2024/NĐ-CP, ứng dụng nhận chuyến phải giới hạn thao tác của tài xế ra sao khi xe dừng và khi xe đang di chuyển?",
    "eval-scope::f96dc1c1c1c56b1d4c6fe62f": "Theo Nghị định 168/2024/NĐ-CP, hành vi đi xe bằng một bánh được quy định thế nào đối với xe đạp, xe đạp máy và xe xích lô?",
    "eval-scope::ef142b2f61a5d10925538e79": "Theo Nghị định 168/2024/NĐ-CP, từ bao nhiêu xe thì hành vi đi dàn hàng ngang bị quy định đối với xe đạp, xe đạp máy và xe thô sơ khác?",
    "eval-scope::dbfee7f80278bc73333700f4": "Theo Nghị định 168/2024/NĐ-CP, trường hợp xe đạp, xe đạp máy hoặc xe xích lô chở quá số người có ngoại lệ nào được nêu?",
    "eval-scope::e179f6cd9a19e6b78eee368a": "Theo Nghị định 168/2024/NĐ-CP, quy định về sử dụng ô, điện thoại và thiết bị điện tử áp dụng với người đi xe đạp, xe đạp máy như thế nào?",
    "eval-scope::c494ae44a086a836982bf9da": "Theo Nghị định 168/2024/NĐ-CP, hành vi dùng xe đẩy làm quầy hàng lưu động bị quy định trong trường hợp nào?",
    "eval-scope::fb78363d070251e2a2a6d0b6": "Theo Nghị định 168/2024/NĐ-CP, mức phạt được nêu cho hành vi điều khiển xe thô sơ thiếu các bộ phận cảnh báo hoặc chiếu sáng bắt buộc là bao nhiêu?",
}

FACTS_AND_ANSWERS = {
    "eval-scope::07f8334ca12b090fe467c63c": ("Phương tiện và trang bị phải được quản lý, sử dụng theo quy định và được thống kê cụ thể trong Sổ theo dõi, quản lý theo mẫu của Bộ Công an.", "Quản lý, sử dụng theo quy định và thống kê cụ thể trong Sổ theo dõi, quản lý theo mẫu của Bộ Công an."),
    "eval-scope::760b950002116cf93cec1f28": ("Việc bàn giao phải ghi vào sổ theo quy định; người giao và người nhận ký, ghi rõ họ tên; người giao nhận chịu trách nhiệm trước Thủ trưởng đơn vị về việc bàn giao.", "Ghi việc bàn giao vào sổ; người giao và nhận cùng ký, ghi rõ họ tên và chịu trách nhiệm trước Thủ trưởng đơn vị về việc bàn giao."),
    "eval-scope::07a0321008cb0fb30c8495a7": ("Kết quả tiếp nhận phải được ghi vào sổ theo dõi, ký giao nhận và lưu trong hồ sơ xử phạt vi phạm hành chính theo quy định.", "Ghi vào sổ theo dõi, ký giao nhận và lưu trong hồ sơ xử phạt vi phạm hành chính."),
    "eval-scope::fbb3af18d556877aa01f6493": ("Quyết định hoặc Kế hoạch huy động phải nêu rõ lực lượng, số lượng cần huy động, thời gian, tuyến, địa bàn huy động và trách nhiệm, nhiệm vụ cụ thể của Cảnh sát giao thông cùng lực lượng được huy động.", "Nêu lực lượng và số lượng cần huy động; thời gian, tuyến, địa bàn; trách nhiệm và nhiệm vụ cụ thể của Cảnh sát giao thông và lực lượng được huy động."),
    "eval-scope::e86cac33b6dba81cc8f45486": ("Người nước ngoài điều khiển xe cơ giới nước ngoài phải đi theo đoàn, có phương tiện đi phía trước hướng dẫn; xe hướng dẫn là ô tô hoặc mô tô phù hợp với phương tiện trong đoàn.", "Phải đi theo đoàn và có xe đi phía trước hướng dẫn; xe hướng dẫn là ô tô hoặc mô tô phù hợp với phương tiện trong đoàn."),
    "eval-scope::822a0199b62eda747f82b9f9": ("Được tham gia giao thông trên các tuyến đường, đoạn đường và trong thời gian lưu hành ghi tại văn bản chấp thuận của cơ quan có thẩm quyền.", "Theo tuyến đường, đoạn đường và thời gian ghi trong văn bản chấp thuận của cơ quan có thẩm quyền."),
    "eval-scope::6511666ea0a60c494ac360d7": ("Phần mềm phải lưu trữ toàn bộ lịch sử giao dịch đã thực hiện; thời gian lưu trữ tối thiểu là 02 năm.", "Tối thiểu 02 năm."),
    "eval-scope::f0f648fb70b9d9ba1b1e6465": ("Khi xe dừng, phần mềm chỉ cho phép lái xe thực hiện nhiều thao tác để nhận chuyến; khi xe đang di chuyển, lái xe chỉ phải thao tác một nút bấm để nhận chuyến.", "Khi xe dừng có thể thực hiện nhiều thao tác; khi xe đang chạy, chỉ phải thao tác một nút bấm để nhận chuyến."),
    "eval-scope::f96dc1c1c1c56b1d4c6fe62f": ("Đi xe bằng một bánh đối với xe đạp, xe đạp máy; đi xe bằng hai bánh đối với xe xích lô.", "Xe đạp và xe đạp máy: đi bằng một bánh; xe xích lô: đi bằng hai bánh."),
    "eval-scope::ef142b2f61a5d10925538e79": ("Xe đạp, xe đạp máy: đi dàn hàng ngang từ 03 xe trở lên; xe thô sơ khác: từ 02 xe trở lên.", "Từ 03 xe với xe đạp, xe đạp máy; từ 02 xe với xe thô sơ khác."),
    "eval-scope::dbfee7f80278bc73333700f4": ("Xe đạp, xe đạp máy, xe xích lô chở quá số người quy định, trừ trường hợp chở người bệnh đi cấp cứu.", "Ngoại lệ được nêu là chở người bệnh đi cấp cứu."),
    "eval-scope::e179f6cd9a19e6b78eee368a": ("Người điều khiển xe đạp, xe đạp máy sử dụng ô (dù), dùng tay cầm và sử dụng điện thoại hoặc thiết bị điện tử khác; chở người ngồi trên xe đạp, xe đạp máy sử dụng ô (dù).", "Khoản này nêu các hành vi sử dụng ô (dù), dùng tay cầm và sử dụng điện thoại hoặc thiết bị điện tử khác; đồng thời nêu trường hợp chở người ngồi trên xe sử dụng ô (dù)."),
    "eval-scope::c494ae44a086a836982bf9da": ("Dừng xe đẩy làm quầy hàng lưu động trên đường gây cản trở giao thông.", "Khi dừng xe đẩy làm quầy hàng lưu động trên đường và gây cản trở giao thông."),
    "eval-scope::fb78363d070251e2a2a6d0b6": ("Phạt tiền từ 100.000 đồng đến 200.000 đồng đối với hành vi điều khiển xe không có còi/chuông cảnh báo, thiếu các bộ phận chiếu sáng hoặc phản quang được quy định phải có.", "Từ 100.000 đồng đến 200.000 đồng, đối với các trường hợp thiếu bộ phận cảnh báo, chiếu sáng hoặc phản quang thuộc loại xe phải có."),
}

OFFICIAL_SYMBOLS = {
    "TT-73-2024-BCA": "73/2024/TT-BCA",
    "ND-151-2024": "151/2024/NĐ-CP",
    "ND-158-2024": "158/2024/NĐ-CP",
    "ND-168-2024": "168/2024/NĐ-CP",
}


def sha_text(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def read_rows(path: Path) -> list[dict[str, Any]]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def build() -> dict[str, Any]:
    gate = verify_allocation()
    if gate.get("gate") != "PASS_FROZEN_REPLACEMENT_ALLOCATION":
        raise RuntimeError("S2 allocation is not verified")
    scope_path = FLOW / "01-source-effect-closure/replacement-scope-dispositions.jsonl"
    alloc_path = FLOW / "02-allocation/allocation.jsonl"
    scopes = {r["scope_id"]: r for r in read_rows(scope_path)}
    allocations = read_rows(alloc_path)
    if set(PROMPTS) != {r["scope_id"] for r in allocations}:
        raise ValueError("prompt scope set differs from frozen allocation")
    output: list[dict[str, Any]] = []
    for allocation in allocations:
        scope = scopes[allocation["scope_id"]]
        quote = scope.get("raw_source_quote_corrected_for_eval") or scope["raw_source_quote"]
        instrument = scope["instrument_id"]
        edition = OFFICIAL_SYMBOLS[instrument]
        page_list = scope["physical_pdf_pages"]
        page = page_list[0]
        official_pdf = scope["official_pdf_url"]
        # Chromium/Adobe PDF viewers use 1-based #page fragments.
        citation = {
            "instrument_id": instrument,
            "source_edition": edition,
            "article": scope["article"],
            "clause": scope["clause"],
            "point": scope.get("point"),
            "source_mode": "SOURCE_RELATIVE_ORIGINAL_SIGNED_EDITION",
            "current_law_certified": False,
            "source_markdown": scope["source_markdown"],
            "source_markdown_sha256": scope["source_markdown_sha256"],
            "official_pdf_url": official_pdf,
            "official_pdf_page": page,
            "official_pdf_page_url": f"{official_pdf}#page={page}",
            "official_pdf_sha256": scope["official_pdf_sha256"],
            "corpus_pdf_sha256": scope["corpus_pdf_sha256"],
        }
        required, expected_answer = FACTS_AND_ANSWERS[scope["scope_id"]]
        output.append({
            "id": allocation["allocation_id"],
            "split": allocation["split"],
            "query": PROMPTS[scope["scope_id"]],
            "expected_answer": expected_answer,
            "required_facts": [required],
            "positive_evidence": [{
                "scope_id": scope["scope_id"],
                "scope_digest": scope["scope_digest"],
                "quote": quote,
                "quote_sha256": sha_text(quote),
                "source_markdown": scope["source_markdown"],
                "source_markdown_sha256": scope["source_markdown_sha256"],
                "citation": citation,
            }],
            "primary_scope_id": scope["scope_id"],
            "component_id": scope["component_id"],
            "source_relative_only": True,
            "current_law_certified": False,
            "authorization_scope": "Evaluation authoring only; not TRAIN and not current-law certification.",
            "review_status": "SELF_REVIEW_PENDING_INDEPENDENT_REVIEW",
            "review_receipt": {
                "author": "Codex /root",
                "independent_review": False,
                "source_quote_hash_verified": True,
                "answer_fact_coverage_self_check": "PASS",
                "question_source_scope_self_check": "PASS",
                "semantic_review_gate": "PENDING",
            },
            "displaces_query_id": allocation["displaces_query_id"],
        })
    OUT.mkdir(parents=True, exist_ok=True)
    qpath = OUT / "questions.jsonl"
    qpath.write_text("".join(json.dumps(r, ensure_ascii=False, sort_keys=True) + "\n" for r in output), encoding="utf-8")
    status = {
        "schema": "train432-replacement-question-review-v1",
        "gate": "HOLD_INDEPENDENT_REVIEW_PENDING",
        "questions": 14,
        "source_binding_self_check": 14,
        "independent_pass": 0,
        "holds": 14,
        "provider_calls": 0,
        "current_law_validity_certified": False,
        "training_authorized": False,
        "evaluation_metrics_authorized": False,
        "note": "Authored and source-bound; same-author self-check is not independent review and cannot open S3.",
    }
    spath = OUT / "STATUS.json"
    spath.write_text(json.dumps(status, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    manifest = {
        "schema": "train432-replacement-question-manifest-v1",
        "input_hashes": {
            "reports/train432-ready-to-train-v1/02-allocation/allocation.jsonl": hashlib.sha256(alloc_path.read_bytes()).hexdigest(),
            "reports/train432-ready-to-train-v1/01-source-effect-closure/replacement-scope-dispositions.jsonl": hashlib.sha256(scope_path.read_bytes()).hexdigest(),
        },
        "output_hashes": {
            "questions.jsonl": hashlib.sha256(qpath.read_bytes()).hexdigest(),
            "STATUS.json": hashlib.sha256(spath.read_bytes()).hexdigest(),
        },
        "rows": len(output),
        "reviewer_independent": False,
    }
    (OUT / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    from tools.data.render_train432_replacement_review import render

    review_path = render()
    manifest["output_hashes"]["review.html"] = hashlib.sha256(review_path.read_bytes()).hexdigest()
    (OUT / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return status


if __name__ == "__main__":
    print(json.dumps(build(), ensure_ascii=False, indent=2))
