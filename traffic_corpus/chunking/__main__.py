"""CLI to build chunks, location lookup, BM25 index, and stats."""

from __future__ import annotations

import argparse
import json
import re
import sys
from collections import Counter
from pathlib import Path

import yaml

from traffic_corpus.chunking.bm25 import build_bm25_index, write_bm25
from traffic_corpus.chunking.lookup import build_lookup
from traffic_corpus.chunking.schema import ChunkStats, doc_role_for
from traffic_corpus.chunking.splitter import chunk_markdown_file
from traffic_corpus.citation_quality import (
    apply_citation_quality,
    load_document_registry,
    load_ocr_corrections,
)
from traffic_corpus.validity import DEFAULT_VALIDITY_METADATA_PATH, apply_validity_metadata, load_validity_metadata


def _load_jsonl(path: Path) -> list[dict]:
    rows = []
    with path.open("r", encoding="utf-8") as f:
        for line in f:
            if line.strip():
                rows.append(json.loads(line))
    return rows


def _write_jsonl_rows(path: Path, rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="\n") as handle:
        for row in rows:
            handle.write(json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n")


def _disambiguate_duplicate_ids(rows: list[dict]) -> list[dict]:
    """Keep the first stable ID and suffix later split-source collisions."""
    totals = Counter(str(row.get("chunk_id") or "") for row in rows)
    seen: Counter[str] = Counter()
    result = []
    for source in rows:
        row = dict(source)
        chunk_id = str(row.get("chunk_id") or "")
        seen[chunk_id] += 1
        if totals[chunk_id] > 1 and seen[chunk_id] > 1:
            source_stem = Path(str(row.get("source_md") or "")).stem
            source_part = source_stem.rsplit("__", 1)[-1] if "__" in source_stem else f"part_{seen[chunk_id]}"
            source_part = re.sub(r"[^a-zA-Z0-9_-]+", "_", source_part).strip("_").lower()
            row["chunk_id"] = f"{chunk_id}::source_{source_part or seen[chunk_id]}"
            row["chunk_id_disambiguated_from"] = chunk_id
        result.append(row)
    if len({str(row.get("chunk_id") or "") for row in result}) != len(result):
        raise ValueError("chunk IDs remain duplicated after source disambiguation")
    return result


def main(argv: list[str] | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description="Build Traffic-RAG corpus v1 chunks and retrieval indexes.")
    parser.add_argument("--input", type=Path, default=Path("data/laws/preprocessed/_pilot"))
    parser.add_argument("--out-dir", type=Path, default=Path("data/laws/chunks"))
    parser.add_argument("--repo-root", type=Path, default=Path.cwd())
    parser.add_argument("--document-registry", type=Path, default=Path("data/laws/metadata/documents.yaml"))
    parser.add_argument("--ocr-corrections", type=Path, default=Path("data/laws/metadata/ocr_corrections.yaml"))
    parser.add_argument(
        "--skip-citation-quality",
        action="store_true",
        help="Skip registry/correction enrichment; useful for OCR benchmark runs with partial or broken parses.",
    )
    parser.add_argument(
        "--skip-validity-metadata",
        action="store_true",
        help="Skip validity enrichment; useful for isolated benchmark artifacts.",
    )
    parser.add_argument(
        "--validity-metadata",
        type=Path,
        default=DEFAULT_VALIDITY_METADATA_PATH,
        help="Path to validity metadata overrides to apply.",
    )
    args = parser.parse_args(argv)

    input_dir = args.input
    out_dir = args.out_dir
    chunks_path = out_dir / "corpus_v1_chunks.jsonl"
    lookup_path = out_dir / "corpus_v1_lookup.json"
    bm25_path = out_dir / "corpus_v1_bm25.json"
    stats_path = out_dir / "corpus_v1_stats.json"
    validity_manifest_path = out_dir / "corpus_v1_validity_manifest.yaml"

    stats = ChunkStats()
    all_chunks = []
    md_files = sorted(input_dir.rglob("*.md"))
    stats.files = len(md_files)
    for md_file in md_files:
        chunks, warnings, article_count = chunk_markdown_file(md_file, repo_root=args.repo_root)
        stats.warnings.extend(warnings)
        if chunks:
            doc_id = chunks[0].doc_id
            stats.articles_by_doc_id[doc_id] = stats.articles_by_doc_id.get(doc_id, 0) + article_count
        for chunk in chunks:
            stats.add_chunk(chunk)
        all_chunks.extend(chunks)

    chunk_rows = _disambiguate_duplicate_ids([chunk.as_dict() for chunk in all_chunks])
    if not args.skip_citation_quality:
        chunk_rows = apply_citation_quality(
            chunk_rows,
            load_document_registry(args.document_registry),
            load_ocr_corrections(args.ocr_corrections),
        )
    for row in chunk_rows:
        row["doc_role"] = doc_role_for(row["doc_id"])
    validity_metadata = {} if args.skip_validity_metadata else load_validity_metadata(args.validity_metadata)
    if not args.skip_validity_metadata:
        chunk_rows = apply_validity_metadata(chunk_rows, validity_metadata, validate_references=True)
    _write_jsonl_rows(chunks_path, chunk_rows)
    lookup = build_lookup(chunk_rows)
    lookup_path.parent.mkdir(parents=True, exist_ok=True)
    lookup_path.write_text(json.dumps(lookup, ensure_ascii=False, indent=2, sort_keys=True), encoding="utf-8")
    write_bm25(bm25_path, build_bm25_index(chunk_rows))
    stats_path.write_text(json.dumps(stats.as_dict(), ensure_ascii=False, indent=2, sort_keys=True), encoding="utf-8")
    validity_manifest_path.write_text(
        yaml.safe_dump(
            {
                "schema_version": "corpus-v1-validity-manifest",
                "chunk_rows": len(chunk_rows),
                "unique_chunk_ids": len({row["chunk_id"] for row in chunk_rows}),
                "verified_chunks": sum(row.get("effective_date_verified") is True for row in chunk_rows),
                "unverified_chunks": sum(row.get("effective_date_verified") is False for row in chunk_rows),
                "documents": validity_metadata.get("documents") or {},
                "citation_quality_skipped": bool(args.skip_citation_quality),
                "validity_metadata_skipped": bool(args.skip_validity_metadata),
            },
            allow_unicode=True,
            sort_keys=False,
        ),
        encoding="utf-8",
    )
    print(json.dumps({"chunks": len(all_chunks), "files": len(md_files), "out_dir": str(out_dir)}, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
