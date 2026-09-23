"""Extract selected scanned pages as structured Markdown-table rows via 9Router."""

from __future__ import annotations

import argparse
import base64
import json
import os
import sqlite3
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from traffic_corpus.ingestion.gemini_ocr_review import (
    NineRouterOcrReviewer,
    OcrReviewError,
    ReviewerConfig,
    _json_request,
    _model_matches,
    _parse_json_content,
)
from traffic_corpus.ingestion.ocr_v2 import _page_png


PROMPT = """You transcribe a Vietnamese legal document table from the attached page image.
Return ONLY one JSON object with this schema:
{"doc_id":"...","page":57,"title":"...","columns":["STT","...","Ký hiệu"],"rows":[["1","...","..."]],"notes":"..."}

Rules:
- Transcribe every visible row; do not summarize, infer, or invent.
- Preserve Vietnamese accents, punctuation, numbers, ranges, and semicolons exactly.
- For a two-column page, flatten rows in normal reading order: left column top-to-bottom,
  then right column top-to-bottom, unless the page clearly numbers rows across columns.
- Use one row per numbered entry. If a cell is genuinely unreadable, write
  "[không đọc rõ]" rather than guessing; preserve the row number and any readable code.
- Keep table columns semantically stable. The output must be valid JSON, with no Markdown
  fences or commentary outside the object.
"""


def _active_router_key() -> str:
    configured = os.getenv("OCR_REVIEW_API_KEY", "").strip()
    if configured:
        return configured
    database = Path(os.path.expandvars(r"%APPDATA%\9router\db\data.sqlite"))
    if not database.is_file():
        return ""
    with sqlite3.connect(database) as connection:
        row = connection.execute(
            "SELECT key FROM apiKeys WHERE isActive = 1 ORDER BY createdAt DESC LIMIT 1"
        ).fetchone()
    return str(row[0]) if row else ""


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--pdf", type=Path, required=True)
    parser.add_argument("--doc-id", required=True)
    parser.add_argument("--pages", required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--dpi", type=int, default=220)
    parser.add_argument("--workers", type=int, default=4)
    parser.add_argument("--base-url", default=os.getenv("OCR_REVIEW_BASE_URL", "http://127.0.0.1:20129/v1"))
    parser.add_argument("--model", default=os.getenv("OCR_REVIEW_MODEL", "ag/gemini-3.1-pro-low"))
    args = parser.parse_args()
    pages = [int(value) for value in args.pages.split(",") if value.strip()]
    reviewer = NineRouterOcrReviewer(
        ReviewerConfig(
            base_url=args.base_url.rstrip("/"),
            api_key=_active_router_key(),
            model=args.model,
        )
    )

    def extract(page: int) -> dict[str, object]:
        image = base64.b64encode(_page_png(args.pdf, page, dpi=args.dpi)).decode("ascii")
        payload = {
            "model": reviewer.config.model,
            "stream": False,
            "temperature": 0,
            "messages": [{"role": "user", "content": [
                {"type": "text", "text": PROMPT + f"\nDOC_ID={args.doc_id}\nPAGE={page}"},
                {"type": "image_url", "image_url": {"url": f"data:image/png;base64,{image}"}},
            ]}],
        }
        try:
            response = reviewer._request_with_retry(payload)
            actual = str(response.get("model") or "")
            if not _model_matches(reviewer.config.model, actual):
                raise OcrReviewError(f"model identity mismatch: {actual!r}")
            content = str(response["choices"][0]["message"]["content"])
            value = _parse_json_content(content)
            if str(value.get("doc_id")) != args.doc_id or value.get("page") != page:
                raise OcrReviewError("table response identity mismatch")
            columns = value.get("columns")
            rows = value.get("rows")
            if not isinstance(columns, list) or not isinstance(rows, list):
                raise OcrReviewError("table response missing columns/rows")
            return {"doc_id": args.doc_id, "page": page, "title": str(value.get("title") or ""),
                    "columns": [str(item) for item in columns],
                    "rows": [[str(cell) for cell in row] for row in rows if isinstance(row, list)],
                    "notes": str(value.get("notes") or ""), "usage": response.get("usage") or {}}
        except (OcrReviewError, KeyError, IndexError, TypeError, json.JSONDecodeError) as exc:
            return {"doc_id": args.doc_id, "page": page, "error": str(exc), "columns": [], "rows": []}

    with ThreadPoolExecutor(max_workers=max(1, args.workers)) as executor:
        results = list(executor.map(extract, pages))
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text("".join(json.dumps(row, ensure_ascii=False) + "\n" for row in results), encoding="utf-8")
    ok = sum("error" not in row for row in results)
    usage = {key: sum(int((row.get("usage") or {}).get(key) or 0) for row in results) for key in ("prompt_tokens", "completion_tokens", "total_tokens")}
    print(json.dumps({"pages": len(results), "successful": ok, "rejected": len(results) - ok, **usage}, ensure_ascii=False))
    return 0 if ok == len(results) else 1


if __name__ == "__main__":
    raise SystemExit(main())
