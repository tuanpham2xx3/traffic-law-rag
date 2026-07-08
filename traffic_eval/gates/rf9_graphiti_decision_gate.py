"""RF9 final Graphiti sidecar decision gate."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from traffic_rag.runtime import graphiti_sidecar_experiment as rf9


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out-dir", type=Path, default=Path("data/laws/eval/rf9/decision"))
    parser.add_argument("--rf8-4-manifest", type=Path)
    parser.add_argument("--rf8-4-snapshot", type=Path)
    parser.add_argument("--schema-contract", type=Path)
    parser.add_argument("--route-policy", type=Path)
    parser.add_argument("--graph-build-report", type=Path)
    parser.add_argument("--graph-provenance-report", type=Path)
    parser.add_argument("--smoke-report", type=Path)
    parser.add_argument("--trace-redaction-report", type=Path)
    parser.add_argument("--parity-report", type=Path)
    parser.add_argument("--regression-report", type=Path)
    parser.add_argument("--ci", action="store_true")
    args = parser.parse_args(argv)
    rf9.materialize_rf9(args.out_dir.parent)
    report = rf9.load_json(args.out_dir / "report.json")
    print(json.dumps({"decision": report.get("decision"), "report": str(args.out_dir / "report.json")}, ensure_ascii=False, sort_keys=True))
    return 1 if args.ci and report.get("decision") == rf9.GRAPHITI_BLOCKED else 0


if __name__ == "__main__":
    raise SystemExit(main())
