"""Filter prior answer rows to the current insufficient-context Gold split."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys
from typing import Any

import yaml

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from scripts.run_gold_scale_answer_9router import acknowledges_insufficient_context
from traffic_rag.eval_ablation.answer_benchmark import summarize, write_artifacts


def load_jsonl(path: Path) -> list[dict[str, Any]]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def rescore_rows(rows: list[dict[str, Any]], selected_ids: set[str]) -> list[dict[str, Any]]:
    rescored = []
    for row in rows:
        if str(row.get("case_id")) not in selected_ids:
            continue
        rescored.append({
            **row,
            "acknowledges_insufficient_context": acknowledges_insufficient_context(row.get("answer", "")),
        })
    return rescored


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--gold", type=Path, required=True)
    parser.add_argument("--base", type=Path, required=True)
    parser.add_argument("--out-dir", type=Path, required=True)
    args = parser.parse_args(argv)

    gold = yaml.safe_load(args.gold.read_text(encoding="utf-8")) or {}
    selected_ids = {
        str(case["id"]) for case in gold.get("cases") or [] if case.get("answerable") is False
    }
    rows = rescore_rows(load_jsonl(args.base), selected_ids)
    if {str(row["case_id"]) for row in rows} != selected_ids:
        missing = sorted(selected_ids - {str(row["case_id"]) for row in rows})
        raise ValueError(f"Base results do not cover current insufficient-context split: {missing}")

    summary = summarize(rows)
    summary["insufficient_context_ack_rate"] = (
        sum(bool(row["acknowledges_insufficient_context"]) for row in rows) / len(rows) if rows else 0.0
    )
    report = {
        "campaign": "gold_scale_150_insufficient_context_rescore",
        "mode": "local_filter_and_rule_rescore_no_api",
        "decision": "dev_benchmark_complete",
        "retrieval_control": "B_parser_only_router_guard",
        "model_id": "ag/gemini-3-flash",
        "inputs": {
            "gold": str(args.gold),
            "base_results": str(args.base),
            "selected_case_count": len(rows),
            "prompt_variant": "gemini_answer_fact_slot_planner_v4_insufficient_context",
        },
        "summary": summary,
    }
    write_artifacts(args.out_dir, report, rows)
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
