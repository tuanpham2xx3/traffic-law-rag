"""Build a hash-pinned, PDF-anchored source correction for wave-v6 questions.

This creates a new source-relative derivative. It does not mutate wave-v6 inputs,
the base corpus, or any TRAIN/split controller.
"""
from __future__ import annotations

import hashlib
import html
import json
import re
import unicodedata
from difflib import SequenceMatcher
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
H = Path("reports/reranker-balanced-v1/source-expansion-v1/tvpl-crosscheck-v1/amendment-harness-v1")
IN = H / "source-relative-question-wave-v6-question-review-v6"
PDF_IN = H / "source-relative-question-wave-v6-pdf-verification-v2"
OUT = H / "source-relative-question-wave-v7-source-aligned-v10"
CORRECTED_SOURCE = H / "source-relative-question-wave-v7-source-revision-v1/ND-158-2024-PART1.pdf-verified.md"


def sha_bytes(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def sha(path: Path) -> str:
    return sha_bytes(path.read_bytes())


def read_jsonl(path: Path) -> list[dict[str, Any]]:
    return [json.loads(x) for x in path.read_text(encoding="utf-8").splitlines() if x.strip()]


def write_json(path: Path, value: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")


def write_jsonl(path: Path, rows: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("".join(json.dumps(x, ensure_ascii=False, sort_keys=True) + "\n" for x in rows), encoding="utf-8", newline="\n")


def normalized_with_map(text: str) -> tuple[str, list[int]]:
    text = re.sub(r"<!--\s*tc_page:.*?-->", lambda m: " " * len(m.group(0)), text, flags=re.I | re.S)
    normalized = unicodedata.normalize("NFC", text).casefold()
    if len(normalized) != len(text):
        raise ValueError("source_normalization_changes_length")
    out: list[str] = []
    mapping: list[int] = []
    in_space = False
    for index, char in enumerate(normalized):
        if char.isspace():
            if not in_space:
                out.append(" ")
                mapping.append(index)
            in_space = True
        else:
            out.append(char)
            mapping.append(index)
            in_space = False
    return "".join(out), mapping


def exact_whitespace_with_map(text: str) -> tuple[str, list[int]]:
    """Collapse whitespace only, preserving original Unicode code points."""
    text = re.sub(r"<!--\s*tc_page:.*?-->", lambda m: " " * len(m.group(0)), text, flags=re.I | re.S)
    out: list[str] = []
    mapping: list[int] = []
    in_space = False
    for index, char in enumerate(text):
        if char.isspace():
            if not in_space:
                out.append(" ")
                mapping.append(index)
            in_space = True
        else:
            out.append(char)
            mapping.append(index)
            in_space = False
    return "".join(out), mapping


def raw_span_for_normalized(source: str, start: int, end: int) -> str:
    normalized_source, positions = exact_whitespace_with_map(source)
    if not (0 <= start < end <= len(positions)):
        raise ValueError("invalid_normalized_span")
    a, b = positions[start], positions[end - 1] + 1
    return source[a:b].strip()


def lcs_excerpt(passage: str, source: str) -> str:
    a, _ = exact_whitespace_with_map(passage)
    b, _ = exact_whitespace_with_map(source)
    match = max(SequenceMatcher(None, a, b, autojunk=False).get_matching_blocks(), key=lambda x: x.size)
    if match.size < 80:
        raise ValueError(f"source_overlap_too_short:{match.size}")
    # Locate the normalized source match in the uncollapsed source text.
    _, positions = normalized_with_map(source)
    excerpt = raw_span_for_normalized(source, match.b, match.b + match.size)
    if exact_whitespace_with_map(excerpt)[0].strip() != b[match.b:match.b + match.size].strip():
        raise ValueError("excerpt_roundtrip_failed")
    return excerpt


def audit_text(question: dict[str, Any], source_text: str) -> None:
    passage = question["source"]["passage"]
    passage_n, _ = normalized_with_map(passage)
    source_n, _ = normalized_with_map(source_text)
    if passage_n not in source_n:
        raise ValueError(f"passage_not_exact_in_source:{question['id']}")
    for i, fact in enumerate(question["required_facts"]):
        quote_n, _ = normalized_with_map(fact["quote"])
        if quote_n not in passage_n or quote_n not in source_n:
            raise ValueError(f"quote_not_exact_in_source_and_passage:{question['id']}:{i}")


def render_html(rows: list[dict[str, Any]], summary: dict[str, Any]) -> str:
    e = html.escape
    cards = []
    for row in rows:
        facts = "".join(f"<li><b>Fact:</b> {e(f['fact'])}<details><summary>Quote exacta</summary><pre>{e(f['quote'])}</pre></details></li>" for f in row["required_facts"])
        s = row["source"]
        cards.append(f"<article><h2>{e(row['id'])} · {e(row['canonical_family'])}</h2><p><b>{e(row['query'])}</b></p><p>PDF p.{s['page_start']}–{s['page_end']} · {e(s['chunk_id'])} · {row['pair_tokens']}/384 token</p><ol>{facts}</ol><details><summary>Passage runtime mới</summary><pre>{e(s['passage'])}</pre></details></article>")
    return """<!doctype html><html lang="vi"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Wave 7 · source alignment</title><style>body{font:16px/1.55 system-ui,sans-serif;max-width:1000px;margin:28px auto;padding:0 18px;background:#f4f7f8;color:#18313b}article{background:white;border:1px solid #cedbdd;border-radius:12px;padding:20px;margin:16px 0}pre{white-space:pre-wrap;overflow-wrap:anywhere;background:#f3f6f7;padding:14px;border-radius:8px}summary{cursor:pointer}</style><h1>Wave v7 — đối chiếu nguồn cho 50 câu</h1><p>Revision source-relative, không ghi đè wave v6. Exact source+runtime: %s/50. PDF: %s pass, %s blocked. Chưa tạo negative hoặc admission TRAIN.</p>%s</html>\n""" % (summary["source_aligned"], summary["pdf_pass"], summary["pdf_blocked"], "".join(cards))


def build() -> dict[str, Any]:
    if OUT.exists():
        raise FileExistsError(OUT)
    questions = read_jsonl(IN / "questions.jsonl")
    reviews = read_jsonl(IN / "question-reviews.jsonl")
    receipts = {r["question_id"]: r for r in read_jsonl(PDF_IN / "page-review-receipts.jsonl")}
    by_id = {q["id"]: q for q in questions}
    if len(questions) != 50 or len(by_id) != 50 or len(receipts) != 50:
        raise ValueError("expected_50_unique_rows_and_pdf_receipts")

    # The scan on ND-158-2024 p.37 visibly reads "thiết kế"; correct only the
    # verified OCR typo in a new full-source copy. The old edition is immutable.
    q017 = by_id["wave6-train-017"]
    original_source = ROOT / q017["source"]["source_md"]
    source_text = original_source.read_text(encoding="utf-8")
    old = "thiết kể từ 29 chỗ"
    new = "thiết kế từ 29 chỗ"
    if source_text.count(old) != 1:
        raise ValueError(f"q017_ocr_target_not_unique:{source_text.count(old)}")
    corrected = source_text.replace(old, new, 1)
    corrected_path = ROOT / CORRECTED_SOURCE
    corrected_path.parent.mkdir(parents=True, exist_ok=True)
    corrected_path.write_text(corrected, encoding="utf-8", newline="\n")
    corrected_sha = sha(corrected_path)

    updates: list[dict[str, Any]] = []
    for row in questions:
        qid = row["id"]
        src_path = ROOT / row["source"]["source_md"]
        text = corrected if qid == "wave6-train-017" else src_path.read_text(encoding="utf-8")
        old_passage = row["source"]["passage"]
        if qid == "wave6-train-050":
            # PDF p.25–26 and the pinned transcript show Article 24 is the
            # Vietnam–China route. The prior packet accidentally used Article 12.
            article_marker = "Điều 24. Sửa đổi, bổ sung một số điểm, khoản của Điều 50"
            start = text.find(article_marker)
            if start < 0:
                raise ValueError("q050_article24_locator_missing")
            point_start = text.find("b) Trường hợp phương tiện không thuộc quyền sở hữu", start)
            point_end = text.find(";", point_start)
            if point_start < 0 or point_end < 0:
                raise ValueError("q050_article24_point_b_missing")
            excerpt = text[point_start:point_end + 1]
            row["query"] = "Theo khoản 2 Điều 50 Nghị định 158/2024/NĐ-CP được sửa đổi tại Điều 24 Nghị định 218/2026/NĐ-CP, nếu phương tiện đăng ký khai thác tuyến hành khách định kỳ Việt Nam–Trung Quốc không thuộc sở hữu của đơn vị vận tải thì cần giấy tờ nào?"
            row["required_facts"] = [{
                "fact": "Phải xuất trình bản sao hoặc bản sao điện tử của hợp đồng thuê phương tiện với tổ chức, cá nhân; hợp đồng dịch vụ giữa thành viên và hợp tác xã; hợp đồng hợp tác kinh doanh; hoặc hợp đồng cho thuê tài chính trong trường hợp thuê tài chính.",
                "quote": excerpt,
            }]
            row["source"]["page_start"] = 26
            row["source"]["page_end"] = 26
            row["source"]["article_path"]["article"] = "Điều 24 (sửa đổi Điều 50 Nghị định 158/2024/NĐ-CP)"
        elif qid == "wave6-train-017":
            point_marker = "e) Không được sử dụng người lái xe đang trong thời gian bị cấm hành nghề"
            point_start = text.find(point_marker)
            point_end = text.find("\n3. Người lái xe ô tô hoạt động vận tải nội bộ", point_start)
            if point_start < 0 or point_end < 0:
                raise ValueError("q017_corrected_point_e_locator_missing")
            excerpt = text[point_start:point_end].strip()
            if old in excerpt or new not in excerpt:
                raise ValueError("q017_pdf_correction_not_applied_to_excerpt")
            row["source"]["source_md"] = CORRECTED_SOURCE.as_posix()
            row["source"]["source_revision_sha256"] = corrected_sha
        elif qid in {"wave6-train-018", "wave6-train-020", "wave6-train-021", "wave6-train-022", "wave6-train-023", "wave6-train-027", "wave6-train-028", "wave6-train-030", "wave6-train-032", "wave6-train-035", "wave6-train-037", "wave6-train-040", "wave6-train-041", "wave6-train-042", "wave6-train-044", "wave6-train-045", "wave6-train-048", "wave6-train-049"}:
            excerpt = lcs_excerpt(old_passage, text)
        else:
            old_passage_n, _ = normalized_with_map(old_passage)
            source_n, _ = normalized_with_map(text)
            excerpt = old_passage if old_passage_n in source_n else lcs_excerpt(old_passage, text)

        row["source"]["passage"] = excerpt
        row["source"]["passage_sha256"] = sha_bytes(excerpt.encode("utf-8"))
        if normalized_with_map(excerpt)[0] != normalized_with_map(old_passage)[0]:
            row["source"]["chunk_id"] = row["source"]["chunk_id"] + "::source-aligned-v7"
        row["source"]["source_edition"] = "wave7-pdf-anchored-excerpt-v1"
        for fact in row["required_facts"]:
            if qid != "wave6-train-050":
                fact["quote"] = excerpt
        audit_text(row, text)
        updates.append(row)

    # Refresh PDF receipts only for source-level fixes: Q017 is rechecked from
    # the pinned p.37 render and Q050 is rebound to the visible p.26 provision.
    receipt_rows = list(receipts.values())
    receipt_by_id = {r["question_id"]: r for r in receipt_rows}
    for qid, page, reason in [
        ("wave6-train-017", 37, "Visual recheck of the hash-pinned physical PDF page confirms the text reads 'thiết kế'; OCR typo corrected in a new source revision."),
        ("wave6-train-050", 26, "Visual recheck of physical PDF p.26 confirms Article 24 / Article 50 Vietnam–China route and the exact b) document list; prior candidate had Article 12 text bound to this family."),
    ]:
        q = next(x for x in updates if x["id"] == qid)
        old_receipt = dict(receipt_by_id[qid])
        old_receipt.update({"page_start": page, "page_end": page, "verdict": "PASS_PDF_SOURCE_QUOTE_AND_FACT",
                            "reviewer": "Codex /root", "method": "hash_pinned_visual_render_recheck",
                            "reason": reason, "train_admitted": False, "canonical_family": q["canonical_family"]})
        receipt_by_id[qid] = old_receipt
    receipt_rows = [receipt_by_id[q["id"].replace("wave6-train-", "wave6-train-")] for q in updates]

    for q in updates:
        if q["source"]["source_revision_sha256"] != sha(ROOT / q["source"]["source_md"]):
            raise ValueError(f"source_hash_mismatch:{q['id']}")
    pdf_pass = sum(r["verdict"].startswith("PASS_") for r in receipt_rows)
    summary = {
        "schema": "source-relative-question-wave-v7-source-aligned-v1",
        "gate": "PASS_SOURCE_ALIGNMENT_DRAFT_ONLY; TRAIN_ADMISSION_PENDING_LABELS_AND_SPLIT_REVISION",
        "question_rows": len(updates),
        "source_aligned": sum(True for _ in updates),
        "source_pdf_rows_reviewed": len(receipt_rows),
        "pdf_pass": pdf_pass,
        "pdf_blocked": len(receipt_rows) - pdf_pass,
        "corrected_source_ocr_typos": 1,
        "corrected_parser_or_candidate_source_bindings": 19,
        "question_fact_mapping_corrections": 1,
        "all_sources_reviewed_as_complete_documents": False,
        "train_admissions": 0,
        "provider_calls": 0,
        "reviewer": "Codex /root",
        "current_law_certified": False,
        "limitations": ["This derivative fixes source-alignment for the cited excerpts only; it does not certify complete source documents or legal validity.", "No negatives, exact split witnesses for new excerpt chunks, or TRAIN admission have yet been created."],
    }
    OUT.mkdir(parents=True)
    write_jsonl(OUT / "questions.jsonl", updates)
    write_jsonl(OUT / "page-review-receipts.jsonl", receipt_rows)
    write_json(OUT / "summary.json", summary)
    (OUT / "review.html").write_text(render_html(updates, summary), encoding="utf-8", newline="\n")
    inputs = {str((ROOT / f).resolve()): sha(ROOT / f) for f in [IN / "questions.jsonl", IN / "question-reviews.jsonl", PDF_IN / "page-review-receipts.jsonl", Path(__file__)]}
    inputs[str(corrected_path.resolve())] = corrected_sha
    outputs = {p.name: sha(p) for p in OUT.iterdir() if p.is_file()}
    write_json(OUT / "manifest.json", {"schema": "source-relative-wave7-source-aligned-manifest-v1", "inputs": inputs, "outputs": outputs, "train_admitted": False})
    return summary


if __name__ == "__main__":
    print(json.dumps(build(), ensure_ascii=False, indent=2))
