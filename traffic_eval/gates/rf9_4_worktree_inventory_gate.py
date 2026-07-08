"""RF9.4 worktree inventory gate."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from traffic_rag.runtime import external_worktree_cleanup as rf9_4


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--inventory", type=Path, default=rf9_4.DEFAULT_BASE_DIR / "inventory" / "worktree_inventory.json")
    parser.add_argument("--ci", action="store_true")
    args = parser.parse_args(argv)
    report = rf9_4.load_json(args.inventory)
    checks = report.get("checks") or {}
    decision = "inventory_pass" if checks.get("all_visible_paths_classified") is True else "inventory_blocked"
    print(json.dumps({"decision": decision, "report": str(args.inventory)}, sort_keys=True))
    return 1 if args.ci and decision != "inventory_pass" else 0


if __name__ == "__main__":
    raise SystemExit(main())
