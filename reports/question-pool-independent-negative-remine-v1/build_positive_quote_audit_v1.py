from __future__ import annotations

import hashlib
import json
import re
import unicodedata
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
PACKAGE = HERE / "negative-package-v67.jsonl"
OCR = HERE / "pdf-page-ocr-v1.jsonl"
MATCHES = HERE / "pdf-passage-matches-v1.jsonl"
VISUAL = HERE / "pdf-visual-review-v1.jsonl"
OUT = HERE / "positive-required-facts-pdf-audit-v1.jsonl"
SUMMARY = HERE / "summary-positive-required-facts-pdf-audit-v1.json"
MANIFEST = HERE / "manifest-positive-required-facts-pdf-audit-v1.json"

# These three required-answer quotes had low OCR recall but were read directly
# on the hash-bound source page images by Codex /root during this review.
VISUAL_FACTS = {
    ("amendment-wave-005", 0),
    ("authoring-wave-06", 0),
    ("wave-b-11", 0),
}


def sha_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha(path: Path) -> str:
    return sha_bytes(path.read_bytes())


def load(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def words(value: str) -> list[str]:
    value = unicodedata.normalize("NFD", value.casefold())
    value = "".join(ch for ch in value if unicodedata.category(ch) != "Mn")
    return re.findall(r"[a-z0-9]+", value)


def ordered_recall(target: str, source: str) -> float:
    wanted, available = words(target), words(source)
    if not wanted or not available:
        return 0.0
    cursor = matched = 0
    for token in wanted:
        try:
            cursor = available.index(token, cursor) + 1
            matched += 1
        except ValueError:
            pass
    return matched / len(wanted)


def main() -> None:
    package = load(PACKAGE)
    page_rows = load(OCR)
    matches = load(MATCHES)
    visual = {(r["source_pdf"], r["pdf_page"]): r for r in load(VISUAL)}
    ocr_text = {(r["source_pdf"], r["page"]): r for r in page_rows}
    match_by_id = {(r["question_id"], r["role"]): r for r in matches}
    rows = []
    buckets: Counter[str] = Counter()
    for row in package:
        qid = row["question_id"]
        positive = row["positive"]
        match = match_by_id[(qid, "positive")]
        source_pdf = match["source_pdf"]
        selected = [ocr_text[(source_pdf, page)] for page in match["pdf_pages_checked"]]
        source_ocr = "\n".join(p["ocr_text"] for p in selected)
        for index, evidence in enumerate(positive["required_fact_evidence"]):
            quote = evidence["quote"]
            score = ordered_recall(quote, source_ocr)
            visual_review = (qid, index) in VISUAL_FACTS
            page_visual_rows = [visual.get((source_pdf, page)) for page in match["pdf_pages_checked"]]
            if visual_review:
                assert score < 0.90 and all(page_visual_rows), (qid, index, score)
                status = "CODEX_VISUAL_QUOTE_CONFIRMED_ON_SOURCE_PAGE"
            elif score >= 0.90:
                status = "OCR_STRONG_ORDERED_SUPPORT_NOT_VERBATIM_CERTIFICATION"
            else:
                status = "UNRESOLVED_LOW_OCR_QUOTE_MATCH"
            rows.append({
                "schema": "question-pool-positive-required-fact-pdf-audit-v1",
                "question_id": qid,
                "question_row_sha256": row["question_row_sha256"],
                "query_sha256": positive["query_sha256"],
                "fact_index": index,
                "fact": evidence["fact"],
                "quote": quote,
                "quote_sha256": sha_bytes(quote.encode("utf-8")),
                "positive_chunk_id": positive["positive_chunk_id"],
                "positive_passage_sha256": positive["positive_passage_sha256"],
                "source_markdown": positive["source_markdown"],
                "source_markdown_sha256": positive["source_markdown_sha256"],
                "source_pdf": source_pdf,
                "source_pdf_sha256": match["source_pdf_sha256"],
                "pdf_pages_checked": match["pdf_pages_checked"],
                "page_ocr_sha256": [p["ocr_text_sha256"] for p in selected],
                "page_render_pixel_sha256": [p["render_pixel_sha256"] for p in selected],
                "ordered_token_recall": round(score, 6),
                "disposition": status,
                "reviewer": "Codex /root" if visual_review else "deterministic local OCR comparison",
                "provider_calls": 0,
                "source_approval": False,
                "controller_admission": False,
                "train_admitted": False,
            })
            buckets[status] += 1
    OUT.write_text("".join(json.dumps(r, ensure_ascii=False, sort_keys=True) + "\n" for r in rows), encoding="utf-8")
    summary = {
        "schema": "question-pool-positive-required-fact-pdf-audit-v1",
        "status": "PASS_REQUIRED_FACT_PDF_SUPPORT_TRIAGE; FULL_PASSAGE_SOURCE_APPROVAL_PENDING",
        "question_rows": len(package),
        "required_fact_quote_rows": len(rows),
        "disposition_counts": dict(sorted(buckets.items())),
        "low_ocr_quotes_visually_confirmed_by_codex": len(VISUAL_FACTS),
        "unresolved_low_ocr_quotes": buckets["UNRESOLVED_LOW_OCR_QUOTE_MATCH"],
        "full_positive_passage_fidelity_certified": False,
        "source_approval_gate_pass": False,
        "controller_admission": False,
        "train_admitted": False,
    }
    SUMMARY.write_text(json.dumps(summary, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    inputs = [PACKAGE, OCR, MATCHES, VISUAL, HERE / "build_positive_quote_audit_v1.py"]
    manifest = {
        "schema": "question-pool-positive-required-fact-pdf-audit-v1-manifest",
        "inputs": {p.relative_to(ROOT).as_posix(): sha(p) for p in inputs},
        "outputs": {p.name: sha(p) for p in (OUT, SUMMARY)},
        "reviewer": "Codex /root",
        "provider_calls": 0,
        "source_approval_gate_pass": False,
        "controller_admission": False,
        "train_admitted": False,
    }
    MANIFEST.write_text(json.dumps(manifest, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps(summary, ensure_ascii=False, sort_keys=True))


if __name__ == "__main__":
    main()
