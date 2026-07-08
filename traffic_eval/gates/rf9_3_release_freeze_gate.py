"""RF9.3 final release freeze gate."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from traffic_rag.runtime import release_cleanup as rf9_3


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base-dir", type=Path, default=rf9_3.DEFAULT_BASE_DIR)
    parser.add_argument("--materialize", action="store_true")
    parser.add_argument("--targeted-pass", action="store_true")
    parser.add_argument("--regression-pass", action="store_true")
    parser.add_argument("--full-suite-run", action="store_true")
    parser.add_argument("--full-suite-clean", action="store_true")
    parser.add_argument("--full-suite-failed", type=int, default=0)
    parser.add_argument("--full-suite-output-path")
    parser.add_argument("--commit", default="")
    parser.add_argument("--tag", default="")
    parser.add_argument("--scoped-files-committed", action="store_true")
    parser.add_argument("--final-status", default="")
    parser.add_argument("--ci", action="store_true")
    parser.add_argument("--allow-external-dirty", action="store_true")
    args = parser.parse_args(argv)
    if args.materialize:
        rf9_3.materialize_campaign(
            args.base_dir,
            targeted_pass=args.targeted_pass,
            regression_pass=args.regression_pass,
            full_suite_run=args.full_suite_run,
            full_suite_clean=args.full_suite_clean,
            full_suite_failed=args.full_suite_failed,
            full_suite_output_path=args.full_suite_output_path,
            commit=args.commit,
            tag=args.tag,
            scoped_files_committed=args.scoped_files_committed,
            final_status=args.final_status,
        )
    report = rf9_3.load_json(args.base_dir / "decision" / "report.json")
    decision = report.get("decision")
    print(json.dumps({"decision": decision, "report": str(args.base_dir / "decision" / "report.json")}, sort_keys=True))
    allowed = {rf9_3.DECISION_COMPLETE}
    if args.allow_external_dirty:
        allowed.add(rf9_3.DECISION_COMPLETE_EXTERNAL_DIRTY)
    return 1 if args.ci and decision not in allowed else 0


if __name__ == "__main__":
    raise SystemExit(main())
