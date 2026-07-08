"""RF9 Graphiti sidecar parity gate."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from traffic_rag.runtime import graphiti_sidecar_experiment as rf9


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out-dir", type=Path, default=Path("data/laws/eval/rf9/parity_eval"))
    parser.add_argument("--control-route", default="langgraph_scenario_candidate")
    parser.add_argument("--candidate-route", default="langgraph_graphiti_sidecar_candidate")
    parser.add_argument("--ci", action="store_true")
    args = parser.parse_args(argv)
    rf9.materialize_rf9(args.out_dir.parent)
    report = rf9.load_json(args.out_dir / "parity_report.json")
    print(json.dumps({"decision": report.get("decision"), "report": str(args.out_dir / "parity_report.json")}, ensure_ascii=False, sort_keys=True))
    route_ok = args.control_route == "langgraph_scenario_candidate" and args.candidate_route == "langgraph_graphiti_sidecar_candidate"
    return 1 if args.ci and (report.get("decision") != "graphiti_parity_pass" or not route_ok) else 0


if __name__ == "__main__":
    raise SystemExit(main())
