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
from traffic_corpus.ingestion.extract import pdf_to_raw_markdown
from traffic_corpus.ingestion.frontmatter import build_markdown_file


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

    raw_md, pages, extract_warnings = pdf_to_raw_markdown(str(pdf_path))
    cleaned = clean_text(raw_md)
    final_body = format_headings(cleaned)
    warnings = list(extract_warnings)
    if not final_body.strip():
        warnings.append("empty_after_clean")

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
        "warnings": warnings,
    }
    doc = build_markdown_file(fm_fields, final_body)
    out_md.parent.mkdir(parents=True, exist_ok=True)
    out_md.write_text(doc, encoding="utf-8")
    record["status"] = "ok" if final_body.strip() else "empty"
    record["pages"] = pages
    record["chars"] = len(final_body)
    record["warnings"] = warnings
    return record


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
    parser.add_argument("--dry-run", action="store_true")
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
    runs_dir = repo_root / "data" / "laws" / "preprocessed" / "_runs"
    runs_dir.mkdir(parents=True, exist_ok=True)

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
        )
        stats.files.append(rec)

    stats_path = runs_dir / "_last_ingest_stats.json"
    stats_path.write_text(
        json.dumps({"started": stats.started, "files": stats.files}, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    log.info("Wrote stats %s", stats_path)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
