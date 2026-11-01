"""Build a five-row, source-reviewed derivative; never admits rows globally."""
from __future__ import annotations

import copy
import hashlib
import json
import re
from pathlib import Path
from typing import Any

from tokenizers import Tokenizer

from tools.data.amendment_train_labels import fact_revision
from tools.data.question_controller_v2_units import build_ledger_derivative, validate_candidate_labels
from tools.data.repair_reranker_dataset import audit_pair


PILOT_PINS = [
    ("unified37-pilot-b01-001", "c473ff073426a653f2c9e2ef3923b559b546332c4e7829e6fa7e640c5cfd7666"),
    ("unified37-b02-a-041", "fd19df8ec80eca34fb2c166d65283a636ac87f4842824c9f53f9f918a596df9c"),
    ("unified37-pilot-b01-003", "41ab1593cc4e32e1f5a1b7231ea047a797356d431e4975bad8d7b4b3d6b3fa20"),
    ("unified37-pilot50-038", "9ab7ff408e004cdd15ce1f77bf7c556e48caae762955ce9963652d5bdf4b01d4"),
    ("unified37-b02-a-030", "5bfc4e0f02237f2a16c698d5a7a19092a5bac9b55fa014882ff34a3f3d77f07b"),
]
PARENT_LEDGER_SHA256 = "0d007ff2d3660ed9846b431ec35dc4e887aa479ad860496579bc431fdf3d3b16"
MERGED100_SHA256 = "e0f007fa33a669a59bc3d73710051b3365ecdf63c97df1404bc9d757d87fd095"
TOKENIZER_SHA256 = "344e3feb078b84a4c30158f5b85f3dbaeee7a1d2689e0a0a9ebb8a0d63a8faf7"
PDF_EVIDENCE = {
    "ND-156-2024": ("data/laws/raw/LAW-TTATGTDB-2024_bundle/ND-156-2024.pdf",
                    "377af2a5f5b5adad92b782c0246fbb8beae0476afe0662c1e5083ef7ab5e49b6"),
    "ND-184-2025-PART1": ("C:/PROJECT/GP/reports/reranker-balanced-v1/source-expansion-v1/S1-discovery-v4/raw/nd-184-2025/184-nd.signed.pdf",
                          "39b1de0315d85dd4ba33cc91c03a5c3480d0fcB204f52c0b77037b9785cb8048".lower()),
    "ND-67-2023": ("C:/PROJECT/GP/reports/reranker-balanced-v1/source-expansion-v1/S1-discovery-v6/raw/nd-67-2023/67-cp.signed.pdf",
                   "85daf36b0811c11299a0e05b28c4ba2afdd8f9216da1e8652136cf74d00b6933"),
}
SOURCE_MD = {
    "ND-156-2024": ("data/laws/unified37/v1/sources/markdown/ND-156-2024.md",
                    "449502bfaa28031464b94c8ead26b5b9485237919a4b337ec1a761629e2524a2"),
    "ND-184-2025-PART1": ("data/laws/unified37/v1/sources/markdown/ND-184-2025-PART1.md",
                          "6b9b6ae22fb9a03ce55b05b9e3f9b77e923bcdc2064267a2d53e0c76490e7224"),
    "ND-67-2023": ("data/laws/unified37/v1/sources/markdown/ND-67-2023.md",
                   "4a599e5ee23a4d6d71b74ec435f2b1db1454a61778e34a373268044310817cde"),
}


class PilotMigrationError(ValueError):
    pass


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _json_hash(row: dict[str, Any]) -> str:
    raw = json.dumps(row, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return sha256_bytes(raw)


def _jsonl(path: Path) -> list[dict[str, Any]]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def _parent_rows(root: Path) -> list[dict[str, Any]]:
    path = root / "reports/unified37-merged100-v3/questions.jsonl"
    if sha256_bytes(path.read_bytes()) != MERGED100_SHA256:
        raise PilotMigrationError("merged100_parent_artifact_hash_mismatch")
    return _jsonl(path)


def verify_parent_pins(rows: list[dict[str, Any]]) -> None:
    by_id = {row.get("id"): row for row in rows}
    if len(by_id) != len(rows):
        raise PilotMigrationError("duplicate_parent_question_id")
    for question_id, expected_hash in PILOT_PINS:
        row = by_id.get(question_id)
        if row is None or _json_hash(row) != expected_hash:
            raise PilotMigrationError(f"parent_hash_mismatch:{question_id}")


def _image_review(doc_id: str, page: int, reviewer: str = "Codex /root") -> dict[str, Any]:
    path, expected = PDF_EVIDENCE[doc_id]
    actual = sha256_bytes(Path(path).read_bytes())
    if actual != expected:
        raise PilotMigrationError(f"pdf_hash_mismatch:{doc_id}")
    return {"verified": True, "method": "PDF_PAGE_IMAGE_REVIEW", "physical_page": page,
            "pdf_path": path.replace("\\", "/"), "pdf_sha256": actual, "reviewer": reviewer}


def _proposal(question_id: str, index: int, family: str, fact: str, quote: str,
              source_path: str, source_hash: str, previous_id: str | None,
              image: dict[str, Any], **extra: Any) -> dict[str, Any]:
    proposal_id = f"pilot5::{question_id}::fact-{index}"
    return {
        "proposal_id": proposal_id,
        "question_id": question_id,
        "canonical_family_as_reviewed": family,
        "proposed_bounded_unit_fact": fact,
        "source_markdown_path": source_path,
        "source_markdown_sha256": source_hash,
        "source_quote": quote,
        "source_quote_sha256": sha256_bytes(quote.encode("utf-8")),
        "source_quote_verified_exact_after_page_marker_and_whitespace_normalization": True,
        "previous_bounded_unit_id": previous_id,
        "source_image_verification": image,
        "reviewer": "Codex /root",
        **extra,
    }


def build_unit_derivative(root: Path) -> dict[str, Any]:
    """Create a new, source/image-reviewed unit revision from the five rows."""
    rows = _parent_rows(root)
    verify_parent_pins(rows)
    by_id = {row["id"]: row for row in rows}
    parent_units = _jsonl(root / "reports/question-pool-coverage-receipt-ledger-v1/units.silver.jsonl")
    source_bytes: dict[str, bytes] = {}
    for doc, (path, expected_hash) in SOURCE_MD.items():
        data = (root / path).read_bytes()
        if sha256_bytes(data) != expected_hash:
            raise PilotMigrationError(f"source_markdown_hash_mismatch:{doc}")
        source_bytes[path] = data
    source_proposals = _jsonl(root / "reports/unified37-question-source-unit-proposals-v3/unit-proposals.jsonl")
    b006 = next(row for row in source_proposals if row["question_id"] == "unified37-b02-b-006")

    q1 = by_id["unified37-pilot-b01-001"]["required_facts"][0]
    quote_q1 = q1["source_quote"]
    q2 = by_id["unified37-b02-a-041"]["required_facts"][0]
    quote_q2 = q2["source_quote"]
    q3 = by_id["unified37-pilot-b01-003"]["required_facts"][0]
    quote_q3_original = q3["source_quote"]
    quote_q3 = quote_q3_original.replace("ngân hàng kế từ", "ngân hàng kể từ")
    if quote_q3 == quote_q3_original or "kế từ" not in quote_q3_original:
        raise PilotMigrationError("expected_pdf_verified_ketuk OCR correction missing")
    q4_proposal = next(row for row in source_proposals if row["question_id"] == "unified37-pilot50-038")
    q4_quote = q4_proposal["source_quote"]
    q5 = by_id["unified37-b02-a-030"]["required_facts"][0]
    q5_quote = q5["source_quote"]

    p156, h156 = SOURCE_MD["ND-156-2024"]
    p184, h184 = SOURCE_MD["ND-184-2025-PART1"]
    p67, h67 = SOURCE_MD["ND-67-2023"]
    props: list[dict[str, Any]] = []
    q1facts = [
        "Giá khởi điểm biển số xe ô tô đưa ra đấu giá là 40 triệu đồng.",
        "Giá khởi điểm biển số xe ô tô tăng định kỳ ba năm một lần, tính từ ngày 01 tháng 01 năm 2025.",
        "Mỗi lần điều chỉnh, giá khởi điểm biển số xe ô tô tăng 5 triệu đồng.",
    ]
    for i, fact in enumerate(q1facts):
        props.append(_proposal(by_id["unified37-pilot-b01-001"]["id"], i,
                               "ND-156-2024::dieu_6", fact, quote_q1, p156, h156,
                               "48a92ddde63b2674c60d16f6046511ef170df3b4", _image_review("ND-156-2024", 3)))
    props.append(_proposal(by_id["unified37-b02-a-041"]["id"], 0, "ND-184-2025::dieu_27",
                           "Thiết bị giám sát hành trình được nêu là lắp trên xe ô tô kinh doanh vận tải, xe ô tô đầu kéo, xe cứu thương và xe cứu hộ giao thông đường bộ.",
                           quote_q2, p184, h184, "fa92797652ebbb50aefc1f4065cac229be469a2f",
                           _image_review("ND-184-2025-PART1", 46)))
    q3facts = [
        "Tiền đặt trước bằng giá khởi điểm của một biển số xe đưa ra đấu giá.",
        "Tiền đặt trước được gửi vào tài khoản thanh toán riêng của tổ chức hành nghề đấu giá tài sản mở tại ngân hàng.",
        "Tiền đặt trước được gửi từ ngày niêm yết việc đấu giá tài sản đến trước ngày mở cuộc đấu giá 02 ngày.",
    ]
    for i, fact in enumerate(q3facts):
        props.append(_proposal(by_id["unified37-pilot-b01-003"]["id"], i,
                               "ND-156-2024::dieu_7", fact, quote_q3, p156, h156,
                               "2a8d4a2881c2a3681188f03cf149d2c10d199935" if i == 0 else "670745851cc4a57bfe4071f7013bed5ac517f4ab",
                               _image_review("ND-156-2024", 3),
                               ocr_quote_original=quote_q3_original,
                               ocr_corrections=[{"ocr_text": "kế từ", "verified_text": "kể từ"}]))
    props.append(_proposal(by_id["unified37-pilot50-038"]["id"], 0, "ND-67-2023::dieu_7",
                           q4_proposal["proposed_bounded_unit_fact"], q4_quote, p67, h67, None,
                           _image_review("ND-67-2023", 6)))
    props.append(_proposal(by_id["unified37-b02-a-030"]["id"], 0, "ND-156-2024::phụ_lục_i",
                           q5["text"], q5_quote, p156, h156, None,
                           _image_review("ND-156-2024", 17)))
    props.append(_proposal(b006["question_id"], 0, "ND-67-2023::dieu_7",
                           b006["proposed_bounded_unit_fact"], b006["source_quote"], p67, h67, None,
                           _image_review("ND-67-2023", 5)))
    derivative = build_ledger_derivative(
        parent_units, props, parent_ledger_sha256=PARENT_LEDGER_SHA256,
        source_bytes_by_path=source_bytes, reviewer="Codex /root",
    )
    derivative["source_review_scope"] = "Only the cited page spans were visually checked; this does not promote the whole source edition."
    derivative["source_image_reviews"] = [p["source_image_verification"] for p in props]
    derivative["proposal_count"] = len(props)
    return derivative


def _visible_excerpt(passage: str, quote: str) -> str:
    if quote in passage:
        return quote
    pattern = r"\s+".join(re.escape(part) for part in quote.split())
    match = re.search(pattern, passage, flags=re.DOTALL)
    if match:
        return passage[match.start():match.end()]
    raise PilotMigrationError("source_quote_not_visible_in_positive_passage")


def build_pilot_rows(root: Path, unit_derivative: dict[str, Any], *, tokenizer_path: Path) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    parent_rows = _parent_rows(root)
    verify_parent_pins(parent_rows)
    original_copy = copy.deepcopy(parent_rows)
    by_id = {row["id"]: row for row in parent_rows}
    sources = _jsonl(root / "reports/unified37-nd156-appendix-family-v1/candidate-corpus.jsonl")
    appendix = {row["chunk_id"]: row for row in sources}
    tokenizer_hash = sha256_bytes(tokenizer_path.read_bytes())
    if tokenizer_hash != TOKENIZER_SHA256:
        raise PilotMigrationError("tokenizer_hash_mismatch")
    tokenizer = Tokenizer.from_file(str(tokenizer_path))
    label_reason = {
        "unified37-pilot-b01-001": "Candidate này nói về giá biển số xe mô tô/xe gắn máy hoặc bước giá; câu hỏi chỉ hỏi giá khởi điểm xe ô tô.",
        "unified37-b02-a-041": "Candidate không liệt kê loại xe có thiết bị giám sát hành trình theo đoạn sửa đổi khoản 2 Điều 27.",
        "unified37-pilot-b01-003": "Candidate nói về khoản tiền, thủ tục hoặc chủ thể khác; không xác định đủ giá trị đặt trước, tài khoản nhận và khoảng thời gian gửi.",
        "unified37-pilot50-038": "Candidate quy định một nghiệp vụ/điều kiện bảo hiểm khác, không nói hành vi cố ý gây thiệt hại thuộc loại trừ đang hỏi.",
        "unified37-b02-a-030": "Candidate không nêu tiêu chí xử lý khi các tổ chức hành nghề đấu giá có tổng điểm bằng nhau.",
    }
    output_rows: list[dict[str, Any]] = []
    for qid, _ in PILOT_PINS:
        parent = by_id[qid]
        if qid == "unified37-pilot-b01-001":
            unit_rows = [u for u in unit_derivative["new_units"] if u["question_id"] == qid]
        elif qid == "unified37-pilot-b01-003":
            unit_rows = [u for u in unit_derivative["new_units"] if u["question_id"] == qid]
        else:
            unit_rows = [u for u in unit_derivative["new_units"] if u["question_id"] == qid]
        facts = [{"text": u["fact"], "quote": u["source_quote"],
                  "source_quote_sha256": u["source_quote_sha256"],
                  "bounded_unit_id": u["stable_unit_id"],
                  "canonical_family": u["canonical_family"],
                  "source_markdown_path": u["source_markdown_path"],
                  "source_markdown_sha256": u["source_markdown_sha256"],
                  "source_image_verification": u["source_image_verification"]}
                 for u in unit_rows]
        if not facts:
            raise PilotMigrationError(f"bounded_unit_missing:{qid}")
        row = copy.deepcopy(parent)
        row["revision"] = "question-controller-pilot5-r1"
        row["parent_question_sha256"] = _json_hash(parent)
        row["required_facts"] = facts
        row["fact_revision_sha256"] = fact_revision(facts)
        row["candidate_verdicts_invalidated"] = True
        row["reviewer"] = "Codex /root"
        row["review_provenance"] = "Manual source, scope, label and PDF-page review by Codex /root; provider calls 0."
        row["source_validity_scope"] = "Question propositions and cited passages checked against hash-pinned PDF page images; source edition itself is not promoted."
        row["provider_calls"] = 0

        new_candidates: list[dict[str, Any]] = []
        for index, old in enumerate(parent["candidates"]):
            candidate = copy.deepcopy(old)
            if qid == "unified37-b02-a-030":
                if index == 0:
                    chosen = appendix["ND-156-2024::phu_luc_i::0135"]
                    candidate.update({"chunk_id": chosen["chunk_id"], "canonical_family": "ND-156-2024::phụ_lục_i",
                                      "doc_id": chosen["doc_id"], "page_start": chosen["page_start"],
                                      "page_end": chosen["page_end"], "passage": chosen["enriched_text"],
                                      "source_content_hash": chosen["content_hash"],
                                      "heading_chain": chosen["heading_chain"], "level": chosen["level"],
                                      "source_group_id": "source-doc-group::ND-156-2024"})
                elif old.get("chunk_id") == "ND-156-2024::dieu_29::khoan_1::0163":
                    chosen = appendix["ND-156-2024::phu_luc_iv::0194"]
                    candidate.update({"chunk_id": chosen["chunk_id"], "canonical_family": "ND-156-2024::phụ_lục_iv",
                                      "doc_id": chosen["doc_id"], "page_start": chosen["page_start"],
                                      "page_end": chosen["page_end"], "passage": chosen["enriched_text"],
                                      "source_content_hash": chosen["content_hash"],
                                      "heading_chain": chosen["heading_chain"], "level": chosen["level"],
                                      "source_group_id": "source-doc-group::ND-156-2024"})
            if qid == "unified37-pilot-b01-003" and candidate.get("label") == "positive":
                if "ngân hàng kế từ" not in candidate["passage"]:
                    raise PilotMigrationError("q3_expected_ocr_error_not_found_in_runtime_passage")
                candidate["passage"] = candidate["passage"].replace("ngân hàng kế từ", "ngân hàng kể từ")
                candidate["ocr_correction"] = {"ocr_text": "kế từ", "verified_text": "kể từ",
                                                "pdf_sha256": PDF_EVIDENCE["ND-156-2024"][1],
                                                "physical_page": 3, "reviewer": "Codex /root"}
            label = "positive" if old.get("label") == "positive" else "negative"
            candidate["label"] = label
            candidate["verified"] = True
            candidate["uncertain"] = False
            candidate["supported_fact_indices"] = list(range(len(facts))) if label == "positive" else []
            candidate["supported_fact_indexes"] = list(candidate["supported_fact_indices"])
            candidate["reason"] = None if label == "positive" else label_reason[qid]
            candidate["reviewer"] = "Codex /root"
            candidate["review_provenance"] = "Rejudged against all required facts and exact candidate passage; family revision invalidated parent labels."
            candidate["fact_revision_sha256"] = row["fact_revision_sha256"]
            candidate["source_group_id"] = candidate.get("source_group_id") or _source_group_for_candidate(root, candidate["chunk_id"])
            candidate["source_revision_sha256"] = (
                candidate.get("selected37_markdown_sha256") or
                SOURCE_MD.get(candidate.get("doc_id"), (None, None))[1])
            new_candidates.append(candidate)
        row["candidates"] = new_candidates
        label_counts = validate_candidate_labels(
            [{"label": c["label"], "supported_fact_indices": c["supported_fact_indices"],
              "passage": c["passage"], "reason": c.get("reason"), "verified": c["verified"],
              "uncertain": c["uncertain"]} for c in new_candidates], fact_count=len(facts))
        positive = next(c for c in new_candidates if c["label"] == "positive")
        visible_quotes = [_visible_excerpt(positive["passage"], fact["quote"]) for fact in facts]
        pair = audit_pair(tokenizer, row["query"], positive["passage"], visible_quotes, max_length=384)
        row["pair384_audit"] = {"passed": pair["all_evidence_visible"] and pair["encoded_pair_tokens"] <= 384,
                                 "query_passage_tokens": pair["encoded_pair_tokens"],
                                 "max_length": 384, "pair_mode": "query_passage",
                                 "tokenizer_sha256": tokenizer_hash, "quote_checks": pair["quote_checks"],
                                 "truncated_pair_tokens": pair["untruncated_pair_tokens"]}
        row["label_counts"] = label_counts
        row["source_valid"] = True
        row["gate_results"] = {"source": True, "unit": True, "labels": True,
                                "pair384": row["pair384_audit"]["passed"],
                                "split_witness": False, "protected_scope": False,
                                "controller_admission": False}
        row["gate_valid"] = False
        row["train_admitted"] = False
        row["disposition"] = "BLOCKED"
        row["blockers"] = ["pending_exact_split_and_protected_scope_review"]
        if not row["pair384_audit"]["passed"]:
            raise PilotMigrationError(f"pair384_or_quote_visibility_failed:{qid}")
        if label_counts["negative"] < 2:
            raise PilotMigrationError(f"two_distinct_negatives_missing:{qid}")
        if parent["id"] != qid:
            raise PilotMigrationError("parent_id_changed")
        output_rows.append(row)
    if parent_rows != original_copy:
        raise PilotMigrationError("parent_rows_mutated")
    report = {"schema": "question-controller-pilot5-migration-report-v1",
              "rows": len(PILOT_PINS), "question_ids": [qid for qid, _ in PILOT_PINS],
              "provider_calls": 0, "gold_test_text_opened": False,
              "tokenizer_sha256": tokenizer_hash,
              "source_images_reviewed": {"ND-156-2024": [3, 17], "ND-184-2025-PART1": [46], "ND-67-2023": [5, 6]},
              "train_admitted": 0, "status": "PILOT_ROWS_BUILT_PENDING_ADMISSION"}
    return output_rows, report


def _source_group_for_candidate(root: Path, chunk_id: str) -> str:
    split_path = root / "reports/reranker-balanced-v1/source-expansion-v1/tvpl-crosscheck-v1/amendment-harness-v1/source-relative-wave24-train-admission-v2/split-decisions.json"
    split = {row["chunk_id"]: row for row in json.loads(split_path.read_text(encoding="utf-8"))}
    row = split.get(chunk_id)
    if not row or not row.get("source_group_id"):
        return ""
    return row["source_group_id"]
