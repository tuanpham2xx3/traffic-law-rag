"""RF9.2 repository hygiene, full-suite status, and release freeze gate."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from traffic_rag.runtime import release_freeze as rf9_2


DEFAULT_BASE_DIR = Path("data/laws/eval/rf9_2")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base-dir", type=Path, default=DEFAULT_BASE_DIR)
    parser.add_argument("--out-dir", type=Path, default=DEFAULT_BASE_DIR / "decision")
    parser.add_argument("--dirty-inventory", type=Path, default=DEFAULT_BASE_DIR / "hygiene" / "dirty_file_inventory.json")
    parser.add_argument("--untracked-inventory", type=Path, default=DEFAULT_BASE_DIR / "hygiene" / "untracked_file_inventory.json")
    parser.add_argument("--baseline-snapshot", type=Path, default=DEFAULT_BASE_DIR / "baseline" / "baseline_snapshot.json")
    parser.add_argument("--route-invariant-report", type=Path, default=DEFAULT_BASE_DIR / "baseline" / "route_invariant_report.json")
    parser.add_argument("--regression-report", type=Path, default=DEFAULT_BASE_DIR / "regression" / "regression_report.json")
    parser.add_argument("--full-suite-status", type=Path, default=DEFAULT_BASE_DIR / "regression" / "full_suite_status.json")
    parser.add_argument("--rf9-1-manifest", type=Path, default=DEFAULT_BASE_DIR / "baseline" / "rf9_1_artifact_manifest.json")
    parser.add_argument("--materialize-release-freeze", action="store_true")
    parser.add_argument("--regression-passed", action="store_true")
    parser.add_argument("--regression-returncode", type=int, default=0)
    parser.add_argument("--regression-output-path")
    parser.add_argument("--full-suite-run", action="store_true")
    parser.add_argument("--full-suite-clean", action="store_true")
    parser.add_argument("--full-suite-returncode", type=int)
    parser.add_argument("--full-suite-output-path")
    parser.add_argument("--known-unrelated-failure", action="append", default=[])
    parser.add_argument("--waiver-reason", default="Full suite was not run for this RF9.2 gate invocation.")
    parser.add_argument("--ci", action="store_true")
    parser.add_argument("--require-complete", action="store_true")
    parser.add_argument("--allow-waiver", action="store_true")
    args = parser.parse_args(argv)

    if args.materialize_release_freeze:
        rf9_2.materialize_release_freeze(
            args.base_dir,
            regression_passed=args.regression_passed,
            regression_returncode=args.regression_returncode,
            regression_output_path=args.regression_output_path,
            full_suite_run=args.full_suite_run,
            full_suite_clean=args.full_suite_clean,
            full_suite_returncode=args.full_suite_returncode,
            full_suite_output_path=args.full_suite_output_path,
            waiver_reason=args.waiver_reason,
            known_unrelated_failures=args.known_unrelated_failure,
        )

    report = rf9_2.evaluate_release_freeze(
        dirty_inventory=rf9_2.load_json(args.dirty_inventory),
        untracked_inventory=rf9_2.load_json(args.untracked_inventory),
        baseline=rf9_2.load_json(args.baseline_snapshot),
        route_report=rf9_2.load_json(args.route_invariant_report),
        regression=rf9_2.load_json(args.regression_report),
        full_suite=rf9_2.load_json(args.full_suite_status),
        manifest=rf9_2.load_json(args.rf9_1_manifest),
    )
    rf9_2.write_report(args.out_dir, "release_freeze", report)
    rf9_2.write_json(args.base_dir / "release_freeze" / "release_freeze_report.json", report)
    (args.base_dir / "release_freeze" / "release_freeze_summary.md").write_text(f"# RF9.2 Release Freeze\n\nDecision: `{report['decision']}`\n", encoding="utf-8")
    print(json.dumps({"decision": report.get("decision"), "report": str(args.out_dir / "report.json")}, ensure_ascii=False, sort_keys=True))

    if args.require_complete and report.get("decision") != rf9_2.RELEASE_FREEZE_COMPLETE:
        return 1
    if args.allow_waiver and report.get("decision") in {rf9_2.RELEASE_FREEZE_COMPLETE, rf9_2.RELEASE_FREEZE_WITH_WAIVER}:
        return 0
    return 1 if args.ci and report.get("decision") == rf9_2.RELEASE_FREEZE_BLOCKED else 0


if __name__ == "__main__":
    raise SystemExit(main())
