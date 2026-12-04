"""Finalize a raw OCR candidate plus cached Gemini page reviews.

This is used when a raw-review job was intentionally separated from the
normal OCR-v2 process (for example, to avoid rerunning OCR after a timeout).
It wraps the page-marked body in corpus frontmatter and applies the same
strict second-pass cleanup used by the regular candidate workflow.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from traffic_corpus.ingestion.frontmatter import build_markdown_file

# When executed as ``python scripts/finalize_raw_review.py`` Python puts the
# scripts directory (not the repository root) on sys.path.  Add the root so
# the sibling cleanup module can be imported without requiring packaging.
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts.ocr_apply_gemini_cleanup import apply_cleanup  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--candidate", type=Path, required=True)
    parser.add_argument("--reviews", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--ledger", type=Path, required=True)
    parser.add_argument("--doc-id", required=True)
    parser.add_argument("--title", required=True)
    parser.add_argument("--source-pdf", required=True)
    parser.add_argument("--pages", type=int, required=True)
    args = parser.parse_args()

    candidate = args.candidate.read_text(encoding="utf-8")
    reviews = [
        json.loads(line)
        for line in args.reviews.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    cleaned_body, ledger = apply_cleanup(candidate, reviews)
    metadata = {
        "doc_id": args.doc_id,
        "official_symbol": None,
        "title": args.title,
        "issuer": None,
        "status": "active",
        "effective_date": None,
        "version_date": None,
        "effective_date_verified": False,
        "source_pdf": args.source_pdf.replace("\\", "/"),
        "extract_method": "page_auto",
        "page_count": args.pages,
        "ocr_review": "gemini-3.1-pro-via-9router",
        "ocr_review_source": "separate_raw_review",
    }
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.ledger.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(build_markdown_file(metadata, cleaned_body), encoding="utf-8")
    args.ledger.write_text(
        "".join(json.dumps(row, ensure_ascii=False) + "\n" for row in ledger),
        encoding="utf-8",
    )
    print(
        json.dumps(
            {
                "out": str(args.out.resolve()),
                "reviews": len(reviews),
                "accepted": sum(bool(row.get("accepted")) for row in ledger),
                "considered": len(ledger),
            },
            ensure_ascii=False,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
