"""RF9.4 final repository freeze gate."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from traffic_rag.runtime import external_worktree_cleanup as rf9_4


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base-dir", type=Path, default=rf9_4.DEFAULT_BASE_DIR)
    parser.add_argument("--materialize", action="store_true")
    parser.add_argument("--targeted-pass", action="store_true")
    parser.add_argument("--regression-pass", action="store_true")
    parser.add_argument("--full-suite-run", action="store_true")
    parser.add_argument("--full-suite-clean", action="store_true")
    parser.add_argument("--full-suite-failed", type=int, default=0)
    parser.add_argument("--final-status", default="")
    parser.add_argument("--commit", default="")
    parser.add_argument("--tag", default="")
    parser.add_argument("--archive-manifest", default="")
    parser.add_argument("--allow-blocked", action="store_true")
    parser.add_argument("--ci", action="store_true")
    args = parser.parse_args(argv)
    if args.materialize:
        rf9_4.materialize_campaign(
            args.base_dir,
            targeted_pass=args.targeted_pass,
            regression_pass=args.regression_pass,
            full_suite_run=args.full_suite_run,
            full_suite_clean=args.full_suite_clean,
            full_suite_failed=args.full_suite_failed,
            final_status=args.final_status,
            commit=args.commit,
            tag=args.tag,
            archive_manifest=args.archive_manifest,
        )
    report = rf9_4.load_json(args.base_dir / "decision" / "report.json")
    decision = report.get("decision")
    print(json.dumps({"decision": decision, "report": str(args.base_dir / "decision" / "report.json")}, sort_keys=True))
    allowed = {rf9_4.DECISION_COMPLETE, rf9_4.DECISION_COMPLETE_WITH_ARCHIVE}
    if args.allow_blocked:
        allowed.add(rf9_4.DECISION_BLOCKED)
    return 1 if args.ci and decision not in allowed else 0


if __name__ == "__main__":
    raise SystemExit(main())
