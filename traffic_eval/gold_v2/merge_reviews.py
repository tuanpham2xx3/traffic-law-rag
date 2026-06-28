"""Merge independent batch review artifacts into the canonical review log."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import yaml

from traffic_eval.gold_v2.core import load_yaml


def merge_review_batches(canonical: dict, batches: list[dict]) -> dict:
    reviews = canonical.setdefault("reviews", [])
    seen = {(str(row.get("case_id")), str(row.get("role")), str(row.get("reviewer")), str(row.get("verdict"))) for row in reviews}
    for batch in batches:
        for row in batch.get("records") or batch.get("reviews") or []:
            item = dict(row)
            batch_meta = {key: value for key, value in batch.items() if key not in {"records", "reviews"}}
            batch_marker = json.dumps(batch_meta, ensure_ascii=False).casefold()
            if not item.get("role"):
                row_marker = json.dumps(item, ensure_ascii=False).casefold()
                if "a3" in row_marker or "devils" in row_marker or "a3" in batch_marker or "advers" in batch_marker:
                    item["role"] = "devils_advocate"
                elif "verifier" in item or "claims" in item or "a4" in row_marker or "source" in row_marker or "a4" in batch_marker:
                    item["role"] = "source_verifier"
                else:
                    raise ValueError(f"cannot infer review role for {item.get('case_id')}")
            if not item.get("reviewer"):
                item["reviewer"] = item.get("verifier") or batch.get("reviewer") or batch.get("review_batch") or "batch-reviewer"
            item.setdefault("timestamp", batch.get("reviewed_at") or "2026-06-24")
            key = (str(item.get("case_id")), str(item.get("role")), str(item.get("reviewer")), str(item.get("verdict")))
            if key not in seen:
                reviews.append(item)
                seen.add(key)
    return canonical


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--canonical", type=Path, default=Path("evals/gold/review-log.yaml"))
    parser.add_argument("batches", type=Path, nargs="+")
    args = parser.parse_args()
    merged = merge_review_batches(load_yaml(args.canonical), [load_yaml(path) for path in args.batches])
    args.canonical.write_text(yaml.safe_dump(merged, allow_unicode=True, sort_keys=False), encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
