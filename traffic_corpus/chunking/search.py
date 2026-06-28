"""BM25 search CLI."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from traffic_corpus.chunking.bm25 import search


def main(argv: list[str] | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description="Search corpus_v1_bm25.json")
    parser.add_argument("--index", type=Path, default=Path("data/laws/chunks/corpus_v1_bm25.json"))
    parser.add_argument("--query", required=True)
    parser.add_argument("--top-k", type=int, default=10)
    parser.add_argument("--doc-id", default=None)
    parser.add_argument("--topic", default=None)
    parser.add_argument("--doc-role", default=None)
    args = parser.parse_args(argv)
    index = json.loads(args.index.read_text(encoding="utf-8"))
    results = search(index, args.query, top_k=args.top_k, doc_id=args.doc_id, topic=args.topic, doc_role=args.doc_role)
    print(json.dumps({"query": args.query, "results": results}, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
