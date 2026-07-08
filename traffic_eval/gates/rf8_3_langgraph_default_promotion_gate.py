"""RF8.3 Stage B explicit LangGraph default-promotion gate."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from traffic_rag.runtime import langgraph_rollout_bundle as bundle


DEFAULT_REPORT = Path("data/laws/eval/rf8_3/promotion/decision/report.json")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--report", type=Path, default=DEFAULT_REPORT)
    parser.add_argument("--materialize-bundle", action="store_true")
    parser.add_argument("--ci", action="store_true")
    parser.add_argument("--require-promoted", action="store_true")
    args = parser.parse_args(argv)
    if args.materialize_bundle:
        bundle.materialize_bundle()
    report = bundle.load_json(args.report)
    print(json.dumps({"decision": report.get("decision"), "report": str(args.report)}, ensure_ascii=False, sort_keys=True))
    if args.require_promoted and report.get("decision") != bundle.STAGE_B_PROMOTED:
        return 1
    return 1 if args.ci and report.get("decision") in {bundle.STAGE_B_BLOCKED, bundle.STAGE_B_ROLLBACK} else 0


if __name__ == "__main__":
    raise SystemExit(main())
