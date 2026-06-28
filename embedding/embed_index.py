"""Precompute the local E5 embedding cache."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from traffic_eval.retrieval.embedding_vector_ablation import (
    DEFAULT_E5_BATCH_SIZE,
    DEFAULT_E5_CACHE_DIR,
    DEFAULT_E5_MAX_SEQ_LENGTH,
    DEFAULT_E5_MODEL,
    DEFAULT_E5_MODEL_CACHE_DIR,
    E5BuildConfig,
    build_sentence_transformer_retriever,
)
from traffic_eval.retrieval.ablation import load_jsonl


def main(argv: list[str] | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description="Build the multilingual E5 cache for corpus_v1 chunks.")
    parser.add_argument("--chunks", type=Path, default=Path("data/laws/chunks/corpus_v1_chunks.jsonl"))
    parser.add_argument("--model", default=DEFAULT_E5_MODEL)
    parser.add_argument("--cache-dir", type=Path, default=DEFAULT_E5_CACHE_DIR)
    parser.add_argument("--model-cache-dir", type=Path, default=DEFAULT_E5_MODEL_CACHE_DIR)
    parser.add_argument("--batch-size", type=int, default=DEFAULT_E5_BATCH_SIZE)
    parser.add_argument("--max-seq-length", type=int, default=DEFAULT_E5_MAX_SEQ_LENGTH)
    parser.add_argument("--device", default=None, help="Optional SentenceTransformer device, for example cuda or cpu.")
    parser.add_argument("--local-files-only", action="store_true")
    parser.add_argument("--force-rebuild", action="store_true")
    parser.add_argument("--no-progress", action="store_true")
    args = parser.parse_args(argv)

    chunks = load_jsonl(args.chunks)
    config = E5BuildConfig(
        model_name=args.model,
        cache_dir=args.cache_dir,
        model_cache_dir=args.model_cache_dir,
        batch_size=args.batch_size,
        max_seq_length=args.max_seq_length,
        device=args.device,
        local_files_only=args.local_files_only,
        force_rebuild=args.force_rebuild,
        show_progress_bar=not args.no_progress,
    )
    retriever = build_sentence_transformer_retriever(chunks, config=config)
    print(
        json.dumps(
            {
                "chunks": len(chunks),
                "method": retriever.method,
                "stats": retriever.stats.__dict__,
            },
            ensure_ascii=False,
            indent=2,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
