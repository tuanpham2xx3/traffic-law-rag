"""CLI to build chunks, location lookup, BM25 index, and stats."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from traffic_corpus.chunking.bm25 import build_bm25_index, write_bm25
from traffic_corpus.chunking.lookup import build_lookup
from traffic_corpus.chunking.schema import ChunkStats, doc_role_for
from traffic_corpus.chunking.splitter import chunk_markdown_file, write_jsonl


def _load_jsonl(path: Path) -> list[dict]:
    rows = []
    with path.open("r", encoding="utf-8") as f:
        for line in f:
            if line.strip():
                rows.append(json.loads(line))
    return rows


def main(argv: list[str] | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description="Build Traffic-RAG corpus v1 chunks and retrieval indexes.")
    parser.add_argument("--input", type=Path, default=Path("data/laws/preprocessed/_pilot"))
    parser.add_argument("--out-dir", type=Path, default=Path("data/laws/chunks"))
    parser.add_argument("--repo-root", type=Path, default=Path.cwd())
    args = parser.parse_args(argv)

    input_dir = args.input
    out_dir = args.out_dir
    chunks_path = out_dir / "corpus_v1_chunks.jsonl"
    lookup_path = out_dir / "corpus_v1_lookup.json"
    bm25_path = out_dir / "corpus_v1_bm25.json"
    stats_path = out_dir / "corpus_v1_stats.json"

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

    write_jsonl(chunks_path, all_chunks)
    chunk_rows = _load_jsonl(chunks_path)
    for row in chunk_rows:
        row["doc_role"] = doc_role_for(row["doc_id"])
    lookup = build_lookup(chunk_rows)
    lookup_path.parent.mkdir(parents=True, exist_ok=True)
    lookup_path.write_text(json.dumps(lookup, ensure_ascii=False, indent=2, sort_keys=True), encoding="utf-8")
    write_bm25(bm25_path, build_bm25_index(chunk_rows))
    stats_path.write_text(json.dumps(stats.as_dict(), ensure_ascii=False, indent=2, sort_keys=True), encoding="utf-8")
    print(json.dumps({"chunks": len(all_chunks), "files": len(md_files), "out_dir": str(out_dir)}, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
