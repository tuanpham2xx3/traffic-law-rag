"""Benchmark the existing location-lock + BM25 retrieval policy on RF2 Gold."""

from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from pathlib import Path
from typing import Any

import yaml

# Prefer the checked-out retrieval code over a globally installed editable copy
# when the benchmark is launched as ``py scripts/...``.
REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from traffic_corpus.chunking.bm25 import build_bm25_index, parse_legal_location, search


def load_jsonl(path: Path) -> list[dict[str, Any]]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Evaluate location-lock + BM25 on RF2 answerable Gold")
    parser.add_argument("--gold", type=Path, default=Path("data/laws/workspace_v2/eval/rf2_primary_benchmark_view/answerable.yaml"))
    parser.add_argument("--chunks", type=Path, default=Path("data/laws/workspace_v2/build/gold_audit_20260916/candidate/corpus_v1_chunks.jsonl"))
    parser.add_argument("--out", type=Path, default=Path("data/laws/workspace_v2/eval/rf2_primary_location_bm25_20260916"))
    args = parser.parse_args(argv)
    cases = (yaml.safe_load(args.gold.read_text(encoding="utf-8")) or {}).get("cases") or []
    chunks = load_jsonl(args.chunks)
    index = build_bm25_index(chunks, text_mode="enriched_text_lite")
    rows = []
    for case in cases:
        question = str(case["question"])
        location = parse_legal_location(question)
        parsed = location.get("parsed_location") or {}
        locked = bool(location.get("lockable"))
        results = search(index, question, top_k=10, query_strategy="normalized_rerank", **parsed) if locked else search(index, question, top_k=10, query_strategy="normalized_rerank")
        found = [str(row["chunk_id"]) for row in results]
        expected = [str(value) for value in case.get("relevant_chunk_ids") or []]
        rows.append({"id": case["id"], "mode": "location_lock" if locked else "bm25", "parsed_location": parsed if locked else None, "expected_chunk_ids": expected, "retrieved_chunk_ids": found, "passed": bool(set(expected) & set(found))})
    metrics = {"cases": len(rows), "passed": sum(row["passed"] for row in rows), "recall_at_10": sum(row["passed"] for row in rows) / len(rows) if rows else 0, "by_mode": {}}
    for mode in {row["mode"] for row in rows}:
        subset = [row for row in rows if row["mode"] == mode]
        metrics["by_mode"][mode] = {"cases": len(subset), "passed": sum(row["passed"] for row in subset), "recall_at_10": sum(row["passed"] for row in subset) / len(subset) if subset else 0}
    args.out.mkdir(parents=True, exist_ok=True)
    (args.out / "report.json").write_text(json.dumps({"metrics": metrics, "results": rows}, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    failures = [row for row in rows if not row["passed"]]
    (args.out / "failures.jsonl").write_text("".join(json.dumps(row, ensure_ascii=False) + "\n" for row in failures), encoding="utf-8")
    print(json.dumps(metrics, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
