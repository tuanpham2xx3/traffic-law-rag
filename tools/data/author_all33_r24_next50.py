"""Build a new source-bound 50-question draft and audit without TRAIN admission."""
from __future__ import annotations

import html
import json
from collections import Counter
from pathlib import Path

from tokenizers import Tokenizer

from tools.data.all33_answer_units import ROOT, load_jsonl, normalized, sha_bytes, write_stage
from tools.data.all33_wave_authoring_preflight import check_authoring_preflight

BASE = ROOT / "reports/all33-coverage-v2-r24-semantic-closed"
SPECS = ROOT / "data/authoring/all33-r24-next50-v1.json"
OUT = ROOT / "reports/all33-r24-next50-question-draft-v1"
TOKENIZER = ROOT / "reports/train332-colab-v2/tokenizer/tokenizer.json"
SOURCE_ROOT = ROOT / "data/laws/unified37/v1"


def main() -> None:
    preflight = check_authoring_preflight(reports_root=BASE, requested_count=50)
    if not preflight["passed"]:
        raise ValueError(preflight)
    specs = json.loads(SPECS.read_text(encoding="utf-8"))
    if len(specs) != 50 or [row["slot"] for row in specs] != list(range(1, 51)):
        raise ValueError("expected_exactly_first_fifty_slots")
    units = {row["unit_id"]: row for row in load_jsonl(BASE / "02-answer-units/answer-units.jsonl")}
    slots = load_jsonl(BASE / "05-allocation/question-slots.jsonl")[:50]
    tokenizer = Tokenizer.from_file(str(TOKENIZER))
    tokenizer.no_truncation()
    tokenizer.no_padding()
    questions, checks = [], []
    source_pins = set()
    for spec, slot in zip(specs, slots):
        unit = units[slot["unit_id"]]
        source_path = SOURCE_ROOT / unit["source_md"]
        data = source_path.read_bytes()
        text = data.decode("utf-8-sig")
        raw = text[unit["char_start"]:unit["char_end"]]
        if sha_bytes(data) != slot["source_sha256"] or raw != unit["raw_quote"]:
            raise ValueError("source_binding_changed:" + slot["slot_id"])
        if sha_bytes(raw.encode("utf-8")) != unit["quote_sha256"] or normalized(raw) != unit["quote"]:
            raise ValueError("source_quote_changed:" + slot["slot_id"])
        evidence_quote = spec.get("evidence_quote", unit["quote"])
        if evidence_quote not in unit["quote"]:
            raise ValueError("evidence_not_exact_substring:" + slot["slot_id"])
        context = " ".join(dict.fromkeys(filter(None, [unit.get("heading_context"), unit.get("inherited_clause_context")])))
        evidence = context + "\n" + evidence_quote
        query_tokens = len(tokenizer.encode(spec["question"], add_special_tokens=False).ids)
        pair_tokens = len(tokenizer.encode(spec["question"], evidence).ids)
        issues = []
        if query_tokens > 64:
            issues.append("query_over_64_tokens")
        if pair_tokens > 384:
            issues.append("positive_pair_over_384_tokens")
        pages = unit["physical_pages"]
        for pdf in unit["pdf_bindings"]:
            path = SOURCE_ROOT / pdf["path"]
            if sha_bytes(path.read_bytes()) != pdf["sha256"]:
                raise ValueError("pdf_hash_changed:" + slot["slot_id"])
            if any(page < 1 or page > pdf["page_count"] for page in pages):
                raise ValueError("pdf_page_out_of_range:" + slot["slot_id"])
            source_pins.add(path)
        source_pins.add(source_path)
        qid = "all33-r24-next50-" + f"{spec['slot']:03d}"
        questions.append({
            "id": qid, "slot_id": slot["slot_id"], "unit_id": unit["unit_id"],
            "question": spec["question"], "expected_answer": spec["expected_answer"],
            "instrument_id": unit["instrument_id"], "family": unit["family"],
            "component_id": slot["component_id"], "proposed_split": "train",
            "source_md": unit["source_md"], "source_sha256": unit["source_sha256"],
            "source_char_start": unit["char_start"], "source_char_end": unit["char_end"],
            "source_quote_sha256": unit["quote_sha256"],
            "heading_context": unit["heading_context"],
            "inherited_clause_context": unit["inherited_clause_context"],
            "exact_evidence_quote": evidence_quote, "positive_evidence_text": evidence,
            "physical_pdf_pages": pages, "pdf_bindings": unit["pdf_bindings"],
            "query_tokens": query_tokens, "positive_pair_tokens": pair_tokens,
            "author": "Codex /root", "provider_calls": 0,
            "status": "DRAFT_SOURCE_BOUND_ADMISSION_PENDING", "train_admitted": False,
        })
        checks.append({"id": qid, "source_hash_offset_quote_passed": True,
                       "pdf_hash_page_bounds_passed": True, "token_issues": issues,
                       "independent_semantic_review": False, "train_admitted": False})

    shape_issues = [{"id": row["id"], "issues": row["token_issues"]} for row in checks if row["token_issues"]]
    summary = {
        "gate": "DRAFT_SOURCE_TOKEN_PASS_ADMISSION_PENDING" if not shape_issues else "DRAFT_TOKEN_REVIEW_REQUIRED",
        "new_questions": len(questions), "unique_slots": len({q["slot_id"] for q in questions}),
        "source_instruments": len({q["instrument_id"] for q in questions}),
        "by_instrument": dict(Counter(q["instrument_id"] for q in questions)),
        "source_hash_offset_quote_errors": 0, "pdf_hash_page_bound_errors": 0,
        "token_issues": shape_issues, "max_query_tokens": max(q["query_tokens"] for q in questions),
        "max_positive_pair_tokens": max(q["positive_pair_tokens"] for q in questions),
        "provider_calls": 0, "train_admissions": 0,
        "pending": ["novelty against all existing TRAIN facts", "source and relation protected scope audit",
                    "positive/runtime alignment review", "independently reviewed zero-fact negatives",
                    "final admission verification"],
    }
    write_stage(OUT, {"questions.jsonl": questions, "source-checks.jsonl": checks,
                      "preflight-at-authoring.json": preflight, "summary.json": summary},
                schema="all33-r24-next50-question-draft-manifest-v1",
                inputs=[SPECS, TOKENIZER, BASE / "05-allocation/manifest.json", Path(__file__), *sorted(source_pins)],
                passed=not shape_issues)
    parts = ["<!doctype html><html lang='vi'><meta charset='utf-8'><meta name='viewport' content='width=device-width'>",
             "<title>50 câu mới — all33 r24</title><style>body{font:16px/1.6 system-ui;max-width:1100px;margin:32px auto;padding:0 18px;background:#f5f7fa;color:#162436}article{background:white;border:1px solid #d9e1e8;border-radius:12px;padding:22px;margin:20px 0}blockquote{white-space:pre-wrap;background:#edf3f7;padding:15px;margin:10px 0}small{color:#526477}a{color:#0754a5}</style>",
             "<h1>50 câu hỏi mới — bản rà nguồn</h1><p>Đây là 50 bản nháp mới, chưa được nhận vào TRAIN. Các dẫn chứng mở PDF bằng đường dẫn tương đối khi phục vụ từ thư mục gốc dự án.</p>"]
    for q in questions:
        links = []
        for pdf in q["pdf_bindings"]:
            for page in q["physical_pdf_pages"]:
                href = "/data/laws/unified37/v1/" + pdf["path"] + "#page=" + str(page)
                links.append(f"<a target='_blank' href='{html.escape(href, quote=True)}'>PDF trang {page}</a>")
        parts.append("<article><small>" + html.escape(q["id"] + " · " + q["family"]) + "</small><h2>" + html.escape(q["question"]) + "</h2><p>" + html.escape(q["expected_answer"]) + "</p><p>" + " · ".join(links) + "</p><details><summary>Dẫn chứng nguyên văn và ngữ cảnh</summary><blockquote>" + html.escape(q["positive_evidence_text"]) + "</blockquote></details><small>" + str(q["query_tokens"]) + " token câu hỏi · " + str(q["positive_pair_tokens"]) + " token cặp · chưa admission</small></article>")
    parts.append("</html>")
    (OUT / "review.html").write_text("\n".join(parts), encoding="utf-8")
    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
