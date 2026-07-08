"""RF8.4 production adapter regression gate."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from traffic_rag.runtime import langgraph_production_adapter as adapter


DEFAULT_REPORT = Path("data/laws/eval/rf8_4/regression/decision/report.json")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--report", type=Path, default=DEFAULT_REPORT)
    parser.add_argument("--materialize-adapter", action="store_true")
    parser.add_argument("--ci", action="store_true")
    parser.add_argument("--require-pass", action="store_true")
    args = parser.parse_args(argv)
    if args.materialize_adapter:
        adapter.materialize_rf8_4()
    report = adapter.load_json(args.report)
    print(json.dumps({"decision": report.get("decision"), "report": str(args.report)}, ensure_ascii=False, sort_keys=True))
    if args.require_pass and report.get("decision") != "adapter_regression_pass":
        return 1
    return 1 if args.ci and str(report.get("decision", "")).endswith("blocked") else 0


if __name__ == "__main__":
    raise SystemExit(main())
