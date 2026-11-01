from __future__ import annotations

import argparse
import hashlib
import json
from collections import Counter
from pathlib import Path
from typing import Iterable


ROOT = Path(__file__).resolve().parents[2]
DEFAULT_QUEUE = ROOT / "reports/question-pool-source-universe-reconciliation-v1/train-candidate-review-queue-v1.jsonl"
DEFAULT_OUTPUT = ROOT / "reports/question-pool-train-v1-fast-lane"
BATCH_SIZE = 10
SCOPE_SIZE = 120
CHECKPOINTS = [20, 60, 120]
THROUGHPUT_GATE_AFTER = 20
MINIMUM_THROUGHPUT = 15


def load_jsonl(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def _sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def build_controller(source_rows: Iterable[dict]) -> list[dict]:
    source_rows = list(source_rows)
    for row in source_rows:
        if not isinstance(row.get("bounded_silver_match"), bool):
            raise ValueError(f"bounded_silver_match_must_be_boolean:{row.get('source_unit_id')}")

    selected = [
        row
        for row in source_rows
        if row.get("candidate_kind") == "substantive_body_candidate"
        and row.get("bounded_silver_match") is False
    ]
    selected.sort(key=lambda row: (str(row.get("canonical_family")), row["source_unit_id"]))
    if len(selected) != SCOPE_SIZE:
        raise ValueError(f"fast_lane_scope_changed:expected={SCOPE_SIZE}:observed={len(selected)}")
    if len({row["source_unit_id"] for row in selected}) != SCOPE_SIZE:
        raise ValueError("duplicate_fast_lane_source_unit_id")

    controller = []
    for index, source in enumerate(selected, start=1):
        batch_number = (index - 1) // BATCH_SIZE + 1
        controller.append(
            {
                "schema": "question-pool-train-v1-controller-v1",
                "ordinal": index,
                "batch_id": f"fast-lane-{batch_number:03d}",
                "source_unit_id": source["source_unit_id"],
                "canonical_family": source.get("canonical_family"),
                "body_sha256": source["body_sha256"],
                "source_candidate_kind": source["candidate_kind"],
                "bounded_silver_match": False,
                "source_chunk_ids": source.get("chunk_ids", []),
                "source_groups": source.get("source_groups", []),
                "claimed_splits": source.get("claimed_splits", []),
                "source_records": source.get("source_records", []),
                "text": source.get("text", ""),
                "state": "pending",
                "train_admitted": False,
                "provider_calls": 0,
            }
        )
    return controller


def summarize_controller(rows: Iterable[dict]) -> dict:
    rows = list(rows)
    states = Counter(row.get("state") for row in rows)
    verified = states.get("verified", 0) + states.get("admitted", 0) + states.get("blocked", 0)
    return {
        "schema": "question-pool-train-v1-fast-lane-summary-v1",
        "status": "PENDING",
        "scope_body_count": len(rows),
        "verified_body_count": verified,
        "progress_percent": round(100 * verified / len(rows), 2) if rows else 0.0,
        "state_counts": dict(sorted(states.items())),
        "batch_size": BATCH_SIZE,
        "batch_count": len({row["batch_id"] for row in rows}),
        "checkpoint_targets": CHECKPOINTS,
        "throughput_gate_after_verified": THROUGHPUT_GATE_AFTER,
        "minimum_throughput_bodies_per_hour": MINIMUM_THROUGHPUT,
        "progress_denominator": "verified_body_count / 120 fast-lane substantive bodies",
        "provider_calls": 0,
        "train_ready": False,
    }


def write_jsonl(path: Path, rows: Iterable[dict]) -> None:
    path.write_text("".join(json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n" for row in rows), encoding="utf-8")


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--queue", type=Path, default=DEFAULT_QUEUE)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)

    source_bytes = args.queue.read_bytes()
    controller = build_controller(load_jsonl(args.queue))
    summary = summarize_controller(controller)
    summary["source_queue"] = args.queue.relative_to(ROOT).as_posix() if args.queue.is_relative_to(ROOT) else str(args.queue)
    summary["source_queue_sha256"] = _sha256(source_bytes)
    write_jsonl(args.output / "controller-v1.jsonl", controller)
    (args.output / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
