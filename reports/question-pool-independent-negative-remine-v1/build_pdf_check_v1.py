from __future__ import annotations

import hashlib
import json
import re
import unicodedata
from collections import Counter
from pathlib import Path

import fitz
import pytesseract
from PIL import Image

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
PACKAGE = HERE / "negative-package-v67.jsonl"
CHUNKS = ROOT / "reports/reranker-balanced-v1/source-expansion-v1/tvpl-crosscheck-v1/amendment-harness-v1/train-chunk-revision-v2/chunks.jsonl"
TESSDATA = ROOT / "tools/data/tesseract-tessdata/tessdata"
TESSERACT = Path(r"C:\Program Files\Tesseract-OCR\tesseract.exe")
PAGE_OUT = HERE / "pdf-page-ocr-v1.jsonl"
MATCH_OUT = HERE / "pdf-passage-matches-v1.jsonl"
SUMMARY = HERE / "summary-pdf-check-v1.json"
MANIFEST = HERE / "manifest-pdf-check-v1.json"


def sha_bytes(value: bytes) -> str:
    return hashlib.sha256(value).hexdigest()


def sha(path: Path) -> str:
    return sha_bytes(path.read_bytes())


def jl(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8-sig").splitlines() if line.strip()]


def frontmatter(path: Path) -> dict[str, str]:
    text = path.read_text(encoding="utf-8")
    match = re.match(r"^---\s*\n(.*?)\n---\s*\n", text, flags=re.S)
    if not match:
        raise ValueError(f"frontmatter_missing:{path}")
    result: dict[str, str] = {}
    for line in match.group(1).splitlines():
        if ":" in line:
            key, value = line.split(":", 1)
            result[key.strip()] = value.strip().strip("\"'")
    return result


def normalize_words(value: str) -> list[str]:
    value = unicodedata.normalize("NFD", value.casefold())
    value = "".join(ch for ch in value if unicodedata.category(ch) != "Mn")
    return re.findall(r"[a-z0-9]+", value)


def ordered_token_recall(candidate: str, page_text: str) -> float:
    target = normalize_words(candidate)
    source = normalize_words(page_text)
    if not target or not source:
        return 0.0
    # Greedy ordered matching tolerates OCR substitutions while preserving order.
    cursor = 0
    matched = 0
    for token in target:
        try:
            cursor = source.index(token, cursor) + 1
            matched += 1
        except ValueError:
            pass
    return matched / len(target)


def main() -> None:
    if not TESSERACT.is_file() or not (TESSDATA / "vie.traineddata").is_file():
        raise FileNotFoundError("local_tesseract_vie_data_missing")
    package = jl(PACKAGE)
    chunks = {r["chunk_id"]: r for r in jl(CHUNKS)}
    doc_pages: dict[str, set[int]] = {}
    chunk_to_pdf: dict[str, str] = {}
    for row in package:
        for item in [row["positive"], *row["negatives"]]:
            chunk_id = item.get("positive_chunk_id") or item["chunk_id"]
            chunk = chunks[chunk_id]
            md_path = Path(chunk["source_md"])
            if not md_path.is_absolute():
                md_path = ROOT / md_path
            fm = frontmatter(md_path)
            pdf_path = fm.get("source_pdf")
            if not pdf_path or not Path(pdf_path).is_file():
                raise FileNotFoundError(f"source_pdf_missing:{chunk_id}:{pdf_path}")
            start = chunk.get("page_start")
            end = chunk.get("page_end")
            if not isinstance(start, int) or not isinstance(end, int) or start < 1 or end < start:
                raise ValueError(f"chunk_page_range_invalid:{chunk_id}:{start}:{end}")
            doc_pages.setdefault(pdf_path, set()).update(range(start, end + 1))
            chunk_to_pdf[chunk_id] = pdf_path

    page_rows: list[dict] = []
    page_texts: dict[tuple[str, int], str] = {}
    page_hashes: dict[tuple[str, int], str] = {}
    for pdf_path, page_numbers in sorted(doc_pages.items()):
        pdf_file = Path(pdf_path)
        document_hash = sha(pdf_file)
        doc = fitz.open(pdf_path)
        try:
            for page_number in sorted(page_numbers):
                if page_number > len(doc):
                    raise ValueError(f"page_out_of_bounds:{pdf_path}:{page_number}:{len(doc)}")
                page = doc[page_number - 1]
                pix = page.get_pixmap(matrix=fitz.Matrix(3, 3), colorspace=fitz.csGRAY, alpha=False)
                image = Image.frombytes("L", [pix.width, pix.height], pix.samples)
                text = pytesseract.image_to_string(image, lang="vie", config=f"--tessdata-dir {TESSDATA} --psm 6")
                row = {
                    "source_pdf": str(pdf_file),
                    "source_pdf_sha256": document_hash,
                    "pdf_page_count": len(doc),
                    "page": page_number,
                    "render_dpi": 216,
                    "render_pixel_sha256": sha_bytes(pix.samples),
                    "ocr_engine": "local_tesseract",
                    "ocr_engine_version": str(pytesseract.get_tesseract_version()),
                    "ocr_language": "vie",
                    "tessdata_sha256": sha(TESSDATA / "vie.traineddata"),
                    "ocr_text": text,
                    "ocr_text_sha256": sha_bytes(text.encode("utf-8")),
                }
                page_rows.append(row)
                page_texts[(pdf_path, page_number)] = text
                page_hashes[(pdf_path, page_number)] = row["ocr_text_sha256"]
        finally:
            doc.close()

    match_rows: list[dict] = []
    score_buckets: Counter[str] = Counter()
    for row in package:
        qid = row["question_id"]
        items = [("positive", row["positive"])] + [("negative", n) for n in row["negatives"]]
        for role, item in items:
            chunk_id = item.get("positive_chunk_id") or item["chunk_id"]
            chunk = chunks[chunk_id]
            pdf_path = chunk_to_pdf[chunk_id]
            selected_pages = list(range(chunk["page_start"], chunk["page_end"] + 1))
            observed = "\n".join(page_texts[(pdf_path, n)] for n in selected_pages)
            passage = item.get("positive_passage") or item["passage"]
            recall = ordered_token_recall(passage, observed)
            bucket = "high_ge_0_90" if recall >= 0.90 else "medium_0_75_0_90" if recall >= 0.75 else "low_lt_0_75"
            score_buckets[bucket] += 1
            match_rows.append({
                "question_id": qid,
                "role": role,
                "candidate_id": item.get("candidate_id"),
                "chunk_id": chunk_id,
                "source_pdf": pdf_path,
                "source_pdf_sha256": page_rows[next(i for i, p in enumerate(page_rows) if p["source_pdf"] == pdf_path)]["source_pdf_sha256"],
                "pdf_pages_checked": selected_pages,
                "page_ocr_sha256": [page_hashes[(pdf_path, n)] for n in selected_pages],
                "passage_sha256": item["positive_passage_sha256"] if role == "positive" else item["visible_sha"],
                "ordered_token_recall": round(recall, 6),
                "match_bucket": bucket,
                "source_pdf_page_map_verified_by_ocr": recall >= 0.75,
                "semantic_negative_verdict": item.get("verdict") == "negative" if role == "negative" else None,
                "approval": "pending_visual_review_if_low_or_semantic_conflict",
            })

    PAGE_OUT.write_text("".join(json.dumps(r, ensure_ascii=False, sort_keys=True) + "\n" for r in page_rows), encoding="utf-8")
    MATCH_OUT.write_text("".join(json.dumps(r, ensure_ascii=False, sort_keys=True) + "\n" for r in match_rows), encoding="utf-8")
    summary = {
        "schema": "question-pool-negative-source-pdf-check-v1",
        "status": "OCR_MATCH_AUDIT_PENDING_LOW_SCORE_VISUAL_REVIEW",
        "question_rows": len(package),
        "passage_rows": len(match_rows),
        "unique_source_pdfs": len(doc_pages),
        "unique_pdf_pages_ocr_checked": len(page_rows),
        "passage_match_buckets": dict(sorted(score_buckets.items())),
        "tessdata_sha256": sha(TESSDATA / "vie.traineddata"),
        "ocr_engine": "local Tesseract with Vietnamese traineddata; image OCR, no external provider",
        "source_approval_gate_pass": False,
        "controller_admission": False,
        "train_admitted": False,
    }
    SUMMARY.write_text(json.dumps(summary, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    inputs = [PACKAGE, CHUNKS, TESSDATA / "vie.traineddata", TESSERACT, ROOT / "reports/question-pool-independent-negative-remine-v1/build_pdf_check_v1.py"]
    for pdf_path in sorted(doc_pages):
        inputs.append(Path(pdf_path))
    manifest = {"schema": "question-pool-negative-source-pdf-check-v1-manifest", "inputs": {p.relative_to(ROOT).as_posix() if p.is_relative_to(ROOT) else str(p): sha(p) for p in inputs}, "outputs": {p.name: sha(p) for p in (PAGE_OUT, MATCH_OUT, SUMMARY)}, "provider_calls": 0, "source_approval_gate_pass": False, "controller_admission": False, "train_admitted": False}
    MANIFEST.write_text(json.dumps(manifest, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps(summary, ensure_ascii=False, sort_keys=True))


if __name__ == "__main__":
    main()
