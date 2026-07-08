"""RF9.1 Graphiti production sidecar attach gate."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from traffic_rag.runtime import graphiti_sidecar_bundle as bundle


DEFAULT_REPORT = Path("data/laws/eval/rf9_1/production_attach/decision/report.json")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base-dir", type=Path, default=Path("data/laws/eval/rf9_1"))
    parser.add_argument("--report", type=Path, default=DEFAULT_REPORT)
    parser.add_argument("--materialize-bundle", action="store_true")
    parser.add_argument("--ci", action="store_true")
    parser.add_argument("--require-attached", action="store_true")
    args = parser.parse_args(argv)
    if args.materialize_bundle:
        bundle.materialize_bundle(args.base_dir)
    report = bundle.load_json(args.report)
    print(json.dumps({"decision": report.get("decision"), "report": str(args.report)}, ensure_ascii=False, sort_keys=True))
    if args.require_attached and report.get("decision") != bundle.STAGE_D_ATTACHED:
        return 1
    return 1 if args.ci and report.get("decision") in {bundle.STAGE_D_BLOCKED, bundle.STAGE_D_ROLLBACK} else 0


if __name__ == "__main__":
    raise SystemExit(main())
