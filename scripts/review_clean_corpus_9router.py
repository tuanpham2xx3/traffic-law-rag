"""Final, resumable Gemini review of the curated OCR workspace.

This is a text-only second pass. It keeps every source document intact, applies
only the existing conservative correction policy, and emits one review folder
plus a single concatenated corpus bundle for the next embedding step.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sqlite3
import sys
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import asdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[1]
repo_root_text = str(REPO_ROOT)
sys.path = [entry for entry in sys.path if entry != repo_root_text]
sys.path.insert(0, repo_root_text)

from traffic_corpus.ingestion.gemini_ocr_review import (  # noqa: E402
    NineRouterOcrReviewer,
    OcrReviewError,
    ReviewerConfig,
)
from traffic_corpus.ingestion.ocr_corrections import apply_review_corrections  # noqa: E402
from traffic_corpus.ingestion.vietnamese_ocr_checker import find_ocr_issues  # noqa: E402


PAGE_MARKER = re.compile(r"<!--\s*tc_page:\s*(?P<page>\d+)\s+method:\s*(?P<method>[^>]+?)\s*-->")


def _jsonl_write(path: Path, rows: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        "".join(json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n" for row in rows),
        encoding="utf-8",
    )


def _documents(input_root: Path) -> list[Path]:
    return sorted(
        path
        for folder in (input_root / "normative", input_root / "forms_raw")
        for path in folder.glob("*.md")
        if path.is_file()
    )


def _doc_id(path: Path) -> str:
    match = re.search(r"(?m)^doc_id:\s*(\S+)\s*$", path.read_text(encoding="utf-8"))
    return match.group(1) if match else path.stem


def _pages(path: Path) -> list[dict[str, Any]]:
    text = path.read_text(encoding="utf-8")
    markers = list(PAGE_MARKER.finditer(text))
    doc_id = _doc_id(path)
    result: list[dict[str, Any]] = []
    for index, marker in enumerate(markers):
        next_start = markers[index + 1].start() if index + 1 < len(markers) else len(text)
        result.append(
            {
                "path": path,
                "doc_id": doc_id,
                "page": int(marker.group("page")),
                "method": marker.group("method").strip(),
                "text": text[marker.end() : next_start].strip(),
            }
        )
    return result


def _review_one(item: dict[str, Any], reviewer: NineRouterOcrReviewer) -> dict[str, Any]:
    findings = find_ocr_issues(
        item["text"],
        source_file=str(item["path"]),
        doc_id=item["doc_id"],
        page=item["page"],
        extract_method=item["method"],
    )
    try:
        review = reviewer.review_page(
            doc_id=item["doc_id"],
            page=item["page"],
            text=item["text"],
            extract_method=item["method"],
            deterministic_findings=findings,
        )
        return {**item, "deterministic_findings": findings, "review": review, "error": None}
    except Exception as exc:  # keep the batch resumable when one page fails
        return {
            **item,
            "deterministic_findings": findings,
            "review": None,
            "error": f"{type(exc).__name__}: {exc}",
        }


def _rewrite_document(path: Path, page_results: list[dict[str, Any]], output: Path) -> tuple[list[dict[str, Any]], int]:
    original = path.read_text(encoding="utf-8")
    markers = list(PAGE_MARKER.finditer(original))
    by_page = {int(row["page"]): row for row in page_results}
    pieces: list[str] = []
    cursor = 0
    ledger: list[dict[str, Any]] = []
    applied = 0
    for index, marker in enumerate(markers):
        pieces.append(original[cursor : marker.end()])
        next_start = markers[index + 1].start() if index + 1 < len(markers) else len(original)
        body = original[marker.end() : next_start]
        row = by_page.get(int(marker.group("page")))
        if row and row.get("review"):
            issues = row["review"].get("issues") or []
            fixed, page_ledger = apply_review_corrections(body.strip(), issues, review_mode="text_only")
            body = ("\n" + fixed + "\n") if fixed else "\n"
            for entry in page_ledger:
                entry.update({"doc_id": row["doc_id"], "page": row["page"], "source_md": str(path)})
                ledger.append(entry)
                if entry.get("status") == "auto_accepted":
                    applied += 1
        pieces.append(body)
        cursor = next_start
    pieces.append(original[cursor:])
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text("".join(pieces), encoding="utf-8")
    return ledger, applied


def _bundle(reviewed_root: Path, output: Path) -> None:
    files = sorted(reviewed_root.rglob("*.md"))
    chunks: list[str] = [
        "# Clean corpus v2 — final 9Router review bundle",
        "",
        "This bundle is for review/embedding input. Forms remain labelled as appendix material.",
        "",
    ]
    for path in files:
        text = path.read_text(encoding="utf-8").strip()
        if not text:
            continue
        rel = path.relative_to(reviewed_root).as_posix()
        chunks.extend([f"\n<!-- corpus_document: {rel} -->", "", text, ""])
    output.write_text("\n".join(chunks), encoding="utf-8")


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


def run(*, input_root: Path, out_root: Path, workers: int, model: str | None, base_url: str | None = None) -> dict[str, Any]:
    source_files = _documents(input_root)
    items = [item for path in source_files for item in _pages(path)]
    if not items:
        raise ValueError(f"no page-marked Markdown documents under {input_root}")

    env_config = ReviewerConfig.from_env()
    config = ReviewerConfig(
        base_url=(base_url or env_config.base_url).rstrip("/"),
        api_key=env_config.api_key or _active_router_key(),
        model=env_config.model,
        timeout_seconds=env_config.timeout_seconds,
        max_retries=env_config.max_retries,
        cache_dir=out_root / "cache",
    )
    if model:
        config = ReviewerConfig(
            base_url=config.base_url,
            api_key=config.api_key,
            model=model,
            timeout_seconds=config.timeout_seconds,
            max_retries=config.max_retries,
            cache_dir=out_root / "cache",
        )
    else:
        config = ReviewerConfig(
            base_url=config.base_url,
            api_key=config.api_key,
            model=config.model,
            timeout_seconds=config.timeout_seconds,
            max_retries=config.max_retries,
            cache_dir=out_root / "cache",
        )
    reviewer = NineRouterOcrReviewer(config)
    preflight = reviewer.preflight()

    results: list[dict[str, Any]] = []
    with ThreadPoolExecutor(max_workers=max(1, workers)) as pool:
        futures = [pool.submit(_review_one, item, reviewer) for item in items]
        for future in as_completed(futures):
            results.append(future.result())
    results.sort(key=lambda row: (str(row["path"]), int(row["page"])))

    reviewed_root = out_root / "documents"
    all_ledger: list[dict[str, Any]] = []
    applied = 0
    for path in source_files:
        rows = [row for row in results if row["path"] == path]
        destination = reviewed_root / path.parent.name / path.name
        ledger, count = _rewrite_document(path, rows, destination)
        all_ledger.extend(ledger)
        applied += count

    reviews_path = out_root / "page_reviews.jsonl"
    review_rows = []
    for row in results:
        review_rows.append(
            {
                "source_md": str(row["path"]),
                "doc_id": row["doc_id"],
                "page": row["page"],
                "extract_method": row["method"],
                "deterministic_findings": row["deterministic_findings"],
                "review": row["review"],
                "error": row["error"],
            }
        )
    _jsonl_write(reviews_path, review_rows)
    _jsonl_write(out_root / "correction_ledger.jsonl", all_ledger)
    _jsonl_write(
        out_root / "review_queue.jsonl",
        [row for row in all_ledger if row.get("status") != "auto_accepted"],
    )
    _bundle(reviewed_root, out_root / "reviewed_corpus.md")

    verdicts: dict[str, int] = {}
    errors = 0
    cache_hits = 0
    for row in results:
        if row["error"]:
            errors += 1
            continue
        review = row["review"] or {}
        verdict = str(review.get("verdict") or "unknown")
        verdicts[verdict] = verdicts.get(verdict, 0) + 1
        cache_hits += int(bool(review.get("cache_hit")))
    summary = {
        "schema_version": "ocr-9router-final-review-v1",
        "started_at": datetime.now(timezone.utc).isoformat(),
        "input_root": str(input_root.resolve()),
        "output_root": str(out_root.resolve()),
        "source_files": len(source_files),
        "pages": len(items),
        "workers": workers,
        "reviewer": {**asdict(config), "cache_dir": str(config.cache_dir)},
        "preflight": preflight,
        "verdicts": verdicts,
        "errors": errors,
        "cache_hits": cache_hits,
        "auto_applied_corrections": applied,
        "review_queue": len([row for row in all_ledger if row.get("status") != "auto_accepted"]),
        "production_data_modified": False,
    }
    # Do not serialize the API key even when a caller supplied one.
    summary["reviewer"]["api_key"] = "***" if config.api_key else ""
    (out_root / "review_manifest.json").parent.mkdir(parents=True, exist_ok=True)
    (out_root / "review_manifest.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    return summary


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Run final text-only Gemini OCR review through 9Router.")
    parser.add_argument("--input-root", type=Path, default=Path("data/laws/workspace_v2/documents"))
    parser.add_argument("--out-root", type=Path, default=Path("data/laws/workspace_v2/review/final_9router"))
    parser.add_argument("--workers", type=int, default=8)
    parser.add_argument("--model", default=None)
    parser.add_argument("--base-url", default="http://127.0.0.1:20129/v1")
    args = parser.parse_args(argv)
    try:
        summary = run(
            input_root=args.input_root,
            out_root=args.out_root,
            workers=args.workers,
            model=args.model,
            base_url=args.base_url,
        )
    except OcrReviewError as exc:
        print(f"9Router review failed: {exc}", file=sys.stderr)
        return 2
    print(json.dumps(summary, ensure_ascii=False, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
