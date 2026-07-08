"""RF9.4 cleanup action gate."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from traffic_rag.runtime import external_worktree_cleanup as rf9_4


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--plan", type=Path, default=rf9_4.DEFAULT_BASE_DIR / "cleanup" / "cleanup_action_plan.json")
    parser.add_argument("--ci", action="store_true")
    args = parser.parse_args(argv)
    report = rf9_4.load_json(args.plan)
    checks = report.get("checks") or {}
    decision = "cleanup_plan_pass" if all(checks.values()) else "cleanup_plan_blocked"
    print(json.dumps({"decision": decision, "report": str(args.plan)}, sort_keys=True))
    return 1 if args.ci and decision != "cleanup_plan_pass" else 0


if __name__ == "__main__":
    raise SystemExit(main())
