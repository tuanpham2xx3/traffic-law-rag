"""CLI: offline ingest PDF to Markdown (corpus v1 manifest or single --pdf)."""

from __future__ import annotations

import argparse
import json
import logging
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import yaml

from traffic_corpus.ingestion.clean import clean_text, format_headings
from traffic_corpus.ingestion.extract import extract_document
from traffic_corpus.ingestion.frontmatter import build_markdown_file
from traffic_corpus.ingestion.render import document_to_markdown
from traffic_corpus.ingestion.safe_ocr_fixer import apply_safe_ocr_fixes
from traffic_corpus.ingestion.vietnamese_ocr_checker import find_ocr_issues, write_ocr_quality_markdown


@dataclass
class ManifestEntry:
    relative_path: str
    doc_id: str
    official_symbol: str
    title: str
    issuer: str
    status: str = "active"
    effective_date: str | None = None
    version_date: str | None = None
    effective_date_verified: bool = False


@dataclass
class RunStats:
    started: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    files: list[dict[str, Any]] = field(default_factory=list)


def load_manifest(path: Path) -> list[ManifestEntry]:
    raw = yaml.safe_load(path.read_text(encoding="utf-8"))
    entries = raw.get("entries") or []
    out: list[ManifestEntry] = []
    for e in entries:
        out.append(
            ManifestEntry(
                relative_path=str(e["relative_path"]),
                doc_id=str(e["doc_id"]),
                official_symbol=str(e.get("official_symbol") or ""),
                title=str(e.get("title") or ""),
                issuer=str(e.get("issuer") or ""),
                status=str(e.get("status") or "active"),
                effective_date=e.get("effective_date"),
                version_date=e.get("version_date"),
                effective_date_verified=bool(e.get("effective_date_verified", False)),
            )
        )
    return out


def _default_repo_root(manifest_path: Path | None) -> Path:
    if manifest_path is not None:
        return manifest_path.resolve().parents[2]
    return Path.cwd()


def process_one_pdf(
    *,
    pdf_path: Path,
    entry: ManifestEntry,
    out_md: Path,
    dry_run: bool,
    ocr_backend: str = "auto",
    mineru_command: str | None = None,
    mineru_work_dir: Path | None = None,
    mineru_timeout_seconds: int = 300,
    tesseract_timeout_seconds: int = 30,
    tesseract_max_pages: int | None = None,
) -> dict[str, Any]:
    record: dict[str, Any] = {
        "source_pdf": str(pdf_path),
        "doc_id": entry.doc_id,
        "status": "skipped",
        "pages": 0,
        "chars": 0,
        "warnings": [],
    }
    if dry_run:
        record["status"] = "dry_run"
        return record

    extracted = extract_document(
        str(pdf_path),
        backend=ocr_backend,
        mineru_command=mineru_command,
        mineru_work_dir=mineru_work_dir,
        mineru_timeout_seconds=mineru_timeout_seconds,
        tesseract_timeout_seconds=tesseract_timeout_seconds,
        tesseract_max_pages=tesseract_max_pages,
    )
    raw_md = document_to_markdown(extracted)
    pages = int(extracted.quality.get("page_count") or 0)
    extract_warnings = list(extracted.warnings)
    cleaned = clean_text(raw_md)
    fixed, ocr_safe_fixes = apply_safe_ocr_fixes(cleaned)
    final_body = format_headings(fixed)
    warnings = list(extract_warnings)
    if ocr_safe_fixes:
        warnings.append(f"ocr_safe_fixes:{sum(fix.count for fix in ocr_safe_fixes)}")
    if not final_body.strip():
        warnings.append("empty_after_clean")
    ocr_issues = find_ocr_issues(
        final_body,
        source_file=str(pdf_path),
        doc_id=entry.doc_id,
        extract_method=extracted.method,
    )

    fm_fields: dict[str, Any] = {
        "doc_id": entry.doc_id,
        "official_symbol": entry.official_symbol or None,
        "title": entry.title or None,
        "issuer": entry.issuer or None,
        "status": entry.status,
        "effective_date": entry.effective_date,
        "version_date": entry.version_date,
        "effective_date_verified": entry.effective_date_verified,
        "source_pdf": str(entry.relative_path).replace("\\", "/"),
        "extract_method": extracted.method,
        "extract_methods": _extract_methods(extracted.method, extract_warnings),
        "page_count": pages,
        "quality_report": "_runs/ocr_quality_report.json",
        "ocr_safe_fix_count": sum(fix.count for fix in ocr_safe_fixes),
        "warnings": warnings,
    }
    doc = build_markdown_file(fm_fields, final_body)
    out_md.parent.mkdir(parents=True, exist_ok=True)
    out_md.write_text(doc, encoding="utf-8")
    record["status"] = "ok" if final_body.strip() else "empty"
    record["pages"] = pages
    record["chars"] = len(final_body)
    record["warnings"] = warnings
    record["extract_method"] = extracted.method
    record["extract_quality"] = extracted.quality
    record["extract_raw_path"] = extracted.raw_path
    record["ocr_safe_fixes"] = [fix.__dict__ for fix in ocr_safe_fixes]
    record["ocr_issues"] = ocr_issues
    return record


def _extract_methods(selected_method: str, warnings: list[str]) -> list[str]:
    methods = ["pdfplumber"]
    if any(w.startswith("mineru_fallback_used") or w.startswith("mineru_") for w in warnings):
        methods.append("mineru")
    if selected_method == "mineru" and "mineru" not in methods:
        methods.append("mineru")
    if selected_method == "tesseract" or any(w.startswith("ocr_fallback_used") for w in warnings):
        if "mineru" not in methods:
            methods.append("mineru")
        methods.append("tesseract")
    if selected_method not in methods:
        methods.append(selected_method)
    return list(dict.fromkeys(methods))


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Ingest law PDFs to preprocessed Markdown.")
    parser.add_argument(
        "--manifest",
        type=Path,
        default=Path("data/laws/corpus_v1_manifest.yaml"),
        help="Path to corpus_v1_manifest.yaml",
    )
    parser.add_argument(
        "--repo-root",
        type=Path,
        default=None,
        help="Repository root (default: two levels above manifest, else cwd)",
    )
    parser.add_argument(
        "--pdf",
        type=Path,
        default=None,
        help="Single PDF path (relative to cwd or absolute); bypasses manifest list",
    )
    parser.add_argument("--doc-id", type=str, default=None, help="With --pdf: doc_id metadata")
    parser.add_argument("--official-symbol", type=str, default=None)
    parser.add_argument("--title", type=str, default=None)
    parser.add_argument("--issuer", type=str, default=None)
    parser.add_argument("--only", dest="only_doc_id", type=str, default=None, help="Filter manifest by doc_id")
    parser.add_argument("--pilot", action="store_true", help="Write under data/laws/preprocessed/_pilot/")
    parser.add_argument("--out-dir", type=Path, default=None, help="Override output base directory")
    parser.add_argument(
        "--runs-dir",
        type=Path,
        default=None,
        help="Override report/raw-output directory (default: data/laws/preprocessed/_runs)",
    )
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument(
        "--ocr-backend",
        choices=("auto", "pdfplumber", "mineru", "tesseract"),
        default="auto",
        help="Extraction backend: auto routes pdfplumber -> MinerU -> Tesseract.",
    )
    parser.add_argument(
        "--mineru-command",
        type=str,
        default=None,
        help="Optional MinerU command template. Supports {pdf} and {out_dir}; runs without a shell.",
    )
    parser.add_argument(
        "--mineru-work-dir",
        type=Path,
        default=None,
        help="Directory for MinerU raw outputs (default: data/laws/preprocessed/_runs/mineru_raw).",
    )
    parser.add_argument(
        "--mineru-timeout-seconds",
        type=int,
        default=300,
        help="Timeout for one MinerU subprocess run.",
    )
    parser.add_argument(
        "--tesseract-timeout-seconds",
        type=int,
        default=30,
        help="Timeout for one Tesseract page OCR call.",
    )
    parser.add_argument(
        "--tesseract-max-pages",
        type=int,
        default=None,
        help="Optional maximum pages to OCR per PDF; mainly for benchmark/smoke runs.",
    )
    parser.add_argument("-v", "--verbose", action="store_true")
    args = parser.parse_args(argv)

    logging.basicConfig(
        level=logging.DEBUG if args.verbose else logging.INFO,
        format="%(levelname)s %(message)s",
    )
    log = logging.getLogger("ingestion")

    if args.repo_root is not None:
        repo_root = args.repo_root.resolve()
    elif args.pdf:
        repo_root = Path.cwd()
    else:
        mpath = (
            args.manifest.resolve()
            if args.manifest.is_absolute()
            else (Path.cwd() / args.manifest).resolve()
        )
        repo_root = _default_repo_root(mpath) if mpath.is_file() else Path.cwd()

    raw_root = repo_root / "data" / "laws" / "raw"
    base_out = args.out_dir or (repo_root / "data" / "laws" / "preprocessed")
    if args.pilot:
        base_out = base_out / "_pilot"
    runs_dir = args.runs_dir or (repo_root / "data" / "laws" / "preprocessed" / "_runs")
    if not runs_dir.is_absolute():
        runs_dir = (repo_root / runs_dir).resolve()
    runs_dir.mkdir(parents=True, exist_ok=True)
    mineru_work_dir = args.mineru_work_dir or (runs_dir / "mineru_raw")

    stats = RunStats()
    entries: list[ManifestEntry] = []

    if args.pdf:
        pdf_arg = args.pdf
        if pdf_arg.is_absolute():
            pdf_path = pdf_arg.resolve()
        else:
            cand_cwd = (Path.cwd() / pdf_arg).resolve()
            cand_root = (repo_root / pdf_arg).resolve()
            if cand_cwd.is_file():
                pdf_path = cand_cwd
            elif cand_root.is_file():
                pdf_path = cand_root
            else:
                pdf_path = cand_cwd
        if not pdf_path.is_file():
            log.error("PDF not found: %s", pdf_path)
            return 2
        try:
            rel_to_root = str(pdf_path.relative_to(repo_root))
        except ValueError:
            rel_to_root = str(pdf_path)
        entry = ManifestEntry(
            relative_path=rel_to_root.replace("\\", "/"),
            doc_id=args.doc_id or "UNKNOWN",
            official_symbol=args.official_symbol or "",
            title=args.title or pdf_path.stem,
            issuer=args.issuer or "",
        )
        entries = [entry]
        pdf_paths = [(pdf_path, entry)]
    else:
        manifest_path = args.manifest if args.manifest.is_absolute() else (repo_root / args.manifest).resolve()
        if not manifest_path.is_file():
            log.error("Manifest not found: %s", manifest_path)
            return 2
        entries = load_manifest(manifest_path)
        if args.only_doc_id:
            entries = [e for e in entries if e.doc_id == args.only_doc_id]
        pdf_paths = []
        for e in entries:
            p = (raw_root / Path(e.relative_path)).resolve()
            pdf_paths.append((p, e))

    for pdf_path, entry in pdf_paths:
        stem = pdf_path.stem
        rel = base_out / entry.doc_id / f"{stem}.md"
        log.info("Processing %s -> %s", pdf_path, rel)
        if not pdf_path.is_file():
            log.warning("Missing PDF, skip: %s", pdf_path)
            stats.files.append(
                {
                    "source_pdf": str(pdf_path),
                    "doc_id": entry.doc_id,
                    "status": "missing_pdf",
                    "warnings": ["file_not_found"],
                }
            )
            continue
        rec = process_one_pdf(
            pdf_path=pdf_path,
            entry=entry,
            out_md=rel,
            dry_run=bool(args.dry_run),
            ocr_backend=args.ocr_backend,
            mineru_command=args.mineru_command,
            mineru_work_dir=mineru_work_dir,
            mineru_timeout_seconds=args.mineru_timeout_seconds,
            tesseract_timeout_seconds=args.tesseract_timeout_seconds,
            tesseract_max_pages=args.tesseract_max_pages,
        )
        stats.files.append(rec)

    stats_path = runs_dir / "_last_ingest_stats.json"
    stats_path.write_text(
        json.dumps({"started": stats.started, "files": stats.files}, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    route_report_path = runs_dir / "ocr_route_report.json"
    route_records = [
        {
            "source_pdf": row.get("source_pdf"),
            "doc_id": row.get("doc_id"),
            "status": row.get("status"),
            "selected_backend": row.get("extract_method"),
            "quality": row.get("extract_quality") or {},
            "raw_path": row.get("extract_raw_path"),
            "warnings": row.get("warnings") or [],
        }
        for row in stats.files
        if row.get("extract_method")
    ]
    route_report_path.write_text(
        json.dumps(
            {
                "schema_version": "ocr-route-report-v1",
                "started": stats.started,
                "requested_backend": args.ocr_backend,
                "mineru_work_dir": str(mineru_work_dir),
                "mineru_timeout_seconds": args.mineru_timeout_seconds,
                "tesseract_timeout_seconds": args.tesseract_timeout_seconds,
                "tesseract_max_pages": args.tesseract_max_pages,
                "files": route_records,
            },
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )
    ocr_issues = [
        issue
        for row in stats.files
        for issue in (row.get("ocr_issues") or [])
        if isinstance(issue, dict)
    ]
    quality_report_path = runs_dir / "ocr_quality_report.json"
    quality_report_path.write_text(
        json.dumps(
            {
                "schema_version": "ocr-quality-report-v1",
                "started": stats.started,
                "issues": ocr_issues,
            },
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )
    quality_report_md_path = runs_dir / "ocr_quality_report.md"
    quality_report_md_path.write_text(write_ocr_quality_markdown(ocr_issues), encoding="utf-8")
    log.info("Wrote stats %s", stats_path)
    log.info("Wrote OCR route report %s", route_report_path)
    log.info("Wrote OCR quality report %s", quality_report_path)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
