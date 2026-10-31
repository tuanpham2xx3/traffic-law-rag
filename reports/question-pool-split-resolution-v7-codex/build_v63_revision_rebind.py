from __future__ import annotations

import hashlib
import json
from pathlib import Path, PureWindowsPath

from tokenizers import Tokenizer

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
CORPUS = Path(r"C:\PROJECT\GP-corpus-clean-v2")
V5 = ROOT / "reports/reranker-source-correction-20261027/candidate-v5"
TOKENIZER_PATH = CORPUS / "models/legal-reranker-v2-int8/tokenizer.json"
POS_OUT = HERE / "positive-reviews-v63.jsonl"
NEG_OUT = HERE / "negative-rebindings-v63.jsonl"
REVIEW_OUT = HERE / "negative-second-pass-v63.jsonl"
SUMMARY = HERE / "summary-v63.json"
MANIFEST = HERE / "manifest-v63.json"

POSITIVE_REASONS = {
    "coverage_5bf3ebf277c48b86": "Cả hai facts đều được nêu trong điểm c: hạ tầng dễ tiếp cận/an toàn cho nhóm dễ bị tổn thương và hạ tầng đô thị để giảm ùn tắc; câu hỏi không đòi liệt kê toàn bộ chính sách.",
    "coverage_79fd41ef083731ed": "Khoản 11 định nghĩa trực tiếp tem kiểm định là biểu trưng tham gia giao thông của xe đã được cấp giấy chứng nhận kiểm định.",
    "coverage_85d9145161926ff1": "Điểm a nêu đúng việc tập trung nguồn lực cho hạ tầng hiện đại, thích ứng khí hậu, thân thiện môi trường và kết nối các phương thức vận tải.",
    "coverage_9354827f4f107409": "Khoản 10 nêu nội dung chứng nhận về an toàn kỹ thuật/môi trường cho xe cơ giới, xe máy chuyên dùng và kiểm định khí thải cho mô tô, xe gắn máy; phần sau liệt kê các loại giấy chứng nhận tương ứng.",
    "s500_0039": "Điểm b Điều 79 đặt trong ngữ cảnh cơ quan Cảnh sát giao thông xử lý nguy cơ công trình; trường hợp cần thiết có thể chỉ huy/điều khiển hoặc tạm đình chỉ tuyến nếu không bảo đảm an toàn.",
    "s500_0180": "Khoản 3 Điều 81 nói rõ cơ sở cấp cứu ban đầu không đủ điều kiện xét nghiệm phải lấy, bảo quản và chuyển mẫu máu đúng quy định.",
    "s500_0223": "Khoản 1 Điều 74 liệt kê đúng ba kênh: người có thẩm quyền, trung tâm chỉ huy và thiết bị thông minh hỗ trợ.",
    "s500_0239": "Điểm c Điều 4 nêu trực tiếp mục tiêu kết hợp phát triển kinh tế-xã hội với bảo đảm quốc phòng, an ninh cho đường tuần tra biên giới và đường ven biển.",
    "s500_0283": "Khoản 2 Điều 76 yêu cầu cảnh báo an toàn ngay khi tình huống đột xuất có thể gây mất an toàn cho người hoặc phương tiện.",
    "s500_0308": "Fact được khoản 3 Điều 81 hỗ trợ nguyên văn. Cùng positive chunk và cùng fact unit với s500_0180 nên vẫn loại biến thể này khỏi pool để tránh tính trùng.",
    "s500_0348": "Điểm b Điều 79 cho phép tạm đình chỉ hoạt động tuyến trong trường hợp cần thiết nếu thấy không bảo đảm trật tự, an toàn giao thông.",
    "s500_0431": "Fact được khoản 3 Điều 81 hỗ trợ nguyên văn. Cùng positive chunk và cùng fact unit với s500_0180 nên vẫn loại biến thể này khỏi pool để tránh tính trùng.",
    "s500_0452": "Fact được khoản 1 Điều 74 hỗ trợ nguyên văn. Cùng positive chunk và cùng fact unit với s500_0223 nên vẫn loại biến thể này khỏi pool để tránh tính trùng.",
    "s500_0461": "Fact được điểm c Điều 4 hỗ trợ nguyên văn. Cùng positive chunk và cùng fact unit với s500_0239 nên vẫn loại biến thể này khỏi pool để tránh tính trùng.",
    "s500_0488": "Khoản 2 Điều 74 định nghĩa điều khiển giao thông và mục tiêu trật tự, an toàn, thông suốt; câu hỏi chỉ hỏi định nghĩa và mục tiêu, không đòi toàn bộ phương thức.",
}

SECOND_PASS_REASONS = {
    "coverage_5bf3ebf277c48b86": "Hai ứng viên nói về tiêu chí đấu giá và thủ tục biểu mẫu xuất nhập cảnh; không hỗ trợ hai facts về hạ tầng tiếp cận/an toàn hoặc giảm ùn tắc.",
    "coverage_79fd41ef083731ed": "Cập nhật cơ sở dữ liệu và biểu mẫu thông tin xuất nhập cảnh không định nghĩa tem kiểm định.",
    "coverage_85d9145161926ff1": "Chức năng website đấu giá và thủ tục cấp giấy phép lái xe không nêu chính sách đầu tư hạ tầng/kết nối vận tải.",
    "coverage_9354827f4f107409": "Một đoạn chỉ nhắc giấy chứng nhận làm tham số tải trọng thiết kế xe tải; đoạn kia là biểu mẫu nhập cảnh. Không đoạn nào xác nhận các yêu cầu kiểm định trong fact.",
    "s500_0039": "Phối hợp bảo đảm an ninh trong đấu giá biển số và biểu mẫu nhập cảnh không nêu biện pháp CSGT khi phát hiện nguy cơ công trình.",
    "s500_0180": "Chức năng website đấu giá và cập nhật dữ liệu giao thông không nói về lấy/bảo quản/chuyển mẫu máu.",
    "s500_0223": "Các ứng viên về đấu giá và thủ tục nhập cảnh không liệt kê chủ thể/kênh chỉ huy giao thông.",
    "s500_0239": "Tiêu chí đấu giá và biểu mẫu nhập cảnh không nêu mục tiêu của đường tuần tra biên giới/đường ven biển.",
    "s500_0283": "Thủ tục cấp giấy phép và quy trình đấu giá không nêu biện pháp cảnh báo an toàn tức thời.",
    "s500_0348": "Cập nhật dữ liệu và biểu mẫu nhập cảnh không nêu quyền tạm đình chỉ hoạt động giao thông tuyến đường.",
    "s500_0488": "Một đoạn không liên quan; đoạn còn lại nói về giới hạn xếp hàng/xe tải và chỉ nhắc an toàn đường bộ cùng giấy chứng nhận, không định nghĩa điều khiển giao thông hay mục tiêu của nó.",
}


def sha_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha(path: Path) -> str:
    return sha_bytes(path.read_bytes())


def digest(value) -> str:
    return sha_bytes(json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8"))


def j(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def jl(path: Path):
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def raw_parts(row: dict):
    if "query" in row:
        return row["query"], row["required_facts"], row["passage"], row["positive_chunk_id"]
    return row["case"]["question"], row["case"]["required_facts"], row["source"]["text"], row["source"]["chunk_id"]


def check_manifest(path: Path, output_dir: Path | None = None):
    m = j(path)
    for raw, expected in m.get("inputs", {}).items():
        p = Path(raw)
        if not p.is_absolute():
            p = ROOT / p
        if not p.is_file() or sha(p) != expected:
            raise ValueError(f"input_pin_mismatch:{p}")
    if output_dir:
        for name, expected in m.get("outputs", {}).items():
            p = output_dir / name
            if not p.is_file() or sha(p) != expected:
                raise ValueError(f"output_pin_mismatch:{p}")
    return m


def main() -> None:
    # Verify every upstream revision before deriving anything from it.
    check_manifest(HERE / "manifest-v7.json", HERE)
    check_manifest(HERE / "manifest-v61.json", HERE)
    v60 = j(HERE / "manifest-v60.json")
    for raw, expected in v60["inputs"].items():
        p = Path(raw)
        if not p.is_absolute():
            p = ROOT / p
        if not p.is_file() or sha(p) != expected:
            raise ValueError(f"v60_input_pin_mismatch:{p}")
    for name, expected in v60["outputs"].items():
        if sha(HERE / name) != expected:
            raise ValueError(f"v60_output_pin_mismatch:{name}")
    v5 = check_manifest(V5 / "manifest.json", V5)

    raw_items = {}
    for item in jl(ROOT / "reports/question-pool-reconciliation-v2/raw-rows.jsonl"):
        row = item.get("row", {})
        if row.get("id"):
            raw_items[row["id"]] = item
    registry = {r["id"]: r for r in jl(ROOT / "reports/question-pool-reconciliation-v2/registry.jsonl")}
    source_rebind = {r["id"]: r for r in jl(ROOT / "reports/question-pool-source-rebind-v4/source-rebind.jsonl")}
    source_rebind_manifest = ROOT / "reports/question-pool-source-rebind-v4/manifest.json"
    q40 = {r["id"]: r for r in jl(ROOT / "reports/question-pool-supported-split-proof-v1/quarantined40.jsonl")}
    dispositions = {r["question_id"]: r for r in jl(HERE / "question-dispositions-v7.jsonl")}
    candidate_rows, candidate_line_hashes = {}, {}
    candidate_path = V5 / "source-corpus.candidate.jsonl"
    for line in candidate_path.read_bytes().splitlines():
        if line.strip():
            row = json.loads(line)
            candidate_rows[row["chunk_id"]] = row
            candidate_line_hashes[row["chunk_id"]] = sha_bytes(line)
    split = {r["chunk_id"]: r for r in jl(HERE / "source-split-decisions-v7.jsonl")}
    shortlists = {r["question_id"]: r for r in jl(HERE / "negative-shortlist-v60.jsonl")}
    duplicates = {r["question_id"]: r for r in jl(HERE / "duplicate-dispositions-v60.jsonl")}
    old_negatives = jl(HERE / "codex-negative-decisions-v61.jsonl")
    second_review_by_q = {}
    for r in old_negatives:
        second_review_by_q.setdefault(r["question_id"], []).append(r)

    token = Tokenizer.from_file(str(TOKENIZER_PATH))
    token.no_padding()
    token.enable_truncation(max_length=384)
    token_sha = sha(TOKENIZER_PATH)
    v5_doc_hashes = {
        PureWindowsPath(path).name.casefold(): digest
        for path, digest in v5["inputs"].items()
        if "documents\\normative\\" in str(PureWindowsPath(path)).lower()
    }

    positive_rows, negative_rows, secondary_rows = [], [], []
    selected = [d for d in dispositions.values() if d["new_split"] == "train"]
    if len(selected) != 15 or set(POSITIVE_REASONS) != {d["question_id"] for d in selected}:
        raise ValueError("positive_review_inventory_mismatch")
    for disp in sorted(selected, key=lambda d: d["question_id"]):
        qid = disp["question_id"]
        item, reg, rb, proof = raw_items[qid], registry[qid], source_rebind[qid], q40[qid]
        row = item["row"]
        query, facts, historical_passage, chunk_id = raw_parts(row)
        current_fact_hash = digest(facts)
        if item["raw_row_sha256"] != reg["selected_revision"]["raw_row_sha256"]:
            raise ValueError(f"selected_raw_revision_mismatch:{qid}")
        if disp["question_row_sha256"] != reg["row_sha256"] or reg["row_sha256"] != rb["row_sha256"] or rb["row_sha256"] != proof["row_sha256"]:
            raise ValueError(f"normalized_question_row_binding_mismatch:{qid}")
        if rb["query"] != query or rb["required_facts"] != facts:
            raise ValueError(f"source_rebind_question_content_mismatch:{qid}")
        if proof["fact_revision_sha256"] == current_fact_hash or row.get("fact_revision_sha256") == current_fact_hash:
            raise ValueError(f"expected_prior_fact_hash_mismatch_not_reproduced:{qid}")
        if digest(facts) != current_fact_hash:
            raise ValueError(f"canonical_fact_hash_instability:{qid}")
        if not facts or any(not f.get("quote") for f in facts):
            raise ValueError(f"required_facts_incomplete:{qid}")
        split_row = split.get(chunk_id)
        candidate = candidate_rows.get(chunk_id)
        if not split_row or not candidate:
            raise ValueError(f"source_candidate_missing:{qid}")
        if split_row["canonical_family"] != disp["canonical_family"] or split_row["source_group_id"] != disp["source_group_id"] or split_row["split"] != "train":
            raise ValueError(f"split_revision_binding_mismatch:{qid}")
        if any(f["quote"] not in candidate["text"] for f in facts):
            raise ValueError(f"positive_quote_not_in_current_candidate:{qid}")
        source_path = CORPUS / Path(candidate["source_md"].replace("/", "\\"))
        if not source_path.is_file():
            raise ValueError(f"source_markdown_missing:{qid}")
        source_sha = sha(source_path)
        if source_sha != v5_doc_hashes.get(source_path.name.casefold()):
            raise ValueError(f"source_document_hash_mismatch:{qid}")
        enc = token.encode(query, candidate["text"])
        ends = {s: max((end for got, (_, end) in zip(enc.sequence_ids, enc.offsets) if got == s), default=0) for s in (0, 1)}
        visible = candidate["text"][:ends[1]]
        if ends[0] != len(query) or len(enc.ids) > 384 or any(f["quote"] not in visible for f in facts):
            raise ValueError(f"positive_runtime384_failed:{qid}")

        if qid in shortlists:
            if qid not in second_review_by_q or len(second_review_by_q[qid]) != 2:
                raise ValueError(f"negative_decision_count_missing:{qid}")
            if shortlists[qid]["query"] != query or shortlists[qid]["required_facts"] != facts:
                raise ValueError(f"v60_query_fact_mismatch:{qid}")
        elif qid not in duplicates:
            raise ValueError(f"question_missing_v60_disposition:{qid}")

        positive_rows.append({
            "question_id": qid,
            "normalized_question_row_sha256": reg["row_sha256"],
            "selected_raw_row_sha256": item["raw_row_sha256"],
            "query": query,
            "required_facts": facts,
            "new_fact_revision_sha256": current_fact_hash,
            "old_q40_fact_revision_sha256": proof["fact_revision_sha256"],
            "old_raw_row_claimed_fact_revision_sha256": row.get("fact_revision_sha256"),
            "old_fact_revision_reused": False,
            "source_rebind_matches_exact_query_facts": True,
            "canonical_family": disp["canonical_family"],
            "source_group_id": disp["source_group_id"],
            "split_revision": "question-pool-split-v7-codex",
            "positive_chunk_id": chunk_id,
            "positive_candidate_row_sha256": candidate_line_hashes[chunk_id],
            "positive_candidate_text_sha256": sha_bytes(candidate["text"].encode("utf-8")),
            "positive_source_document_id": candidate["doc_id"],
            "positive_source_symbol": candidate["official_symbol"],
            "positive_source_markdown": candidate["source_md"],
            "positive_source_markdown_sha256": source_sha,
            "positive_source_candidate_manifest_sha256": sha(V5 / "manifest.json"),
            "positive_source_candidate_corpus_sha256": v5["outputs"]["source-corpus.candidate.jsonl"],
            "page_start": candidate["page_start"],
            "page_end": candidate["page_end"],
            "required_quotes_visible": True,
            "runtime_pair_tokens": len(enc.ids),
            "query_complete": True,
            "tokenizer_sha256": token_sha,
            "positive_semantic_verdict": "supported",
            "positive_review_reason": POSITIVE_REASONS[qid],
            "reviewer": "Codex /root",
            "review_scope": "new fact-hash revision; exact source quote, actor/scope and asked facts; not legal-currentness",
            "question_disposition": "duplicate_variant_excluded" if qid in duplicates else "pending_controller_source_admission",
            "negative_decisions_v61_count": len(second_review_by_q.get(qid, [])),
            "controller_admission": False,
            "train_admitted": False,
        })

    for decision in old_negatives:
        qid = decision["question_id"]
        pos = next(r for r in positive_rows if r["question_id"] == qid)
        if decision["query"] != pos["query"] or decision["required_facts"] != pos["required_facts"]:
            raise ValueError(f"negative_revision_content_mismatch:{qid}")
        if decision["fact_content_sha256"] != pos["new_fact_revision_sha256"]:
            raise ValueError(f"negative_fact_hash_mismatch:{qid}")
        negative_rows.append({
            **decision,
            "current_fact_revision_sha256": pos["new_fact_revision_sha256"],
            "bound_by_exact_query_and_fact_bytes": True,
            "original_decision_bytes_preserved": True,
            "reviewer": decision["reviewer"],
            "controller_admission": False,
            "train_admitted": False,
        })

    for qid, group in sorted(second_review_by_q.items()):
        if qid not in SECOND_PASS_REASONS or len(group) != 2:
            raise ValueError(f"secondary_review_inventory_mismatch:{qid}")
        secondary_rows.append({
            "question_id": qid,
            "candidate_decision_ids": [d["candidate_id"] for d in group],
            "candidate_chunk_ids": [d["chunk_id"] for d in group],
            "verdict": "negative_none_confirmed",
            "review_reason": SECOND_PASS_REASONS[qid],
            "reviewer": "Codex /root (after reading /root/independent_negative_review report)",
            "second_pass_agent": "/root/independent_negative_review",
            "same_model_family": True,
            "independent_model_family_review": False,
            "provider_calls": 0,
            "bound_fact_revision_sha256": next(r["new_fact_revision_sha256"] for r in positive_rows if r["question_id"] == qid),
        })

    pos_text = "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in positive_rows)
    neg_text = "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in negative_rows)
    sec_text = "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in secondary_rows)
    POS_OUT.write_text(pos_text, encoding="utf-8")
    NEG_OUT.write_text(neg_text, encoding="utf-8")
    REVIEW_OUT.write_text(sec_text, encoding="utf-8")
    summary = {
        "schema": "question-pool-fact-revision-rebind-v63-codex",
        "as_of": "2026-11-01",
        "reviewer": "Codex /root",
        "provider_calls": 0,
        "question_rows": len(positive_rows),
        "exact_selected_raw_row_bindings": len(positive_rows),
        "source_rebind_query_fact_matches": len(positive_rows),
        "new_canonical_fact_revisions": len(positive_rows),
        "old_q40_fact_hashes_not_reused": len(positive_rows),
        "positive_facts_rejudged": len(positive_rows),
        "positive_quote_runtime384_pass": sum(r["required_quotes_visible"] and r["runtime_pair_tokens"] <= 384 for r in positive_rows),
        "max_positive_pair_tokens": max(r["runtime_pair_tokens"] for r in positive_rows),
        "negative_decisions_rebound": len(negative_rows),
        "negative_decisions_with_second_codex_pass": sum(len(x["candidate_decision_ids"]) for x in secondary_rows),
        "same_model_family": True,
        "independent_model_family_review": False,
        "duplicate_rows_excluded": sum(r["question_disposition"] == "duplicate_variant_excluded" for r in positive_rows),
        "external_dependency_quarantine_rows": 25,
        "controller_admission": False,
        "train_admitted": False,
        "train_ready": False,
        "supersedes_for_admission": "V62: its source/token checks are retained, but it attached the stale Q40 fact hash without comparing it to the exact selected raw facts.",
        "limitations": [
            "The historical Q40 and raw-row fact hashes disagree with the new canonical digest; prior positive semantic receipts are not reused.",
            "Positive facts were re-reviewed by Codex against exact source candidate passages; this is not independent human review or legal-currentness certification.",
            "The negative decisions retain original Codex provenance; the second pass is another Codex agent, not an independent model family.",
            "The current source admission/controller contract is not changed and no row is admitted to TRAIN.",
        ],
    }
    SUMMARY.write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    input_paths = [
        HERE / "manifest-v7.json", HERE / "manifest-v60.json", HERE / "manifest-v61.json",
        HERE / "manifest-v62.json", HERE / "positive-source-proof-v62.jsonl", HERE / "summary-v62.json",
        HERE / "question-dispositions-v7.jsonl", HERE / "source-split-decisions-v7.jsonl",
        HERE / "negative-shortlist-v60.jsonl", HERE / "duplicate-dispositions-v60.jsonl",
        HERE / "codex-negative-decisions-v61.jsonl",
        HERE / "build_v62_positive_proof.py", HERE / "verify_v62.py",
        HERE / "build_v63_revision_rebind.py", HERE / "verify_v63.py",
        ROOT / "reports/question-pool-supported-split-proof-v1/manifest.json",
        ROOT / "reports/question-pool-supported-split-proof-v1/quarantined40.jsonl",
        ROOT / "reports/question-pool-reconciliation-v2/manifest.json",
        ROOT / "reports/question-pool-reconciliation-v2/raw-rows.jsonl",
        ROOT / "reports/question-pool-reconciliation-v2/registry.jsonl",
        ROOT / "reports/question-pool-source-rebind-v4/manifest.json",
        ROOT / "reports/question-pool-source-rebind-v4/source-rebind.jsonl",
        V5 / "manifest.json", V5 / "source-corpus.candidate.jsonl",
        ROOT / "tools/data/amendment_train_labels.py", TOKENIZER_PATH,
        ROOT / "tools/data/question_pool_campaign.py",
    ]
    inputs = {str(p.resolve()): sha(p) for p in input_paths}
    outputs = {p.name: sha(p) for p in [POS_OUT, NEG_OUT, REVIEW_OUT, SUMMARY]}
    MANIFEST.write_text(json.dumps({
        "schema": "question-pool-fact-revision-rebind-v63-codex-manifest",
        "inputs": inputs, "outputs": outputs, "provider_calls": 0,
        "controller_admission": False, "train_admitted": False,
    }, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(summary, ensure_ascii=False))


if __name__ == "__main__":
    main()
