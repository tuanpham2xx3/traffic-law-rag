"""Run a fresh Gemini OCR review for selected pages of an existing candidate."""

from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor
import json
import re
from pathlib import Path
from typing import Any

from traffic_corpus.ingestion.gemini_ocr_review import NineRouterOcrReviewer, OcrReviewError
from traffic_corpus.ingestion.ocr_v2 import _page_png
from traffic_corpus.ingestion.vietnamese_ocr_checker import find_ocr_issues


PAGE_MARKER = re.compile(r"<!--\s*tc_page:\s*(\d+)\s+method:\s*([^>]+)-->")


def split_pages(text: str) -> dict[int, tuple[str, str]]:
    matches = list(PAGE_MARKER.finditer(text))
    result: dict[int, tuple[str, str]] = {}
    for index, match in enumerate(matches):
        end = matches[index + 1].start() if index + 1 < len(matches) else len(text)
        result[int(match.group(1))] = (match.group(2).strip(), text[match.end() : end].strip())
    return result


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--candidate", type=Path, required=True)
    parser.add_argument("--pdf", type=Path, required=True)
    parser.add_argument("--doc-id", required=True)
    parser.add_argument("--pages", required=True, help="Comma-separated one-based pages")
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--dpi", type=int, default=180)
    parser.add_argument("--workers", type=int, default=4)
    args = parser.parse_args()
    requested = [int(value) for value in args.pages.split(",") if value.strip()]
    pages = split_pages(args.candidate.read_text(encoding="utf-8"))
    reviewer = NineRouterOcrReviewer()

    def review(page: int) -> dict[str, Any]:
        method, text = pages[page]
        findings = find_ocr_issues(
            text,
            source_file=str(args.candidate),
            doc_id=args.doc_id,
            page=page,
            extract_method=method,
        )
        try:
            return reviewer.review_page(
                doc_id=args.doc_id,
                page=page,
                text=text,
                extract_method=method,
                deterministic_findings=findings,
                image_png=_page_png(args.pdf, page, dpi=args.dpi),
            )
        except OcrReviewError as exc:
            return {"doc_id": args.doc_id, "page": page, "error": str(exc), "issues": [], "usage": {}}

    with ThreadPoolExecutor(max_workers=max(1, args.workers)) as executor:
        rows = list(executor.map(review, requested))
    args.out.parent.mkdir(parents=True, exist_ok=True)
    successful = [row for row in rows if not row.get("error")]
    args.out.write_text(
        "".join(json.dumps(row, ensure_ascii=False) + "\n" for row in successful),
        encoding="utf-8",
    )
    rejected_path = args.out.with_name(args.out.stem + ".rejected.jsonl")
    rejected_path.write_text(
        "".join(json.dumps(row, ensure_ascii=False) + "\n" for row in rows if row.get("error")),
        encoding="utf-8",
    )
    usage = {"prompt_tokens": 0, "completion_tokens": 0, "reasoning_tokens": 0}
    for row in rows:
        item = row.get("usage") or {}
        usage["prompt_tokens"] += int(item.get("prompt_tokens") or 0)
        usage["completion_tokens"] += int(item.get("completion_tokens") or 0)
        usage["reasoning_tokens"] += int(
            (item.get("completion_tokens_details") or {}).get("reasoning_tokens") or 0
        )
    rejected = len(rows) - len(successful)
    print(json.dumps({"pages": len(successful), "rejected": rejected, "issues": sum(len(row["issues"]) for row in successful), **usage}, ensure_ascii=False))
    return 1 if rejected else 0


if __name__ == "__main__":
    raise SystemExit(main())
