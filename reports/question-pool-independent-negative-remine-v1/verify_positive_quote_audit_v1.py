from __future__ import annotations

import hashlib
import json
import re
import unicodedata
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
VISUAL_FACTS = {("amendment-wave-005", 0), ("authoring-wave-06", 0), ("wave-b-11", 0)}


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


def recall(target: str, source: str) -> float:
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
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    for rel, expected in manifest["inputs"].items():
        path = ROOT / rel
        assert path.is_file() and sha(path) == expected, f"input_hash:{rel}"
    for name, expected in manifest["outputs"].items():
        path = HERE / name
        assert path.is_file() and sha(path) == expected, f"output_hash:{name}"
    assert manifest["provider_calls"] == 0 and manifest["reviewer"] == "Codex /root"
    package = {r["question_id"]: r for r in load(PACKAGE)}
    ocr = {(r["source_pdf"], r["page"]): r for r in load(OCR)}
    matches = {(r["question_id"], r["role"]): r for r in load(MATCHES)}
    visual = {(r["source_pdf"], r["pdf_page"]): r for r in load(VISUAL)}
    rows = load(OUT)
    seen = set()
    for row in rows:
        key = (row["question_id"], row["fact_index"])
        assert key not in seen
        seen.add(key)
        p = package[key[0]]["positive"]
        evidence = p["required_fact_evidence"][key[1]]
        match = matches[(key[0], "positive")]
        pages = [ocr[(match["source_pdf"], n)] for n in match["pdf_pages_checked"]]
        assert row["quote"] == evidence["quote"] and row["fact"] == evidence["fact"]
        assert row["quote_sha256"] == sha_bytes(row["quote"].encode("utf-8"))
        assert row["positive_chunk_id"] == p["positive_chunk_id"]
        assert row["positive_passage_sha256"] == p["positive_passage_sha256"]
        assert row["source_pdf"] == match["source_pdf"] and row["source_pdf_sha256"] == match["source_pdf_sha256"]
        assert row["page_ocr_sha256"] == [x["ocr_text_sha256"] for x in pages]
        assert row["page_render_pixel_sha256"] == [x["render_pixel_sha256"] for x in pages]
        actual = round(recall(row["quote"], "\n".join(x["ocr_text"] for x in pages)), 6)
        assert row["ordered_token_recall"] == actual
        if key in VISUAL_FACTS:
            assert actual < 0.9 and row["disposition"] == "CODEX_VISUAL_QUOTE_CONFIRMED_ON_SOURCE_PAGE"
            assert all((match["source_pdf"], n) in visual for n in match["pdf_pages_checked"])
            assert row["reviewer"] == "Codex /root"
        else:
            assert actual >= 0.9 and row["disposition"] == "OCR_STRONG_ORDERED_SUPPORT_NOT_VERBATIM_CERTIFICATION"
        assert row["source_approval"] is False and row["controller_admission"] is False and row["train_admitted"] is False
        assert row["provider_calls"] == 0
    expected = {(qid, i) for qid, p in package.items() for i, _ in enumerate(p["positive"]["required_fact_evidence"])}
    assert seen == expected and len(rows) == 96
    summary = json.loads(SUMMARY.read_text(encoding="utf-8"))
    assert summary["question_rows"] == 66 and summary["required_fact_quote_rows"] == 96
    assert summary["disposition_counts"] == {"CODEX_VISUAL_QUOTE_CONFIRMED_ON_SOURCE_PAGE": 3, "OCR_STRONG_ORDERED_SUPPORT_NOT_VERBATIM_CERTIFICATION": 93}
    assert summary["unresolved_low_ocr_quotes"] == 0 and summary["full_positive_passage_fidelity_certified"] is False
    assert summary["source_approval_gate_pass"] is False and summary["controller_admission"] is False and summary["train_admitted"] is False
    print("PASS positive quote audit: 96/96 required facts are supported by strong local OCR or Codex visual page review; full passage/source approval and controller/TRAIN remain blocked.")


if __name__ == "__main__":
    main()
