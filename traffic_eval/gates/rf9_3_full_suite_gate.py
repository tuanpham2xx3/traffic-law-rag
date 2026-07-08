"""RF9.3 full-suite verification gate."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from traffic_rag.runtime import release_cleanup as rf9_3


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--status", type=Path, default=rf9_3.DEFAULT_BASE_DIR / "verification" / "full_suite_status.json")
    parser.add_argument("--ci", action="store_true")
    args = parser.parse_args(argv)
    report = rf9_3.load_json(args.status)
    checks = report.get("checks") or {}
    decision = "full_suite_clean" if all(checks.values()) else "full_suite_blocked"
    print(json.dumps({"decision": decision, "report": str(args.status)}, sort_keys=True))
    return 1 if args.ci and decision != "full_suite_clean" else 0


if __name__ == "__main__":
    raise SystemExit(main())
