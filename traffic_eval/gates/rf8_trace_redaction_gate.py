"""RF8 LangGraph trace redaction gate."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from traffic_eval.gates.rf6_pre_promotion_gate import write_json, write_jsonl
from traffic_rag.orchestration.langgraph_trace import read_jsonl, validate_trace_rows


DEFAULT_TRACE = Path("data/laws/eval/rf8/graph_runtime/graph_trace_sample.jsonl")
DEFAULT_OUT_DIR = Path("data/laws/eval/rf8/trace_redaction")
DECISION_PASS = "rf8_trace_redaction_pass"
DECISION_BLOCKED = "rf8_trace_redaction_blocked"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--trace", type=Path, default=DEFAULT_TRACE)
    parser.add_argument("--out-dir", type=Path, default=DEFAULT_OUT_DIR)
    parser.add_argument("--ci", action="store_true")
    args = parser.parse_args(argv)
    validation = validate_trace_rows(read_jsonl(args.trace))
    checks = {
        "trace_schema_valid": validation["trace_schema_valid"],
        "trace_redaction_violation_count_zero": validation["trace_redaction_violation_count"] == 0,
        "no_raw_query_in_trace": validation["no_raw_query_in_trace"],
        "no_raw_chunk_in_trace": validation["no_raw_chunk_in_trace"],
    }
    report = {
        "campaign": "RF8",
        "gate": "rf8_trace_redaction",
        "decision": DECISION_PASS if all(checks.values()) else DECISION_BLOCKED,
        "checks": checks,
        "metrics": {"trace_redaction_violation_count": validation["trace_redaction_violation_count"]},
        "failures": validation["failures"],
    }
    write_json(args.out_dir / "trace_redaction_report.json", report)
    write_jsonl(args.out_dir / "trace_redaction_failures.jsonl", report["failures"])
    print(json.dumps({"decision": report["decision"], "out_dir": str(args.out_dir)}, ensure_ascii=False, sort_keys=True))
    return 1 if args.ci and report["decision"] == DECISION_BLOCKED else 0


if __name__ == "__main__":
    raise SystemExit(main())
