"""Review an existing OCR v2 raw run without rerunning OCR."""

from __future__ import annotations

import argparse
import json
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from traffic_corpus.ingestion.gemini_ocr_review import NineRouterOcrReviewer, OcrReviewError
from traffic_corpus.ingestion.ocr_v2 import _page_png
from traffic_corpus.ingestion.vietnamese_ocr_checker import find_ocr_issues


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--run-dir", type=Path, required=True)
    parser.add_argument("--doc-id", required=True)
    parser.add_argument("--pdf", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--workers", type=int, default=6)
    parser.add_argument("--dpi", type=int, default=180)
    args = parser.parse_args()
    raw_dir = args.run_dir / "raw_candidates" / args.doc_id
    rows = [json.loads(path.read_text(encoding="utf-8")) for path in sorted(raw_dir.glob("*.json"))]
    if not rows:
        raise SystemExit(f"No raw candidates in {raw_dir}")
    candidate = "\n".join(
        f"<!-- tc_page: {row['page']} method: {row.get('method', 'tesseract')} -->\n{row.get('text', '').strip()}"
        for row in rows
    ) + "\n"
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(candidate, encoding="utf-8")
    reviewer = NineRouterOcrReviewer()

    def review(row: dict) -> dict:
        page = int(row["page"])
        text = str(row.get("text") or "")
        findings = find_ocr_issues(
            text, source_file=str(args.pdf), doc_id=args.doc_id, page=page,
            extract_method=str(row.get("method") or "tesseract"),
        )
        image = _page_png(args.pdf, page, dpi=args.dpi)
        last_error: OcrReviewError | None = None
        # A model occasionally emits an issue whose exact substring was
        # altered by a line break. Retry the page so transient model output
        # does not invalidate an otherwise complete 70+ page run.
        for attempt in range(3):
            try:
                return reviewer.review_page(
                    doc_id=args.doc_id,
                    page=page,
                    text=text,
                    extract_method=str(row.get("method") or "tesseract"),
                    deterministic_findings=findings,
                    image_png=image,
                )
            except OcrReviewError as exc:
                last_error = exc
                if attempt < 2:
                    time.sleep(1.0 + attempt)
        assert last_error is not None
        return {"doc_id": args.doc_id, "page": page, "error": str(last_error), "issues": [], "usage": {}}

    with ThreadPoolExecutor(max_workers=max(1, args.workers)) as executor:
        reviews = list(executor.map(review, rows))
    successful = [row for row in reviews if not row.get("error")]
    (args.run_dir / "gemini_reviews.jsonl").write_text(
        "".join(json.dumps(row, ensure_ascii=False) + "\n" for row in successful), encoding="utf-8"
    )
    (args.run_dir / "rejected_responses.jsonl").write_text(
        "".join(json.dumps(row, ensure_ascii=False) + "\n" for row in reviews if row.get("error")), encoding="utf-8"
    )
    usage = {key: sum(int((row.get("usage") or {}).get(key) or 0) for row in successful)
             for key in ("prompt_tokens", "completion_tokens", "total_tokens")}
    print(json.dumps({"pages": len(successful), "rejected": len(reviews) - len(successful), "issues": sum(len(row.get("issues") or []) for row in successful), **usage}, ensure_ascii=False))
    return 1 if len(successful) != len(rows) else 0


if __name__ == "__main__":
    raise SystemExit(main())
