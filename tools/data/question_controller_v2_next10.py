"""Build a Codex-reviewed, source-pinned derivative for the next ten questions."""
from __future__ import annotations

import copy
import hashlib
import json
import re
from pathlib import Path
from typing import Any

from tokenizers import Tokenizer

from tools.data.amendment_train_labels import fact_revision
from tools.data.question_controller_v2_units import validate_candidate_labels
from tools.data.repair_reranker_dataset import audit_pair


PARENT_QUESTIONS = "reports/unified37-merged100-v3/questions.jsonl"
PARENT_QUESTIONS_SHA256 = "e0f007fa33a669a59bc3d73710051b3365ecdf63c97df1404bc9d757d87fd095"
SOURCE_MD = "data/laws/unified37/v1/sources/markdown/ND-156-2024.md"
SOURCE_MD_SHA256 = "449502bfaa28031464b94c8ead26b5b9485237919a4b337ec1a761629e2524a2"
SOURCE_PDF = "data/laws/raw/LAW-TTATGTDB-2024_bundle/ND-156-2024.pdf"
SOURCE_PDF_SHA256 = "377af2a5f5b5adad92b782c0246fbb8beae0476afe0662c1e5083ef7ab5e49b6"
TOKENIZER_SHA256 = "344e3feb078b84a4c30158f5b85f3dbaeee7a1d2689e0a0a9ebb8a0d63a8faf7"
SPLIT_PATH = "reports/reranker-balanced-v1/source-expansion-v1/tvpl-crosscheck-v1/amendment-harness-v1/source-relative-wave24-train-admission-v2/split-decisions.json"
SPLIT_SHA256 = "b298cc29624f44037b55321c46cf6da58b17a1ad4f3926de6d324351ddcda93c"
APPENDIX_PATH = "reports/unified37-nd156-appendix-family-v1/candidate-corpus.jsonl"
APPENDIX_SHA256 = "f85a43c0f73c5dbedc91e76a0392362131fa9dacc24fc95351ba7b18ddf7b07d"
CROSSWALK_PATH = "reports/unified37-question-reconciliation-166-v7/merged100-bounded-unit-crosswalk.jsonl"
CROSSWALK_SHA256 = "d64d32261838663ed1c0581f68aac3209e7846c3734158ca38e4106fd74cf41d"
UNIT_PATH = "reports/question-pool-coverage-receipt-ledger-v1/units.silver.jsonl"
UNIT_SHA256 = "0d007ff2d3660ed9846b431ec35dc4e887aa479ad860496579bc431fdf3d3b16"

PINS = {
    "unified37-pilot-b01-002": "2e94a561ca01655fd94a73457b0a5b34d1582da9c197166063e6a274131b53b4",
    "unified37-pilot-b01-004": "48445f21154b8ed3b64fef48390d39202f6f9857b6bbb8dd607cab0467854d4e",
    "unified37-pilot-b01-005": "89dbb3b116891df271fa5865b61a9c9d7ca9f2ace427eb947bd7704528e222f2",
    "unified37-pilot-b01-006": "cfa790f762c8289288465f9bdc82a245bd7ab67eed1689a40edeabf1e3e1eada",
    "unified37-pilot-b01-007": "90c811a690ab426aee0b63c4fdc109eebc7e2f204f1625d39adf9a09644b361e",
    "unified37-pilot-b01-008": "90c3f073b647fade6f4b7f997209e8207e8ba05c12b4b3e0cac20d102dfc95e7",
    "unified37-pilot-b01-009": "a202c9be1315f81e9c5910ecb6282db3f8316ea505cd38d7127cfe5e2f114423",
    "unified37-pilot-b01-010": "523afae057d18cbb29c0ffd6f8b203ca127c294c393afcea365f434f506ab1ad",
    "unified37-pilot-b01-011": "8dcd665d02d82f5b1cd84e46157513d6300810bc5283017394ec981cd2db07a3",
    "unified37-pilot-b01-012": "1a731860de24cf8ec8d2b5824c871916c44219feb453bc25c980ad9bcc973406",
}

FACT_SPLITS = {
    "unified37-pilot-b01-002": [
        "Giá khởi điểm của biển số xe mô tô, xe gắn máy đưa ra đấu giá là 5 triệu đồng.",
        "Mức giá khởi điểm này tăng định kỳ ba năm một lần, tính từ ngày 01 tháng 01 năm 2025.",
        "Mỗi lần điều chỉnh, mức giá khởi điểm tăng 1 triệu đồng.",
    ],
    "unified37-pilot-b01-007": [
        "Người tham gia đăng ký và nộp hồ sơ trên Trang thông tin đấu giá trực tuyến của tổ chức hành nghề đấu giá tài sản.",
        "Người tham gia tự chịu trách nhiệm về tính chính xác và trung thực của thông tin kê khai.",
    ],
    "unified37-pilot-b01-008": [
        "Tổ chức hành nghề đấu giá tài sản xét duyệt hồ sơ và đối chiếu thông tin người tham gia.",
        "Tổ chức hành nghề đấu giá tài sản phân công đấu giá viên điều hành cuộc đấu giá trực tuyến.",
        "Tổ chức hành nghề đấu giá tài sản xác thực biên bản bằng chữ ký số để gửi cho người trúng đấu giá.",
    ],
    "unified37-pilot-b01-009": [
        "Việc chuyển hồ sơ và tiền đặt trước phải thực hiện trong 03 ngày làm việc kể từ ngày kết thúc đấu giá.",
        "Tổ chức hành nghề đấu giá tài sản chuyển kết quả đấu giá, biên bản đấu giá và danh sách người trúng đấu giá bằng văn bản điện tử.",
        "Tổ chức hành nghề đấu giá tài sản đồng thời chuyển tiền đặt trước cho Bộ Công an.",
        "Việc chuyển nhằm để Bộ Công an phê duyệt kết quả trúng đấu giá và hoàn thiện thủ tục liên quan.",
    ],
    "unified37-pilot-b01-010": [
        "Người trúng đấu giá phải xác nhận biên bản đấu giá.",
        "Nếu người trúng đấu giá không xác nhận biên bản, Bộ Công an không ban hành Thông báo kết quả trúng đấu giá.",
    ],
    "unified37-pilot-b01-011": [
        "Điều kiện áp dụng là cuộc đấu giá không tổ chức được theo khoản 1 Điều 15 Nghị định 156/2024/NĐ-CP.",
        "Người tham gia được hoàn lại cả tiền hồ sơ và tiền đặt trước đã nộp.",
        "Việc hoàn trả được thực hiện trong 03 ngày làm việc.",
        "Thời hạn được tính từ ngày cuộc đấu giá bị dừng.",
    ],
}

PARTIALS = {
    "unified37-pilot-b01-007": {
        "ND-156-2024::dieu_14::khoan_2::0064": ([0], "Đoạn này chỉ xác nhận người tham gia truy cập trang trực tuyến và thực hiện thủ tục; không nêu riêng việc đăng ký/nộp hồ sơ hoặc trách nhiệm kê khai."),
    },
    "unified37-pilot-b01-008": {
        "ND-156-2024::dieu_14::khoan_6::0068": ([2], "Đoạn này nói Bộ Công an xác thực biên bản bằng chữ ký số; không xác nhận tổ chức hành nghề đấu giá là chủ thể thực hiện nhiệm vụ được hỏi."),
    },
    "unified37-pilot-b01-009": {
        "ND-156-2024::dieu_25::khoan_3::0116": ([0], "Đoạn này nêu mốc 03 ngày nhưng áp dụng cho hoàn tiền đặt trước của người không trúng đấu giá; không hỗ trợ bộ hồ sơ và việc chuyển tiền cho Bộ Công an."),
    },
    "unified37-pilot-b01-010": {
        "ND-156-2024::dieu_14::khoan_3::0065": ([0], "Đoạn này nêu biên bản được hiển thị để người trúng đấu giá xác nhận; không nói hậu quả khi họ không xác nhận."),
    },
    "unified37-pilot-b01-011": {
        "ND-156-2024::dieu_25::khoan_3::0116": ([2], "Đoạn này cũng nêu hoàn tiền trong 03 ngày làm việc, nhưng là trường hợp người không trúng đấu giá và tính từ ngày kết thúc cuộc đấu giá; không phải thời điểm cuộc đấu giá bị dừng."),
        "ND-156-2024::dieu_25::khoan_1::0114": ([2], "Đoạn này nêu hoàn tiền trong 03 ngày làm việc do thanh toán sai quy định và tính từ khi nhận đủ hồ sơ; không phải trường hợp cuộc đấu giá bị dừng."),
    },
}


class NextTenReviewError(ValueError):
    pass


def _sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _canonical_hash(row: dict[str, Any]) -> str:
    return _sha(json.dumps(row, ensure_ascii=False, sort_keys=True,
                           separators=(",", ":")).encode("utf-8"))


def _read_jsonl(path: Path) -> list[dict[str, Any]]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def _norm_source(text: str) -> str:
    text = re.sub(r"<!--\s*tc_page:[\s\S]*?-->", " ", text, flags=re.IGNORECASE)
    return " ".join(text.split())


def build_next10_rows(root: Path, *, tokenizer_path: Path) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    parent_path = root / PARENT_QUESTIONS
    parent_bytes = parent_path.read_bytes()
    if _sha(parent_bytes) != PARENT_QUESTIONS_SHA256:
        raise NextTenReviewError("merged100_parent_hash_mismatch")
    source_md_bytes = (root / SOURCE_MD).read_bytes()
    if _sha(source_md_bytes) != SOURCE_MD_SHA256:
        raise NextTenReviewError("source_markdown_hash_mismatch")
    pdf_bytes = (root / SOURCE_PDF).read_bytes()
    if _sha(pdf_bytes) != SOURCE_PDF_SHA256:
        raise NextTenReviewError("source_pdf_hash_mismatch")
    tokenizer_bytes = tokenizer_path.read_bytes()
    if _sha(tokenizer_bytes) != TOKENIZER_SHA256:
        raise NextTenReviewError("tokenizer_hash_mismatch")
    for rel, expected, name in (
            (SPLIT_PATH, SPLIT_SHA256, "split"), (APPENDIX_PATH, APPENDIX_SHA256, "appendix"),
            (CROSSWALK_PATH, CROSSWALK_SHA256, "crosswalk"), (UNIT_PATH, UNIT_SHA256, "unit_ledger")):
        if _sha((root / rel).read_bytes()) != expected:
            raise NextTenReviewError(f"{name}_parent_hash_mismatch")

    parents = _read_jsonl(parent_path)
    parent_by_id = {row.get("id"): row for row in parents}
    if len(parent_by_id) != 100:
        raise NextTenReviewError("merged100_parent_rows_invalid")
    crosswalk = {row["question_id"]: row for row in _read_jsonl(root / CROSSWALK_PATH)
                 if row.get("question_id") in PINS}
    if len(crosswalk) != len(PINS):
        raise NextTenReviewError("root_reviewed_crosswalk_rows_missing")
    ledger = {row["stable_unit_id"]: row for row in _read_jsonl(root / UNIT_PATH)}
    split_rows = json.loads((root / SPLIT_PATH).read_text(encoding="utf-8"))
    split_by_chunk = {row["chunk_id"]: row for row in split_rows}
    appendix_rows = _read_jsonl(root / APPENDIX_PATH)
    appendix_by_id = {row["chunk_id"]: row for row in appendix_rows}
    tokenizer = Tokenizer.from_file(str(tokenizer_path))
    source_norm = _norm_source(source_md_bytes.decode("utf-8-sig"))

    output: list[dict[str, Any]] = []
    page_by_id = {
        "unified37-pilot-b01-002": 3, "unified37-pilot-b01-004": 3,
        "unified37-pilot-b01-005": 4, "unified37-pilot-b01-006": 4,
        "unified37-pilot-b01-007": 6, "unified37-pilot-b01-008": 7,
        "unified37-pilot-b01-009": 8, "unified37-pilot-b01-010": 9,
        "unified37-pilot-b01-011": 11, "unified37-pilot-b01-012": 12,
    }

    for qid, expected_parent_hash in PINS.items():
        parent = parent_by_id.get(qid)
        if parent is None or _canonical_hash(parent) != expected_parent_hash:
            raise NextTenReviewError(f"question_parent_hash_mismatch:{qid}")
        mapping = crosswalk[qid]
        if (mapping.get("unit_crosswalk_disposition") != "ROOT_REVIEWED_BOUNDED_UNIT_MAPPING_FULL_SCOPE"
                or mapping.get("coverage_mapping_certified") is not True
                or mapping.get("global_train_admitted") is not False):
            raise NextTenReviewError(f"unit_crosswalk_not_root_reviewed:{qid}")
        bounded_ids = mapping.get("exact_quote_unit_ids")
        if not isinstance(bounded_ids, list) or len(bounded_ids) != 1 or bounded_ids[0] not in ledger:
            raise NextTenReviewError(f"exact_bounded_unit_missing:{qid}")
        unit = ledger[bounded_ids[0]]
        if unit.get("canonical_family") != parent["required_facts"][0].get("supported_by", [""])[0].rsplit("::", 2)[0]:
            # Family comes from the exact source chunk, not the candidate set.
            positive_id = next(c["chunk_id"] for c in parent["candidates"] if c.get("label") == "positive")
            if unit.get("canonical_family") != split_by_chunk[positive_id].get("canonical_family"):
                raise NextTenReviewError(f"bounded_unit_family_mismatch:{qid}")

        parent_fact = parent["required_facts"][0]
        quote = parent_fact.get("source_quote")
        if not isinstance(quote, str) or _norm_source(quote) not in source_norm:
            raise NextTenReviewError(f"source_quote_not_in_pinned_markdown:{qid}")
        fact_texts = FACT_SPLITS.get(qid, [parent_fact.get("text") or quote])
        if any(not isinstance(fact, str) or not fact.strip() for fact in fact_texts):
            raise NextTenReviewError(f"fact_split_invalid:{qid}")
        page = page_by_id[qid]
        image = {"verified": True, "method": "PDF_PAGE_IMAGE_REVIEW", "physical_page": page,
                 "pdf_path": SOURCE_PDF, "pdf_sha256": SOURCE_PDF_SHA256,
                 "reviewer": "Codex /root"}
        facts = [{"text": text, "quote": quote,
                  "source_quote_sha256": _sha(quote.encode("utf-8")),
                  "bounded_unit_id": bounded_ids[0],
                  "bounded_unit_scope": "root_reviewed_parent_unit; question facts are scoped components" if len(fact_texts) > 1 else "full_root_reviewed_parent_unit",
                  "canonical_family": unit["canonical_family"],
                  "source_markdown_path": SOURCE_MD,
                  "source_markdown_sha256": SOURCE_MD_SHA256,
                  "source_image_verification": image,
                  "crosswalk_row_sha256": _canonical_hash(mapping)} for text in fact_texts]

        row = copy.deepcopy(parent)
        row["revision"] = "question-controller-next10-r1"
        row["parent_question_sha256"] = expected_parent_hash
        row["required_facts"] = facts
        row["fact_revision_sha256"] = fact_revision(facts)
        row["candidate_verdicts_invalidated"] = True
        row["reviewer"] = "Codex /root"
        row["review_provenance"] = "Codex manual semantic review of question/facts/candidates, hash-pinned source and PDF page images; provider calls 0."
        row["source_validity_scope"] = "Question facts checked against the pinned PDF pages listed in source_image_verification; this does not promote the whole OCR edition or certify current legal validity."
        row["provider_calls"] = 0
        new_candidates: list[dict[str, Any]] = []

        for old in parent["candidates"]:
            candidate = copy.deepcopy(old)
            candidate_id = candidate["chunk_id"]
            if qid == "unified37-pilot-b01-004" and candidate_id == "ND-156-2024::dieu_29::khoan_3::0157":
                corrected = appendix_by_id.get("ND-156-2024::phu_luc_iii::0184")
                if not corrected or corrected.get("page_start") != 32:
                    raise NextTenReviewError("appendix_iii_corrected_candidate_missing")
                candidate.update({"chunk_id": corrected["chunk_id"],
                                  "canonical_family": "ND-156-2024::phụ_lục_iii",
                                  "doc_id": corrected["doc_id"], "page_start": corrected["page_start"],
                                  "page_end": corrected["page_end"], "passage": corrected["enriched_text"],
                                  "source_content_hash": corrected["content_hash"],
                                  "source_group_id": "source-doc-group::ND-156-2024",
                                  "source_revision_sha256": SOURCE_MD_SHA256,
                                  "parser_family_revision": "unified37-nd156-appendix-family-v1",
                                  "parser_candidate_corpus_sha256": APPENDIX_SHA256})
                candidate_id = candidate["chunk_id"]
                candidate["label"] = "negative"
                candidate["reason"] = "PDF vật lý trang 32 cho thấy đây là mục giá khởi điểm trong Phụ lục III (mẫu thông báo), không phải Điều 29; nội dung này không trả lời tiền bán hồ sơ được hỏi."

            if candidate_id != "ND-156-2024::phu_luc_iii::0184":
                split = split_by_chunk.get(candidate_id)
                if not split:
                    raise NextTenReviewError(f"exact_split_row_missing:{qid}:{candidate_id}")
                if split.get("canonical_family") != candidate.get("canonical_family"):
                    raise NextTenReviewError(f"candidate_family_mismatch:{qid}:{candidate_id}")
                if split.get("train") != "train" and split.get("split") != "train":
                    raise NextTenReviewError(f"candidate_not_train_split:{qid}:{candidate_id}")
                candidate["source_group_id"] = split.get("source_group_id")
                candidate["source_revision_sha256"] = SOURCE_MD_SHA256 if candidate.get("doc_id") == "ND-156-2024" else candidate.get("selected37_markdown_sha256")

            partial = PARTIALS.get(qid, {}).get(candidate_id)
            if partial:
                label, supported, reason = "partial", partial[0], partial[1]
            elif candidate.get("label") == "positive":
                label, supported, reason = "positive", list(range(len(facts))), None
            else:
                label, supported = "negative", []
                reason = candidate.get("reason") or "Passage không hỗ trợ required facts sau khi đối chiếu toàn bộ câu và chủ thể."
            candidate.update({"label": label, "verified": True, "uncertain": False,
                              "supported_fact_indexes": supported,
                              "supported_fact_indices": supported,
                              "reason": reason, "reviewer": "Codex /root",
                              "review_provenance": "Rejudged against exact current required-fact revision, full candidate passage and named legal actor; provider calls 0.",
                              "fact_revision_sha256": row["fact_revision_sha256"]})
            candidate["source_group_id"] = candidate.get("source_group_id") or ""
            page_start = candidate.get("page_start")
            if candidate_id == "ND-156-2024::phu_luc_iii::0184":
                candidate["source_image_verification"] = {**image, "physical_page": 32}
                candidate["source_group_id"] = "source-doc-group::ND-156-2024"
            elif candidate.get("label") == "positive":
                candidate["source_image_verification"] = image
            candidate["passage_sha256"] = _sha(candidate["passage"].encode("utf-8"))
            candidate["source_passage_sha256"] = _sha(str(candidate.get("source_passage") or candidate["passage"]).encode("utf-8"))

            visible_quotes = [fact["quote"] for fact in facts] if label == "positive" else []
            audit = audit_pair(tokenizer, row["query"], candidate["passage"], visible_quotes, max_length=384)
            tokens = audit["encoded_pair_tokens"]
            entire_visible = tokens <= 384 and audit["passage_visible_char_end"] >= len(candidate["passage"])
            if label == "positive" and not audit["all_evidence_visible"]:
                raise NextTenReviewError(f"positive_quote_not_visible:{qid}:{candidate_id}")
            if not entire_visible:
                raise NextTenReviewError(f"candidate_pair_truncated:{qid}:{candidate_id}:{tokens}")
            candidate["merge_runtime_pair384"] = {"tokens": tokens, "max_length": 384,
                                                    "tokenizer_sha256": TOKENIZER_SHA256,
                                                    "entire_passage_visible": entire_visible,
                                                    "quote_checks": audit["quote_checks"]}
            candidate["runtime_pair384"] = candidate["merge_runtime_pair384"]
            new_candidates.append(candidate)

        label_counts = validate_candidate_labels(
            [{"label": c["label"], "supported_fact_indices": c["supported_fact_indexes"],
              "passage": c["passage"], "reason": c.get("reason"),
              "verified": c["verified"], "uncertain": c["uncertain"]}
             for c in new_candidates], fact_count=len(facts))
        positive = next(c for c in new_candidates if c["label"] == "positive")
        positive_pair = audit_pair(tokenizer, row["query"], positive["passage"],
                                   [fact["quote"] for fact in facts], max_length=384)
        row["pair384_audit"] = {"passed": positive_pair["all_evidence_visible"]
                                 and positive_pair["encoded_pair_tokens"] <= 384,
                                 "query_passage_tokens": positive_pair["encoded_pair_tokens"],
                                 "max_length": 384, "pair_mode": "query_passage",
                                 "tokenizer_sha256": TOKENIZER_SHA256,
                                 "quote_checks": positive_pair["quote_checks"],
                                 "truncated_pair_tokens": positive_pair["untruncated_pair_tokens"]}
        row["candidates"] = new_candidates
        row["label_counts"] = label_counts
        row["source_valid"] = True
        row["gate_results"] = {"source": True, "unit": True, "labels": True,
                                "pair384": row["pair384_audit"]["passed"],
                                "split_witness": False, "protected_scope": False,
                                "controller_admission": False}
        row["gate_valid"] = False
        row["train_admitted"] = False
        row["disposition"] = "BLOCKED"
        row["assessment_status"] = "source_and_semantic_gates_verified"
        row["blockers"] = ["pending_exact_split_and_protected_scope_review"]
        if not row["pair384_audit"]["passed"]:
            raise NextTenReviewError(f"positive_pair384_failed:{qid}")
        output.append(row)

    receipt = {"schema": "question-controller-next10-review-v1",
               "question_ids": list(PINS), "question_count": len(output),
               "source_markdown_sha256": SOURCE_MD_SHA256,
               "source_pdf_sha256": SOURCE_PDF_SHA256,
               "tokenizer_sha256": TOKENIZER_SHA256,
               "provider_calls": 0, "reviewer": "Codex /root",
               "gold_test_text_opened": False,
               "source_pages_visually_reviewed": sorted(set(page_by_id.values()) | {32}),
               "source_edition_promoted": False}
    if parent_path.read_bytes() != parent_bytes:
        raise NextTenReviewError("parent_questions_mutated")
    return output, receipt
