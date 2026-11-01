"""Build the source-checked r6 derivative for the remaining merged100 rows.

This reuses only immutable, exact packet reviews; five revised/new questions
are explicitly rejudged from their current passages. Two source/unit blockers
remain reviewed-but-blocked and are never forced into TRAIN.
"""
from __future__ import annotations

import copy
import hashlib
import json
import re
import unicodedata
from pathlib import Path
from typing import Any

from tokenizers import Tokenizer

from tools.data.amendment_train_labels import fact_revision
from tools.data.question_controller_v2_units import validate_candidate_labels
from tools.data.repair_reranker_dataset import audit_pair


REVIEW_REVISION = "merged100-r6"
CURRENT_REVISION = "current-merged100-r6"
PARENT_PATH = "reports/unified37-merged100-v3/questions.jsonl"
PARENT_SHA256 = "e0f007fa33a669a59bc3d73710051b3365ecdf63c97df1404bc9d757d87fd095"
PREVIOUS_POINTER = "reports/question-pool-controller-v2/current-controller.json"
PREVIOUS_REVISION = "current-merged100-r5"
OLD_BATCH = "reports/unified37-question-next50-v2"
OLD_MANIFEST_SHA256 = "c51bf976a44886f853e7f7cecc0b2049c142e8befbbdc341574ae224d665b6ad"
CROSSWALK_PATH = "reports/unified37-question-reconciliation-166-v7/merged100-bounded-unit-crosswalk.jsonl"
CROSSWALK_SHA256 = "d64d32261838663ed1c0581f68aac3209e7846c3734158ca38e4106fd74cf41d"
MANUAL_CROSSWALK_PATH = "reports/unified37-question-reconciliation-166-v7/manual-crosswalk-review-100.jsonl"
UNIT_PATH = "reports/question-pool-coverage-receipt-ledger-v1/units.silver.jsonl"
UNIT_SHA256 = "0d007ff2d3660ed9846b431ec35dc4e887aa479ad860496579bc431fdf3d3b16"
SOURCES_PATH = "data/laws/unified37/v1/sources.jsonl"
SPLIT_PATH = "reports/reranker-balanced-v1/source-expansion-v1/tvpl-crosscheck-v1/amendment-harness-v1/source-relative-wave24-train-admission-v2/split-decisions.json"
TOKENIZER_PATH = Path("C:/PROJECT/GP-corpus-clean-v2/models/legal-reranker-v2-int8/tokenizer.json")
TOKENIZER_SHA256 = "344e3feb078b84a4c30158f5b85f3dbaeee7a1d2689e0a0a9ebb8a0d63a8faf7"
IMAGE_DIR = "reports/question-pool-controller-v2/merged100-r6/source-page-images"
REVIEWER = "Codex /root"
BLOCKED_IDS = {"unified37-b02-b-006", "unified37-b02-a-031"}
MANUAL_REJUDGE_IDS = {
    "unified37-b02-b-002", "unified37-b02-b-031", "unified37-b02-b-033",
    "unified37-pilot50-049", "unified37-pilot50-050",
}


class Remaining50Error(ValueError):
    pass


def _sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _canonical_hash(value: dict[str, Any]) -> str:
    return _sha(json.dumps(value, ensure_ascii=False, sort_keys=True,
                           separators=(",", ":")).encode("utf-8"))


def _read_jsonl(path: Path) -> list[dict[str, Any]]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8-sig").splitlines()
            if line.strip()]


def _norm(text: str) -> str:
    text = re.sub(r"<!--\s*tc_page:[\s\S]*?-->", " ", text, flags=re.IGNORECASE)
    return " ".join(unicodedata.normalize("NFC", text).split())


def _quote_in_passage(source_quote: str, passage: str) -> str:
    """Align only whitespace layout; preserve every source character/token."""
    pattern = r"\s+".join(re.escape(part) for part in source_quote.split())
    match = re.search(pattern, passage)
    if not match or _norm(match.group(0)) != _norm(source_quote):
        raise Remaining50Error("source_quote_not_alignable_to_runtime_passage")
    return match.group(0)


def select_remaining50_ids(parent_rows: list[dict[str, Any]],
                            already_admitted: set[str]) -> list[str]:
    if (len(parent_rows) != 100 or len({row.get("id") for row in parent_rows}) != 100
            or len(already_admitted) != 50):
        raise Remaining50Error("parent_or_current_membership_must_be_100_and_50")
    selected = [row["id"] for row in parent_rows if row["id"] not in already_admitted]
    if len(selected) != 50 or set(selected) & already_admitted:
        raise Remaining50Error("remaining50_selection_invalid")
    return selected


def _verify_old_batch(root: Path) -> tuple[dict[str, dict[str, Any]], dict[tuple[str, str], dict[str, Any]], dict[str, Any]]:
    base = root / OLD_BATCH
    manifest_path = base / "manifest.json"
    manifest_bytes = manifest_path.read_bytes()
    if OLD_MANIFEST_SHA256 and _sha(manifest_bytes) != OLD_MANIFEST_SHA256:
        raise Remaining50Error("prior_next50_manifest_hash_mismatch")
    manifest = json.loads(manifest_bytes)
    if manifest.get("train_admitted") is not False or manifest.get("provider_calls") != 0:
        raise Remaining50Error("prior_next50_is_not_immutable_nontrain_codex_artifact")
    for item in manifest.get("artifacts", []):
        path = base / Path(item["path"])
        if not path.is_file() or _sha(path.read_bytes()) != item.get("sha256"):
            raise Remaining50Error(f"prior_artifact_hash_mismatch:{item.get('path')}")
    index = json.loads((base / "provenance-index.json").read_text(encoding="utf-8"))
    pinned_hashes = {str(item.get("sha256")) for item in manifest.get("artifacts", [])}
    questions = {row["id"]: row for row in _read_jsonl(base / "questions.jsonl")}
    labels: dict[tuple[str, str], dict[str, Any]] = {}
    for row in _read_jsonl(base / "candidate-label-ledger.jsonl"):
        key = (row.get("question_id"), row.get("candidate", {}).get("chunk_id"))
        if key in labels:
            raise Remaining50Error(f"duplicate_prior_candidate_review:{key}")
        if row.get("review_file_sha256") not in pinned_hashes:
            raise Remaining50Error(f"unmanifested_candidate_review_file:{key}")
        labels[key] = row
    if len(questions) != 50 or len(labels) != 300:
        raise Remaining50Error("prior_next50_question_or_candidate_ledger_count_mismatch")
    return questions, labels, {"manifest_sha256": _sha(manifest_bytes),
                               "provenance_index_sha256": _sha((base / "provenance-index.json").read_bytes()),
                               "candidate_ledger_sha256": _sha((base / "candidate-label-ledger.jsonl").read_bytes()),
                               "reviewed_question_count": len(questions),
                               "candidate_review_count": len(labels),
                               "provenance_index_entries": len(index.get("entries", [])) if isinstance(index, dict) else None}


def _source_registry(root: Path) -> dict[str, dict[str, Any]]:
    rows = _read_jsonl(root / SOURCES_PATH)
    return {row["doc_id"]: row for row in rows}


def _fact_object(parent: dict[str, Any]) -> dict[str, Any]:
    facts = parent.get("required_facts")
    singular = parent.get("required_fact")
    if facts is not None and (not isinstance(facts, list) or not facts):
        raise Remaining50Error(f"required_facts_invalid:{parent.get('id')}")
    if singular is not None and not isinstance(singular, dict):
        raise Remaining50Error(f"required_fact_invalid:{parent.get('id')}")
    if facts is not None and singular is not None and (len(facts) != 1 or facts[0] != singular):
        raise Remaining50Error(f"required_fact_plural_conflict:{parent.get('id')}")
    value = (facts or ([singular] if singular else []))
    if len(value) != 1 or not isinstance(value[0], dict):
        raise Remaining50Error(f"one_atomic_required_fact_expected:{parent.get('id')}")
    item = value[0]
    if not all(isinstance(item.get(k), str) and item[k].strip()
               for k in ("text", "source_quote")):
        raise Remaining50Error(f"fact_or_quote_missing:{parent.get('id')}")
    return item


def _manual_candidate_reason(question_id: str, candidate: dict[str, Any]) -> str:
    chunk = candidate["chunk_id"]
    reasons: dict[str, str] = {
        "unified37-b02-b-002": {
            "ND-158-2024-PART1::dieu_56::khoan_1::0599": "Quy định điều kiện đăng ký tuyến, không nêu nghĩa vụ thông báo và thời gian niêm yết khi ngừng tuyến.",
            "ND-158-2024-PART1::dieu_56::khoan_4::diem_a::0604": "Quy định nộp hồ sơ đăng ký/điều chỉnh, không nói việc ngừng khai thác tuyến hoặc phương tiện.",
            "ND-218-2026-PART1::dieu_16::khoan_3::0107": "Quy định gia hạn thời gian lưu hành phương tiện GMS, không trả lời thủ tục ngừng tuyến Việt Nam–Lào.",
            "ND-158-2024-PART1::dieu_44::khoan_7::0485": "Quy định giấy phép vận tải loại G, không nêu điều kiện thông báo/ngừng tuyến.",
        },
        "unified37-b02-b-031": {
            "ND-158-2024-PART1::dieu_44::khoan_2::0480": "Loại B dành cho vận tải hành khách không định kỳ và một lần đi-về; không hỗ trợ nội dung về giấy phép loại A.",
            "ND-158-2024-PART1::dieu_44::khoan_3::0481": "Loại C dành cho vận tải hàng hóa; không hỗ trợ phạm vi của giấy phép loại A.",
            "ND-158-2024-PART1::dieu_29::khoan_2::diem_a::0333": "Quy định thời hạn giấy phép liên vận thương mại nói chung, không xác định loại A và các đặc điểm được hỏi.",
            "ND-158-2024-PART1::dieu_56::khoan_8::diem_a::0610": "Quy định bổ sung/thay thế phương tiện trên tuyến Việt Nam–Lào, không nói giấy phép vận tải loại A.",
        },
        "unified37-b02-b-033": {
            "TT-14-2025-BXD-PART2::dieu_27::khoan_4::diem_a::0206": "Thời hạn lưu dữ liệu của Cục Đường bộ Việt Nam là nhóm dữ liệu khác và có mốc 10/03 năm, không trả lời hồ sơ khoản 1 Điều 17 TT12/2025/TT-BCA.",
            "TT-14-2025-BXD-PART2::dieu_27::khoan_3::0205": "Quy định dữ liệu bồi dưỡng kiến thức pháp luật, không phải hồ sơ kỳ sát hạch tại Điều 17.",
            "TT-12-2025-BCA-PART1::dieu_38::khoan_2::0341": "Quy định chuyển tiếp về đăng ký sát hạch lại, không nêu thời hạn lưu hồ sơ.",
            "TT-12-2025-BCA-PART1::dieu_21::khoan_3::diem_a::0175": "Quy định thủ tục đổi giấy phép lái xe, không phải thời hạn lưu hồ sơ sát hạch.",
        },
        "unified37-pilot50-049": {
            "ND-176-2024::dieu_7::khoan_3::0051": "Quy định mức hỗ trợ cung cấp tin vi phạm, không nêu hồ sơ cấp giấy phép lưu hành xe hay phụ lục biểu mẫu.",
            "TT-12-2025-BXD-PART1::dieu_14::khoan_3::diem_a::0080": "Quy định giới hạn tải trọng cụm trục ba, không nói thành phần hồ sơ hoặc đơn đề nghị.",
            "TT-19-2026-BXD-PART1::dieu_6::khoan_3::diem_a::0016": "Quy định cách nộp và xử lý hồ sơ, không xác định mẫu đơn thuộc Phụ lục I và II.",
            "TT-12-2025-BCA-PART1::dieu_21::khoan_2::diem_a::0171": "Nêu mẫu Phụ lục XII cho đổi giấy phép lái xe, không phải hồ sơ xin giấy phép lưu hành xe.",
        },
        "unified37-pilot50-050": {
            "ND-176-2024::dieu_7::khoan_3::0051": "Quy định mức hỗ trợ cung cấp tin vi phạm, không nêu hình thức trả giấy phép lưu hành xe.",
            "TT-12-2025-BXD-PART1::dieu_14::khoan_3::diem_a::0080": "Quy định giới hạn tải trọng cụm trục ba, không nêu kết quả cấp giấy phép.",
            "TT-19-2026-BXD-PART1::dieu_6::khoan_3::diem_a::0016": "Quy định cách nộp và xử lý hồ sơ, không nói kết quả được trả điện tử hay đồng thời bản giấy.",
            "TT-17-2026-BXD-PART2::dieu_8::khoan_3::0023": "Quy định trả chứng chỉ bồi dưỡng kiến thức pháp luật, không phải giấy phép lưu hành xe theo TT19/2026/TT-BXD.",
        },
    }
    reason = reasons.get(question_id, {}).get(chunk)
    if not reason:
        raise Remaining50Error(f"manual_negative_reason_missing:{question_id}:{chunk}")
    return reason


def _image_name(doc_id: str, page: int) -> str:
    return f"{doc_id}-p{page:03d}.jpg"


def build_remaining50_rows(root: Path, *, tokenizer_path: Path = TOKENIZER_PATH
                           ) -> tuple[list[dict[str, Any]], list[dict[str, Any]], dict[str, Any]]:
    root = root.resolve()
    parent_path = root / PARENT_PATH
    parent_bytes = parent_path.read_bytes()
    if _sha(parent_bytes) != PARENT_SHA256:
        raise Remaining50Error("merged100_parent_hash_mismatch")
    pointer_path = root / PREVIOUS_POINTER
    pointer = json.loads(pointer_path.read_text(encoding="utf-8"))
    if pointer.get("revision") != PREVIOUS_REVISION or pointer.get("counts", {}).get("train_admitted") != 50:
        raise Remaining50Error("expected_current_r5_with_50_admitted")
    for rel, expected, name in ((CROSSWALK_PATH, CROSSWALK_SHA256, "crosswalk"),
                                (UNIT_PATH, UNIT_SHA256, "unit_ledger")):
        if _sha((root / rel).read_bytes()) != expected:
            raise Remaining50Error(f"pinned_{name}_hash_mismatch")
    if _sha(tokenizer_path.read_bytes()) != TOKENIZER_SHA256:
        raise Remaining50Error("tokenizer_hash_mismatch")

    old_questions, old_labels, old_receipt = _verify_old_batch(root)
    parent_rows = _read_jsonl(parent_path)
    prior_train = _read_jsonl(root / pointer["train_dataset_path"])
    already = {row["id"] for row in prior_train}
    selected = select_remaining50_ids(parent_rows, already)
    if len(set(selected) & set(old_questions)) < 45:
        raise Remaining50Error("prior_exact_overlap_below_expected_45")
    parent_by_id = {row["id"]: row for row in parent_rows}
    crosswalk = {row["question_id"]: row for row in _read_jsonl(root / CROSSWALK_PATH)}
    manual = {row["question_id"]: row for row in _read_jsonl(root / MANUAL_CROSSWALK_PATH)}
    unit_rows = _read_jsonl(root / UNIT_PATH)
    units = {row["stable_unit_id"]: row for row in unit_rows}
    source_registry = _source_registry(root)
    tokenizer = Tokenizer.from_file(str(tokenizer_path))
    image_dir = root / IMAGE_DIR
    images = {p.name: _sha(p.read_bytes()) for p in image_dir.glob("*.jpg")}

    reviewed: list[dict[str, Any]] = []
    blocked: list[dict[str, Any]] = []
    unit_receipts: list[dict[str, Any]] = []
    candidate_receipts: list[dict[str, Any]] = []
    used_old = 0
    manually_rejudged = 0
    pages_reviewed: set[str] = set()

    for question_id in selected:
        parent = parent_by_id[question_id]
        parent_hash = _canonical_hash(parent)
        fact = _fact_object(parent)
        quote = fact["source_quote"]
        source_candidate = next((c for c in parent.get("candidates", []) if c.get("label") == "positive"), None)
        if not isinstance(source_candidate, dict):
            raise Remaining50Error(f"positive_candidate_missing:{question_id}")
        source_doc = source_candidate.get("doc_id")
        source = source_registry.get(source_doc)
        if not isinstance(source, dict):
            raise Remaining50Error(f"source_registry_entry_missing:{question_id}:{source_doc}")
        md_path = root / Path(source["original_markdown_path"])
        pdf_binding = next((x for x in source.get("pdf_bindings", [])
                            if x.get("page_coordinate_system") == "physical_pdf_part_local"), None)
        if not isinstance(pdf_binding, dict):
            raise Remaining50Error(f"physical_pdf_binding_missing:{question_id}")
        pdf_path = Path(pdf_binding["original_path"])
        md_bytes, pdf_bytes = md_path.read_bytes(), pdf_path.read_bytes()
        md_hash, pdf_hash = _sha(md_bytes), _sha(pdf_bytes)
        if md_hash != source.get("markdown_sha256") or pdf_hash != pdf_binding.get("sha256"):
            raise Remaining50Error(f"pinned_source_hash_mismatch:{question_id}")
        md_text = md_bytes.decode("utf-8-sig")
        if _norm(quote) not in _norm(md_text):
            raise Remaining50Error(f"source_quote_not_in_pinned_markdown:{question_id}")
        pages = sorted({int(c.get("page_start")) for c in parent.get("candidates", [])
                        if c.get("label") == "positive" and isinstance(c.get("page_start"), int)} |
                       {int(c.get("page_end")) for c in parent.get("candidates", [])
                        if c.get("label") == "positive" and isinstance(c.get("page_end"), int)})
        if not pages:
            raise Remaining50Error(f"positive_physical_page_missing:{question_id}")
        for page in pages:
            if not re.search(rf"<!--\s*tc_page:\s*{page}(?:\s|-->)", md_text, re.I):
                raise Remaining50Error(f"source_page_marker_missing:{question_id}:{page}")
            name = _image_name(source_doc, page)
            if name not in images:
                raise Remaining50Error(f"pdf_page_image_missing:{question_id}:{name}")
            pages_reviewed.add(f"{source_doc}:{page}")

        mapping = crosswalk.get(question_id)
        manual_row = manual.get(question_id)
        if not isinstance(mapping, dict) or not isinstance(manual_row, dict):
            raise Remaining50Error(f"bounded_unit_crosswalk_row_missing:{question_id}")
        if question_id in BLOCKED_IDS:
            if question_id == "unified37-b02-b-006":
                if mapping.get("selected_chunk_unit_ids") not in (None, []):
                    raise Remaining50Error("nd67_unit_gap_disposition_changed")
                reason = "bounded_unit_gap_unresolved"
            else:
                if mapping.get("unit_crosswalk_disposition") != "BLOCKED_STRUCTURAL_FAMILY_MISMATCH_APPENDIX_I_NOTE":
                    raise Remaining50Error("nd156_appendix_family_block_disposition_changed")
                reason = "appendix_family_mapping_and_split_witness_missing"
            blocked.append({
                "id": question_id, "parent_question_sha256": parent_hash,
                "assessment_status": "source_reviewed_blocked",
                "source_valid": True, "gate_valid": False, "train_admitted": False,
                "disposition": "BLOCKED",
                "gate_results": {"source": True, "unit": False, "labels": False,
                                  "pair384": False, "split_witness": False,
                                  "protected_scope": False, "controller_admission": False},
                "blockers": [reason],
                "source_review": {
                    "reviewer": REVIEWER, "source_markdown_sha256": md_hash,
                    "source_pdf_sha256": pdf_hash, "physical_pages": pages,
                    "page_images": [{"path": f"{IMAGE_DIR}/{_image_name(source_doc,p)}",
                                     "sha256": images[_image_name(source_doc,p)]} for p in pages],
                    "source_quote_sha256": _sha(quote.encode("utf-8")),
                    "source_quote_verified_in_markdown": True,
                    "source_quote_visually_checked_against_pdf": True,
                    "scope": "Cited pages only; no whole-edition or current-law certification.",
                },
                "provider_calls": 0,
            })
            continue

        if mapping.get("global_train_admitted") is not False:
            raise Remaining50Error(f"crosswalk_global_train_admission_not_false:{question_id}")
        if mapping.get("unit_crosswalk_disposition") not in {
            "ROOT_REVIEWED_BOUNDED_UNIT_MAPPING_FULL_SCOPE",
            "ROOT_REVIEWED_BOUNDED_UNIT_MAPPING_SCOPED_PARTIAL",
        }:
            raise Remaining50Error(f"bounded_unit_disposition_not_approved:{question_id}")
        listed_unit_ids = mapping.get("selected_chunk_unit_ids") or []
        if not listed_unit_ids:
            raise Remaining50Error(f"mapped_unit_ids_missing:{question_id}")
        manual_units = {x.get("stable_unit_id"): x for x in manual_row.get("mapped_units", [])
                        if isinstance(x, dict) and x.get("stable_unit_id")}
        for uid in listed_unit_ids:
            u = units.get(uid)
            if (not isinstance(u, dict) or u.get("body_sha256_verified") is not True
                    or u.get("canonical_family") != source_candidate.get("canonical_family")):
                raise Remaining50Error(f"bounded_unit_unverified:{question_id}:{uid}")
        mapped = [x.get("stable_unit_id") for x in manual_row.get("mapped_units", [])
                  if isinstance(x, dict) and x.get("stable_unit_id")]
        if not mapped or not set(mapped).issubset(set(listed_unit_ids)):
            raise Remaining50Error(f"manual_unit_ids_not_in_crosswalk:{question_id}")
        for uid in mapped:
            u = units[uid]
            review_unit = manual_units.get(uid)
            unit_quote = (review_unit.get("unit_quote") or review_unit.get("quote")
                          or u.get("quote")) if isinstance(review_unit, dict) else None
            direct_recheck = (review_unit.get("source_quote_directly_rechecked") is True
                              or (manual_row.get("source_evidence", {}).get("source_quote_verified") is True
                                  and manual_row.get("source_evidence", {}).get("positive_quote_visible") is True))
            if (u.get("canonical_family") != source_candidate.get("canonical_family")
                    or not isinstance(unit_quote, str) or not unit_quote.strip()
                    or _norm(unit_quote) not in _norm(str(u.get("text", "")))
                    or _norm(unit_quote) not in _norm(str(source_candidate.get("passage", "")))
                    or not any(x.get("chunk_id") == source_candidate.get("chunk_id")
                               for x in u.get("source_records", []) if isinstance(x, dict))
                    or not direct_recheck):
                raise Remaining50Error(f"bounded_unit_quote_or_chunk_mismatch:{question_id}:{uid}")
        reviewed_unit_ids = set(mapped)
        if (not mapped or not reviewed_unit_ids.issubset(set(listed_unit_ids))
                or manual_row.get("fact") != fact.get("text")
                or manual_row.get("source_evidence", {}).get("source_quote_verified") is False
                or manual_row.get("source_evidence", {}).get("positive_quote_visible") is False):
            raise Remaining50Error(f"manual_unit_review_does_not_support_question:{question_id}")
        if _sha(quote.encode("utf-8")) != manual_row.get("source_quote_sha256"):
            raise Remaining50Error(f"manual_crosswalk_quote_hash_mismatch:{question_id}")

        old = old_questions.get(question_id)
        exact_old = (question_id not in MANUAL_REJUDGE_IDS and isinstance(old, dict)
                     and old.get("query") == parent.get("query")
                     and old.get("required_facts") == parent.get("required_facts"))
        if exact_old:
            candidate_rows = old.get("candidates", [])
            if len(candidate_rows) != len(parent.get("candidates", [])):
                raise Remaining50Error(f"prior_candidate_count_mismatch:{question_id}")
            current = {c["chunk_id"]: c for c in parent.get("candidates", [])}
            for c in candidate_rows:
                parent_candidate = current.get(c.get("chunk_id"))
                if (not isinstance(parent_candidate, dict)
                        or _sha(str(parent_candidate.get("passage", "")).encode()) !=
                           _sha(str(c.get("passage", "")).encode())):
                    raise Remaining50Error(f"prior_candidate_passage_mismatch:{question_id}:{c.get('chunk_id')}")
                if c.get("label") == "negative":
                    ledger = old_labels.get((question_id, c.get("chunk_id")))
                    if not isinstance(ledger, dict):
                        raise Remaining50Error(f"exact_negative_raw_review_missing:{question_id}:{c.get('chunk_id')}")
                    raw = ledger.get("raw_review", {})
                    if (raw.get("passage_sha256") != _sha(str(c.get("passage", "")).encode())
                            or raw.get("verdict") != "none"
                            or raw.get("supported_fact_indices") != []
                            or ledger.get("query") != parent.get("query")
                            or ledger.get("required_facts") != parent.get("required_facts")):
                        raise Remaining50Error(f"exact_negative_raw_review_not_zero_fact:{question_id}:{c.get('chunk_id')}")
            used_old += 1
        else:
            candidate_rows = parent.get("candidates", [])
            if question_id not in MANUAL_REJUDGE_IDS:
                raise Remaining50Error(f"unexpected_unreviewed_candidate_packet:{question_id}")
            manually_rejudged += 1

        positive_source_candidate = next(c for c in candidate_rows if c.get("label") == "positive")
        runtime_quote = _quote_in_passage(quote, str(positive_source_candidate.get("passage", "")))

        row = copy.deepcopy(parent)
        row["revision"] = REVIEW_REVISION
        row["parent_question_sha256"] = parent_hash
        row["required_facts"] = [{
            "text": fact["text"], "quote": runtime_quote,
            "source_quote": quote,
            "source_quote_sha256": _sha(quote.encode("utf-8")),
            "bounded_unit_ids": mapped,
            "bounded_unit_scope": "Question-scoped support checked against immutable existing Silver units; no whole-unit coverage or current-law claim.",
            "canonical_family": source_candidate["canonical_family"],
            "source_markdown_path": source["original_markdown_path"],
            "source_markdown_sha256": md_hash,
            "source_image_verification": {
                "verified": True, "method": "VISUAL_PDF_PAGE_IMAGE_REVIEW_NO_OCR",
                "physical_pages": pages,
                "images": [{"path": f"{IMAGE_DIR}/{_image_name(source_doc,p)}",
                            "sha256": images[_image_name(source_doc,p)]} for p in pages],
                "pdf_path": str(pdf_path), "pdf_sha256": pdf_hash,
                "reviewer": REVIEWER,
            },
        }]
        row["fact_revision_sha256"] = fact_revision(row["required_facts"])
        row["candidate_verdicts_invalidated"] = True
        row["reviewer"] = REVIEWER
        row["review_provenance"] = (
            "Exact prior packet/candidate labels were reused only after raw review, query, fact, passage and manifest hash checks; "
            "revised/new candidate packets were manually rejudged by Codex against their complete current passages. "
            "Source page images were visually checked; provider calls 0."
        )
        row["source_validity_scope"] = "Only cited PDF pages were checked; this does not certify a complete OCR edition or current legal validity."
        row["provider_calls"] = 0

        relabelled = []
        by_id = {c["chunk_id"]: c for c in candidate_rows}
        parent_candidates = parent.get("candidates", [])
        if {c["chunk_id"] for c in candidate_rows} != {c["chunk_id"] for c in parent_candidates}:
            raise Remaining50Error(f"candidate_set_changed:{question_id}")
        for old_c in candidate_rows:
            candidate = copy.deepcopy(old_c)
            if exact_old:
                label = candidate.get("label")
                if label not in {"positive", "negative"}:
                    raise Remaining50Error(f"exact_prior_label_not_exportable:{question_id}:{candidate['chunk_id']}")
                raw_entry = old_labels.get((question_id, candidate["chunk_id"])) if label == "negative" else None
                reason = (raw_entry.get("raw_review", {}).get("reason") if raw_entry else None)
            else:
                label = "positive" if candidate.get("chunk_id") == source_candidate["chunk_id"] else "negative"
                reason = None if label == "positive" else _manual_candidate_reason(question_id, candidate)
            supported = [0] if label == "positive" else []
            split_rows = json.loads((root / SPLIT_PATH).read_text(encoding="utf-8"))
            split = next((x for x in split_rows if x.get("chunk_id") == candidate.get("chunk_id")), None)
            if not isinstance(split, dict):
                raise Remaining50Error(f"exact_split_row_missing:{question_id}:{candidate.get('chunk_id')}")
            if (split.get("canonical_family") != candidate.get("canonical_family")
                    or split.get("split") != "train" or split.get("train_admitted") is not True):
                raise Remaining50Error(f"candidate_exact_train_witness_invalid:{question_id}:{candidate.get('chunk_id')}")
            candidate.update({
                "label": label, "verified": True, "uncertain": False,
                "supported_fact_indexes": supported, "supported_fact_indices": supported,
                "reason": reason,
                "reviewer": REVIEWER,
                "review_provenance": ("Exact candidate verdict and raw zero-fact review hash verified from immutable next50-v2 packet."
                                      if exact_old else "Fresh Codex review against the revised/current query, required fact and complete passage; provider calls 0."),
                "prior_review_sha256": (old_labels[(question_id, candidate["chunk_id"])]["review_file_sha256"]
                                        if exact_old and label == "negative" else None),
                "fact_revision_sha256": row["fact_revision_sha256"],
                "source_group_id": split.get("source_group_id"),
                "source_revision_sha256": split.get("selected37_markdown_sha256") or md_hash,
                "passage_sha256": _sha(str(candidate.get("passage", "")).encode("utf-8")),
                "source_passage_sha256": _sha(str(candidate.get("source_passage") or candidate.get("passage", "")).encode("utf-8")),
            })
            quote_list = [runtime_quote] if label == "positive" else []
            audit = audit_pair(tokenizer, row["query"], candidate["passage"], quote_list, max_length=384)
            if (audit["encoded_pair_tokens"] > 384 or audit["passage_visible_char_end"] < len(candidate["passage"])
                    or (label == "positive" and not audit["all_evidence_visible"])):
                raise Remaining50Error(f"pair384_or_quote_visibility_failed:{question_id}:{candidate['chunk_id']}")
            candidate["merge_runtime_pair384"] = {
                "tokens": audit["encoded_pair_tokens"], "max_length": 384,
                "tokenizer_sha256": TOKENIZER_SHA256, "entire_passage_visible": True,
                "quote_checks": audit["quote_checks"],
            }
            candidate["runtime_pair384"] = candidate["merge_runtime_pair384"]
            relabelled.append(candidate)

        counts = validate_candidate_labels([{
            "label": c["label"], "supported_fact_indices": c["supported_fact_indices"],
            "passage": c["passage"], "reason": c.get("reason"),
            "verified": c["verified"], "uncertain": c["uncertain"],
        } for c in relabelled], fact_count=1)
        if counts.get("positive") != 1 or counts.get("negative", 0) < 2:
            raise Remaining50Error(f"candidate_labels_not_trainable:{question_id}:{counts}")
        unique_negatives = {" ".join(unicodedata.normalize("NFC", c["passage"]).casefold().split())
                            for c in relabelled if c["label"] == "negative"}
        if len(unique_negatives) < 2:
            raise Remaining50Error(f"fewer_than_two_unique_negative_passages:{question_id}")
        row["candidates"] = relabelled
        row["label_counts"] = counts
        positive_audit = next(c["merge_runtime_pair384"] for c in relabelled if c["label"] == "positive")
        row["pair384_audit"] = {
            "passed": True, "query_passage_tokens": positive_audit["tokens"],
            "max_length": 384, "pair_mode": "query_passage",
            "tokenizer_sha256": TOKENIZER_SHA256,
            "quote_checks": positive_audit["quote_checks"],
        }
        row["source_valid"] = True
        row["gate_results"] = {"source": True, "unit": True, "labels": True,
                               "pair384": True, "split_witness": False,
                               "protected_scope": False, "controller_admission": False}
        row["gate_valid"] = False
        row["train_admitted"] = False
        row["disposition"] = "BLOCKED"
        row["assessment_status"] = "source_and_semantic_gates_verified"
        row["blockers"] = ["pending_exact_split_and_protected_scope_review"]

        for f in row["required_facts"]:
            f["source_image_verification"]["image_hashes"] = [x["sha256"] for x in f["source_image_verification"].pop("images")]
            # Preserve explicit image path/hash pairs in a separate stable field.
            f["source_image_verification"]["image_records"] = [
                {"path": f"{IMAGE_DIR}/{_image_name(source_doc,p)}", "sha256": images[_image_name(source_doc,p)]}
                for p in pages]
        unit_receipts.append({
            "schema": "question-controller-r6-bounded-unit-review-v1",
            "question_id": question_id, "parent_question_sha256": parent_hash,
            "query_sha256": _sha(row["query"].encode("utf-8")),
            "fact_revision_sha256": row["fact_revision_sha256"],
            "source_quote_sha256": _sha(quote.encode("utf-8")),
            "parent_crosswalk_row_sha256": _canonical_hash(mapping),
            "parent_manual_review_row_sha256": _canonical_hash(manual_row),
            "unit_ids": mapped, "unit_hashes": {uid: _canonical_hash(units[uid]) for uid in mapped},
            "source_markdown_sha256": md_hash, "source_pdf_sha256": pdf_hash,
            "decision": "REVIEWED_EXISTING_UNITS_SUPPORT_CURRENT_FACT_SCOPE",
            "reviewer": REVIEWER, "provider_calls": 0, "silver_ledger_mutated": False,
        })
        candidate_receipts.append({
            "question_id": question_id, "parent_question_sha256": parent_hash,
            "query_sha256": _sha(row["query"].encode("utf-8")),
            "fact_revision_sha256": row["fact_revision_sha256"],
            "candidate_count": len(relabelled), "label_counts": counts,
            "unique_negative_passages": len(unique_negatives),
            "manual_rejudge": not exact_old,
            "source_reviewed_candidate_ids": [c["chunk_id"] for c in relabelled],
            "reviewer": REVIEWER, "provider_calls": 0,
        })
        row["gate_results"]["unit"] = True
        row["gate_results"]["labels"] = True
        row["gate_results"]["pair384"] = True
        row["assessment_status"] = "source_semantic_and_pair_gates_verified"
        reviewed.append(row)

    if parent_path.read_bytes() != parent_bytes:
        raise Remaining50Error("immutable_parent_questions_changed_during_review")
    receipt = {
        "schema": "question-controller-remaining50-review-v1",
        "revision": REVIEW_REVISION, "selected_question_ids": selected,
        "selected_question_count": len(selected), "train_eligible_pre_admission_count": len(reviewed),
        "source_reviewed_blocked_count": len(blocked), "blocked_ids": sorted(BLOCKED_IDS),
        "prior_exact_packet_question_count_reused": used_old,
        "freshly_rejudged_question_count": manually_rejudged,
        "source_pages_visually_reviewed": sorted(pages_reviewed),
        "source_page_image_sha256": dict(sorted(images.items())),
        "unit_reviews": unit_receipts, "candidate_reviews": candidate_receipts,
        "prior_next50_provenance": old_receipt,
        "provider_calls": 0, "reviewer": REVIEWER,
        "gold_test_text_opened": False, "silver_ledger_mutated": False,
        "ocr_rerun": False,
        "limitations": ["Only cited physical PDF page images were visually inspected.",
                        "This does not certify complete OCR editions or current legal validity.",
                        "Source-supported Silver judgments are not Gold/heldout and are not model training results."],
    }
    return reviewed, blocked, receipt
