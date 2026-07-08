"""RF9.3 release checkpoint gate."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from traffic_rag.runtime import release_cleanup as rf9_3


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--checkpoint", type=Path, default=rf9_3.DEFAULT_BASE_DIR / "checkpoint" / "commit_report.json")
    parser.add_argument("--ci", action="store_true")
    args = parser.parse_args(argv)
    report = rf9_3.load_json(args.checkpoint)
    checks = report.get("checks") or {}
    decision = "checkpoint_pass" if all(checks.values()) else "checkpoint_blocked"
    print(json.dumps({"decision": decision, "report": str(args.checkpoint)}, sort_keys=True))
    return 1 if args.ci and decision != "checkpoint_pass" else 0


if __name__ == "__main__":
    raise SystemExit(main())
