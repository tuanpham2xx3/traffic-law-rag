"""Build a target-blind corpus from the pinned full 37-source Markdown bundle.

This corpus uses the project's ordinary legal Markdown splitter. It deliberately
does not index answer-unit snippets or evaluation-authored evidence windows.
"""
from __future__ import annotations

import json
from collections import Counter
from pathlib import Path

from traffic_corpus.chunking.splitter import _enrich, _hash, chunk_markdown_file
from tools.data.all33_answer_units import ROOT, load_jsonl, sha_bytes, write_stage


SOURCE_ROOT = ROOT / "data/laws/unified37/v1"
SOURCE_BUNDLE = ROOT / "reports/missing12-source-revision-bundle-v2"
REGISTRY = SOURCE_BUNDLE / "source-files.jsonl"
OUT = ROOT / "reports/train432-pretrain-v3/05-independent-eval-corpus-v2"


def build_chunks(source_root: Path, registry_path: Path) -> tuple[list[dict], dict]:
    sources = load_jsonl(registry_path)
    if len(sources) != 37 or len({r["instrument_id"] for r in sources}) != 33:
        raise ValueError("pinned_source_inventory_mismatch")
    chunks: list[dict] = []
    source_chunks = Counter()
    warnings: list[dict] = []
    seen_ids: set[str] = set()
    for source in sources:
        source_path = Path(source["markdown_path"])
        if not source_path.is_absolute():
            source_path = source_root / source_path
        source_path = source_path.resolve()
        raw = source_path.read_bytes()
        if sha_bytes(raw) != source["markdown_sha256"]:
            raise ValueError(f"source_hash_mismatch:{source['source_id']}")
        extracted, source_warnings, _ = chunk_markdown_file(source_path, repo_root=ROOT)
        warnings.extend({"source_id": source["source_id"], "warning": w} for w in source_warnings)
        for chunk in extracted:
            row = chunk.as_dict()
            original_doc_id = row["doc_id"]
            canonical_doc_id = source["instrument_id"]
            row["source_doc_id"] = original_doc_id
            row["doc_id"] = canonical_doc_id
            row["source_id"] = source["source_id"]
            row["source_file_sha256"] = source["markdown_sha256"]
            row["source_pdf_bindings"] = source["pdf_bindings"]
            row["article_path"] = chunk.article_path.as_dict()
            # The runtime uses enriched text for BM25-lite. Rebuild its metadata
            # after normalizing multipart sources to their canonical instrument.
            meta = {"doc_id": canonical_doc_id, "official_symbol": row.get("official_symbol"), "title": row.get("title")}
            row["enriched_text"] = _enrich(meta, chunk.article_path, row["text"])
            row["source_chunk_content_hash"] = row["content_hash"]
            row["content_hash"] = _hash(canonical_doc_id, chunk.article_path, row["text"])
            if row["chunk_id"] in seen_ids:
                raise ValueError(f"duplicate_chunk_id:{row['chunk_id']}")
            seen_ids.add(row["chunk_id"])
            chunks.append(row)
            source_chunks[source["source_id"]] += 1
    summary = {
        "schema": "train432-independent-full-source-corpus-v2",
        "source_files": len(sources),
        "instruments": len({r["instrument_id"] for r in sources}),
        "source_bundle": str(SOURCE_BUNDLE.relative_to(ROOT)),
        "source_bundle_gate": "CORRECTED_SOURCE_BUNDLE_FACT_SPLIT_REVIEW_PENDING",
        "source_bundle_semantic_approval": "pending; use here only as a hash-pinned source snapshot",
        "chunks": len(chunks),
        "chunks_by_instrument": dict(sorted(Counter(r["doc_id"] for r in chunks).items())),
        "chunks_by_source": dict(sorted(source_chunks.items())),
        "warnings": warnings,
        "target_derived_windows": 0,
        "answer_unit_snippets_injected": 0,
        "chunking": "traffic_corpus.chunking.splitter.chunk_markdown_file; canonical doc_id normalization only",
        "current_law_certified": False,
        "train_admitted": False,
    }
    return chunks, summary


def main() -> None:
    if OUT.exists():
        raise ValueError(f"immutable_output_exists:{OUT}")
    rows, summary = build_chunks(SOURCE_ROOT, REGISTRY)
    if len(rows) < 10_000 or any(not r.get("text") for r in rows):
        raise ValueError("full_corpus_chunk_integrity_failed")
    forbidden = ("reviewed-eval-window::", "source-unit::")
    if any(any(r["chunk_id"].startswith(prefix) for prefix in forbidden) for r in rows):
        raise ValueError("target_or_answer_unit_chunk_injection_detected")
    write_stage(
        OUT,
        {"chunks.jsonl": rows, "summary.json": summary},
        schema="train432-independent-full-source-corpus-v2",
        inputs=[SOURCE_BUNDLE / "manifest.json", REGISTRY, Path(__file__),
                ROOT / "traffic_corpus/chunking/splitter.py", ROOT / "traffic_corpus/chunking/parser.py",
                ROOT / "traffic_corpus/chunking/bm25.py", ROOT / "traffic_rag/runtime/retriever.py"],
        passed=True,
    )
    print(json.dumps({k: summary[k] for k in ("source_files", "instruments", "chunks", "target_derived_windows", "answer_unit_snippets_injected")}, ensure_ascii=False))


if __name__ == "__main__":
    main()
