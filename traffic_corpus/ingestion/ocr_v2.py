"""Candidate-only page OCR + Gemini review command.

This command never overwrites the production preprocessed corpus. Every run is
written to an isolated directory and can be resumed through Gemini's hash cache.
"""

from __future__ import annotations

import argparse
import hashlib
import importlib.metadata
import json
import shutil
import subprocess
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from dataclasses import asdict
from datetime import datetime, timezone
from io import BytesIO
from pathlib import Path
from typing import Any, Iterable

from traffic_corpus.ingestion.clean import clean_text, format_headings
from traffic_corpus.ingestion.cli import ManifestEntry, load_manifest
from traffic_corpus.ingestion.frontmatter import build_markdown_file
from traffic_corpus.ingestion.gemini_ocr_review import (
    NineRouterOcrReviewer,
    OcrReviewError,
    ReviewerConfig,
)
from traffic_corpus.ingestion.ocr_corrections import (
    apply_review_corrections,
    strip_leading_signature_metadata,
    strip_page_furniture,
)
from traffic_corpus.ingestion.page_pipeline import extract_document_pagewise
from traffic_corpus.ingestion.paddle_ocr import PaddleConfig
from traffic_corpus.ingestion.page_classifier import PageRoute, inspect_pdf_pages
from traffic_corpus.ingestion.render import document_to_markdown
from traffic_corpus.ingestion.safe_ocr_fixer import apply_safe_ocr_fixes
from traffic_corpus.ingestion.schema import ExtractBlock, ExtractedDocument
from traffic_corpus.ingestion.vietnamese_ocr_checker import find_ocr_issues


def _write_json(path: Path, value: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2), encoding="utf-8")


def _write_jsonl(path: Path, rows: Iterable[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        "".join(json.dumps(row, ensure_ascii=False) + "\n" for row in rows),
        encoding="utf-8",
    )


def _aggregate_artifacts(run_dir: Path) -> None:
    for stem in (
        "page_routes",
        "deterministic_findings",
        "gemini_reviews",
        "correction_ledger",
        "review_queue",
    ):
        rows: list[dict[str, Any]] = []
        for path in sorted(run_dir.glob(f"{stem}.*.jsonl")):
            for line in path.read_text(encoding="utf-8").splitlines():
                if line.strip():
                    rows.append(json.loads(line))
        _write_jsonl(run_dir / f"{stem}.jsonl", rows)


def _quality_markdown(documents: list[dict[str, Any]]) -> str:
    lines = [
        "# OCR v2 quality summary",
        "",
        "| Document | Pages | Reviewed | Coverage | Gemini issues | Auto | Review queue | Protected |",
        "|---|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for row in documents:
        lines.append(
            "| "
            + " | ".join(
                [
                    str(row["doc_id"]),
                    str(row["pages"]),
                    str(row["reviewed_pages"]),
                    f"{float(row['review_coverage']):.1%}",
                    str(row["gemini_issues"]),
                    str(row["auto_accepted"]),
                    str(row["review_queue"]),
                    str(row["blocked_invariant"]),
                ]
            )
            + " |"
        )
    return "\n".join(lines) + "\n"


def _sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _git_commit(repo_root: Path) -> str:
    try:
        return subprocess.run(
            ["git", "rev-parse", "HEAD"],
            cwd=repo_root,
            check=True,
            capture_output=True,
            text=True,
            timeout=10,
        ).stdout.strip()
    except Exception:
        return "unknown"


def _package_versions() -> dict[str, str]:
    versions: dict[str, str] = {}
    for package in ("paddleocr", "paddlepaddle", "pymupdf", "pytesseract"):
        try:
            versions[package] = importlib.metadata.version(package)
        except importlib.metadata.PackageNotFoundError:
            versions[package] = "unavailable"
    return versions


def _page_png(pdf_path: Path, page_number: int, *, dpi: int) -> bytes:
    import pymupdf as fitz

    with fitz.open(str(pdf_path)) as doc:
        page = doc.load_page(page_number - 1)
        pix = page.get_pixmap(matrix=fitz.Matrix(dpi / 72.0, dpi / 72.0), alpha=False)
        return pix.tobytes("png")


def _frontmatter(entry: ManifestEntry, pdf_path: Path, page_count: int, *, review_model: str | None = None) -> dict[str, Any]:
    return {
        "doc_id": entry.doc_id,
        "official_symbol": entry.official_symbol or None,
        "title": entry.title or None,
        "issuer": entry.issuer or None,
        "status": entry.status,
        "effective_date": entry.effective_date,
        "version_date": entry.version_date,
        "effective_date_verified": entry.effective_date_verified,
        "source_pdf": entry.relative_path.replace("\\", "/"),
        "extract_method": "page_auto",
        "page_count": page_count,
        "ocr_review": review_model,
    }


def _resolve_reuse_raw_dir(reuse_raw_dir: Path, doc_id: str) -> Path:
    """Resolve a run directory or doc-specific raw_candidates directory.

    The path is read-only input. Accepting both forms makes it possible to pass
    an existing OCR run directly while still supporting a copied page folder.
    """

    root = reuse_raw_dir.resolve()
    if not root.is_dir():
        raise FileNotFoundError(f"Reuse raw directory does not exist: {root}")
    # A run directory also contains ``run_manifest.json``; only page-shaped
    # records (numeric stem) qualify as a direct raw page directory.
    if any(path.is_file() and path.stem.isdigit() for path in root.glob("*.json")):
        return root
    for candidate in (root / "raw_candidates" / doc_id, root / doc_id):
        if candidate.is_dir():
            return candidate
    raise FileNotFoundError(
        f"No raw_candidates pages found for {doc_id!r} under {root}"
    )


def _load_reused_pages(
    *,
    pdf_path: Path,
    entry: ManifestEntry,
    reuse_raw_dir: Path,
    max_pages: int | None,
    run_dir: Path,
) -> tuple[list[ExtractBlock], list[PageRoute]]:
    """Load and validate existing page OCR without invoking OCR backends.

    Validation is intentionally fail-closed: every selected PDF page must have
    one JSON record, identify the same document/page, and have route metadata
    matching the current PDF inspection. A changed PDF or incomplete raw run
    cannot silently produce a candidate.
    """

    source_dir = _resolve_reuse_raw_dir(reuse_raw_dir, entry.doc_id)
    expected_routes = inspect_pdf_pages(pdf_path, max_pages=max_pages)
    if not expected_routes:
        raise ValueError(f"PDF has no selected pages: {pdf_path}")

    blocks: list[ExtractBlock] = []
    destination = run_dir / "raw_candidates" / entry.doc_id
    destination.mkdir(parents=True, exist_ok=True)
    allowed_methods = {"pdfplumber", "mineru", "tesseract", "paddleocr", "ppstructure"}
    for expected in expected_routes:
        source = source_dir / f"{expected.page:04d}.json"
        if not source.is_file():
            raise ValueError(
                f"Reuse raw run is incomplete for {entry.doc_id}: missing page {expected.page}"
            )
        try:
            payload = json.loads(source.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            raise ValueError(f"Invalid reuse raw JSON: {source}") from exc
        if not isinstance(payload, dict):
            raise ValueError(f"Reuse raw page must be an object: {source}")
        if str(payload.get("doc_id")) != entry.doc_id:
            raise ValueError(f"Reuse raw document mismatch at {source}")
        if payload.get("page") != expected.page:
            raise ValueError(f"Reuse raw page mismatch at {source}")
        text = payload.get("text")
        method = payload.get("method")
        if not isinstance(text, str) or not isinstance(method, str):
            raise ValueError(f"Reuse raw page missing text/method at {source}")
        if method not in allowed_methods:
            raise ValueError(f"Unsupported reuse raw method {method!r} at {source}")
        stored_route = payload.get("route")
        if not isinstance(stored_route, dict):
            raise ValueError(f"Reuse raw page missing route at {source}")
        normalized_route = dict(stored_route)
        normalized_route["reasons"] = list(normalized_route.get("reasons") or [])
        if normalized_route != expected.to_dict():
            raise ValueError(
                f"Reuse raw route mismatch at page {expected.page}; rerun OCR for the current PDF"
            )
        # Keep the new run self-contained while never modifying the source run.
        destination_page = destination / source.name
        if source.resolve() != destination_page.resolve():
            shutil.copyfile(source, destination_page)
        blocks.append(
            ExtractBlock(
                text=text,
                page=expected.page,
                method=method,  # type: ignore[arg-type]
                block_type="page",
                raw={
                    "route": expected.to_dict(),
                    "candidate_scores": payload.get("candidate_scores") or {},
                    "reused_raw_path": str(source),
                },
            )
        )
    return blocks, expected_routes


def process_pdf_candidate(
    *,
    pdf_path: Path,
    entry: ManifestEntry,
    run_dir: Path,
    reviewer: NineRouterOcrReviewer | None,
    paddle_config: PaddleConfig,
    max_pages: int | None,
    include_page_images: bool,
    paddle_duel_pages: int,
    review_workers: int = 1,
    reuse_raw_dir: Path | None = None,
) -> dict[str, Any]:
    if reuse_raw_dir is None:
        extracted, routes = extract_document_pagewise(
            pdf_path,
            paddle_config=paddle_config,
            max_pages=max_pages,
            paddle_duel_pages=paddle_duel_pages,
        )
    else:
        reused_blocks, routes = _load_reused_pages(
            pdf_path=pdf_path,
            entry=entry,
            reuse_raw_dir=reuse_raw_dir,
            max_pages=max_pages,
            run_dir=run_dir,
        )
        extracted = ExtractedDocument(
            source_file=str(pdf_path),
            method="page_auto",
            blocks=reused_blocks,
            warnings=[
                "reused_raw_candidates:"
                + str(_resolve_reuse_raw_dir(reuse_raw_dir, entry.doc_id))
            ],
        )
    route_by_page = {route.page: route for route in routes}
    route_rows: list[dict[str, Any]] = []
    deterministic_rows: list[dict[str, Any]] = []
    reviews: list[dict[str, Any]] = []
    rejected: list[dict[str, Any]] = []
    ledger: list[dict[str, Any]] = []
    review_queue: list[dict[str, Any]] = []
    final_blocks: list[ExtractBlock] = []
    prepared: list[tuple[ExtractBlock, str, list[dict[str, Any]]]] = []

    for block in extracted.blocks:
        route = route_by_page[block.page]
        route_row = route.to_dict()
        route_row["selected_method"] = block.method
        route_row["candidate_scores"] = block.raw.get("candidate_scores", {})
        route_rows.append({"doc_id": entry.doc_id, **route_row})

        cleaned = clean_text(block.text)
        fixed, deterministic_fixes = apply_safe_ocr_fixes(cleaned)
        fixed, removed_signature_metadata = strip_leading_signature_metadata(fixed)
        fixed, removed_page_furniture = strip_page_furniture(fixed, page=block.page)
        findings = find_ocr_issues(
            fixed,
            source_file=str(pdf_path),
            doc_id=entry.doc_id,
            page=block.page,
            extract_method=block.method,
        )
        deterministic_rows.extend(findings)
        raw_path = run_dir / "raw_candidates" / entry.doc_id / f"{block.page:04d}.json"
        _write_json(
            raw_path,
            {
                "doc_id": entry.doc_id,
                "page": block.page,
                "method": block.method,
                "route": route.to_dict(),
                "candidate_scores": block.raw.get("candidate_scores", {}),
                "text": fixed,
                "safe_fixes": [asdict(item) for item in deterministic_fixes],
                "removed_signature_metadata": removed_signature_metadata,
                "removed_page_furniture": removed_page_furniture,
                "deterministic_findings": findings,
            },
        )

        prepared.append((block, fixed, findings))

    reviews_by_page: dict[int, dict[str, Any]] = {}
    if reviewer is not None:
        def review_prepared(
            item: tuple[ExtractBlock, str, list[dict[str, Any]]],
        ) -> tuple[int, dict[str, Any] | None, OcrReviewError | None]:
            block, fixed, findings = item
            try:
                image = _page_png(pdf_path, block.page, dpi=paddle_config.dpi) if include_page_images else None
                review = reviewer.review_page(
                    doc_id=entry.doc_id,
                    page=block.page,
                    text=fixed,
                    extract_method=block.method,
                    deterministic_findings=findings,
                    image_png=image,
                )
                return block.page, review, None
            except OcrReviewError as exc:
                return block.page, None, exc

        with ThreadPoolExecutor(max_workers=max(1, review_workers)) as executor:
            for page, review, error in executor.map(review_prepared, prepared):
                if error is not None:
                    rejected.append(
                        {
                            "doc_id": entry.doc_id,
                            "page": page,
                            "error_type": type(error).__name__,
                            "error": str(error),
                        }
                    )
                    continue
                assert review is not None
                reviews.append(review)
                reviews_by_page[page] = review

    for block, fixed, _findings in prepared:
        final_text = fixed
        if reviewer is not None and block.page in reviews_by_page:
            review = reviews_by_page[block.page]
            final_text, page_ledger = apply_review_corrections(
                fixed,
                review["issues"],
                review_mode=review["review_mode"],
            )
            for row in page_ledger:
                enriched = {"doc_id": entry.doc_id, "page": block.page, **row}
                ledger.append(enriched)
                if row["status"] == "proposed":
                    review_queue.append(enriched)

        final_blocks.append(
            ExtractBlock(
                text=final_text,
                page=block.page,
                method=block.method,
                block_type=block.block_type,
                raw=block.raw,
            )
        )

    _write_jsonl(run_dir / "rejected_responses.jsonl", rejected)
    if reviewer is not None and len(reviews) != len(final_blocks):
        raise OcrReviewError(
            f"Gemini review coverage failed for {entry.doc_id}: {len(reviews)}/{len(final_blocks)} pages"
        )

    final_doc = ExtractedDocument(
        source_file=str(pdf_path),
        method="page_auto",
        blocks=final_blocks,
        warnings=extracted.warnings,
        quality=extracted.quality,
    )
    body = format_headings(document_to_markdown(final_doc))
    candidate_path = run_dir / "candidate" / entry.doc_id / f"{pdf_path.stem}.md"
    candidate_path.parent.mkdir(parents=True, exist_ok=True)
    candidate_path.write_text(
        build_markdown_file(_frontmatter(entry, pdf_path, len(final_blocks),
                                        review_model=reviewer.config.model if reviewer else None), body),
        encoding="utf-8",
    )

    _write_jsonl(run_dir / f"page_routes.{entry.doc_id}.jsonl", route_rows)
    _write_jsonl(run_dir / f"deterministic_findings.{entry.doc_id}.jsonl", deterministic_rows)
    _write_jsonl(run_dir / f"gemini_reviews.{entry.doc_id}.jsonl", reviews)
    _write_jsonl(run_dir / f"correction_ledger.{entry.doc_id}.jsonl", ledger)
    _write_jsonl(run_dir / f"review_queue.{entry.doc_id}.jsonl", review_queue)

    usage = Counter()
    for review in reviews:
        for key in ("prompt_tokens", "completion_tokens", "total_tokens"):
            usage[key] += int((review.get("usage") or {}).get(key) or 0)
    return {
        "doc_id": entry.doc_id,
        "source_pdf": str(pdf_path),
        "source_sha256": _sha256_file(pdf_path),
        "pages": len(final_blocks),
        "reviewed_pages": len(reviews),
        "review_coverage": len(reviews) / len(final_blocks) if final_blocks else 0.0,
        "route_counts": dict(Counter(route.kind for route in routes)),
        "selected_method_counts": dict(Counter(block.method for block in final_blocks)),
        "deterministic_issues": len(deterministic_rows),
        "gemini_issues": sum(len(review["issues"]) for review in reviews),
        "auto_accepted": sum(row["status"] == "auto_accepted" for row in ledger),
        "review_queue": len(review_queue),
        "blocked_invariant": sum(row["status"] == "blocked_invariant" for row in ledger),
        "usage": dict(usage),
        "candidate_markdown": str(candidate_path),
        "warnings": extracted.warnings,
    }


def _entries(args: argparse.Namespace, repo_root: Path) -> list[tuple[Path, ManifestEntry]]:
    if args.pdf:
        pdf_path = args.pdf.resolve()
        return [
            (
                pdf_path,
                ManifestEntry(
                    relative_path=str(pdf_path),
                    doc_id=args.doc_id or pdf_path.stem,
                    official_symbol=args.official_symbol or "",
                    title=args.title or pdf_path.stem,
                    issuer=args.issuer or "",
                ),
            )
        ]
    manifest = args.manifest.resolve()
    rows = load_manifest(manifest)
    if args.only:
        rows = [row for row in rows if row.doc_id == args.only]
    raw_root = repo_root / "data" / "laws" / "raw"
    return [(raw_root / row.relative_path, row) for row in rows]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Run page OCR + Gemini review into an isolated candidate directory.")
    parser.add_argument("--manifest", type=Path, default=Path("data/laws/corpus_v1_manifest.yaml"))
    parser.add_argument("--pdf", type=Path)
    parser.add_argument("--doc-id")
    parser.add_argument("--official-symbol")
    parser.add_argument("--title")
    parser.add_argument("--issuer")
    parser.add_argument("--only", help="Manifest doc_id filter")
    parser.add_argument("--run-id", default=datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ"))
    parser.add_argument("--runs-root", type=Path, default=Path("data/laws/preprocessed/_runs/ocr_v2"))
    parser.add_argument("--max-pages", type=int)
    parser.add_argument("--device", default="cpu")
    parser.add_argument("--dpi", type=int, default=250)
    parser.add_argument("--paddle-batch-size", type=int, default=2)
    parser.add_argument(
        "--paddle-duel-pages",
        type=int,
        default=2,
        help="After this many unanimous Tesseract wins, skip Paddle for remaining pages in the document.",
    )
    parser.add_argument("--gemini-review", action="store_true")
    parser.add_argument(
        "--reuse-raw-dir",
        type=Path,
        default=None,
        help=(
            "Reuse a completed raw_candidates run (run dir or doc page dir); "
            "skips Paddle/Tesseract and rebuilds candidate/review artifacts."
        ),
    )
    parser.add_argument(
        "--review-workers",
        type=int,
        default=1,
        help="Concurrent Gemini page reviews; output order remains page-stable.",
    )
    parser.add_argument("--text-only-review", action="store_true")
    parser.add_argument("--preflight-only", action="store_true")
    args = parser.parse_args(argv)

    repo_root = Path.cwd().resolve()
    run_dir = (args.runs_root / args.run_id).resolve()
    reviewer = NineRouterOcrReviewer(ReviewerConfig.from_env()) if args.gemini_review or args.preflight_only else None
    preflight: dict[str, Any] | None = None
    if reviewer is not None:
        preflight = reviewer.preflight()
    if args.preflight_only:
        print(json.dumps(preflight, ensure_ascii=False, indent=2))
        return 0

    config = PaddleConfig(
        device=args.device,
        dpi=args.dpi,
        recognition_batch_size=args.paddle_batch_size,
    )
    started = datetime.now(timezone.utc).isoformat()
    manifest: dict[str, Any] = {
        "schema_version": "ocr-v2-run-v1",
        "run_id": args.run_id,
        "started": started,
        "status": "running",
        "git_commit": _git_commit(repo_root),
        "review_model": reviewer.config.model if reviewer else None,
        "review_base_url": reviewer.config.base_url if reviewer else None,
        "review_preflight": preflight,
        "prompt_version": "traffic-ocr-review-v1" if reviewer else None,
        "paddle_config": asdict(config),
        "review_workers": max(1, args.review_workers),
        "reuse_raw_dir": str(args.reuse_raw_dir.resolve()) if args.reuse_raw_dir else None,
        "package_versions": _package_versions(),
        "documents": [],
    }
    _write_json(run_dir / "run_manifest.json", manifest)

    try:
        pairs = _entries(args, repo_root)
        if not pairs:
            raise RuntimeError("No manifest entries selected")
        for pdf_path, entry in pairs:
            if not pdf_path.is_file():
                raise FileNotFoundError(pdf_path)
            summary = process_pdf_candidate(
                pdf_path=pdf_path,
                entry=entry,
                run_dir=run_dir,
                reviewer=reviewer,
                paddle_config=config,
                max_pages=args.max_pages,
                include_page_images=not args.text_only_review,
                paddle_duel_pages=args.paddle_duel_pages,
                review_workers=args.review_workers,
                reuse_raw_dir=args.reuse_raw_dir,
            )
            manifest["documents"].append(summary)
            _write_json(run_dir / "run_manifest.json", manifest)
    except Exception as exc:
        manifest["status"] = "failed"
        manifest["error_type"] = type(exc).__name__
        manifest["error"] = str(exc)
        manifest["finished"] = datetime.now(timezone.utc).isoformat()
        _write_json(run_dir / "run_manifest.json", manifest)
        raise

    manifest["status"] = "complete"
    manifest["finished"] = datetime.now(timezone.utc).isoformat()
    manifest["pages"] = sum(row["pages"] for row in manifest["documents"])
    manifest["reviewed_pages"] = sum(row["reviewed_pages"] for row in manifest["documents"])
    manifest["review_coverage"] = (
        manifest["reviewed_pages"] / manifest["pages"] if manifest["pages"] else 0.0
    )
    _aggregate_artifacts(run_dir)
    _write_json(run_dir / "run_manifest.json", manifest)
    _write_json(run_dir / "quality_summary.json", {"documents": manifest["documents"]})
    (run_dir / "quality_summary.md").write_text(
        _quality_markdown(manifest["documents"]), encoding="utf-8"
    )
    print(json.dumps({"run_dir": str(run_dir), "status": "complete", "pages": manifest["pages"]}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
