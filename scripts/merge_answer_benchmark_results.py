"""Merge a base answer benchmark with targeted reruns by case ID."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

from traffic_rag.eval_ablation.answer_benchmark import summarize, write_artifacts


def load_jsonl(path: Path) -> list[dict[str, Any]]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def merge_rows(base: list[dict[str, Any]], *retries: list[dict[str, Any]]) -> list[dict[str, Any]]:
    replacements = {str(row["case_id"]): row for rows in retries for row in rows}
    return [replacements.get(str(row["case_id"]), row) for row in base]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base", type=Path, required=True)
    parser.add_argument("--retry", type=Path, action="append", default=[])
    parser.add_argument("--out-dir", type=Path, required=True)
    args = parser.parse_args(argv)

    rows = merge_rows(load_jsonl(args.base), *(load_jsonl(path) for path in args.retry))
    report = {
        "campaign": "gold_scale_150_answer_dev_reconciled",
        "mode": "answer_generation_targeted_rerun_merge",
        "decision": "dev_benchmark_complete",
        "retrieval_control": "B_parser_only_router_guard",
        "model_id": "ag/gemini-3-flash",
        "inputs": {
            "base_results": str(args.base),
            "retry_results": [str(path) for path in args.retry],
            "selected_case_count": len(rows),
            "prompt_variant": "gemini_answer_fact_slot_planner_v4_structural_evidence_pack",
        },
        "summary": summarize(rows),
    }
    write_artifacts(args.out_dir, report, rows)
    print(json.dumps(report["summary"], ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
