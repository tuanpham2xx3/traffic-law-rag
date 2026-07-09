"""RF12.1 E2E eval-set gate."""

from __future__ import annotations

import argparse
from pathlib import Path
from typing import Any

from traffic_rag.eval_ablation.production_e2e_reporter import read_json, write_json
from traffic_rag.eval_ablation.production_e2e_schema import GROUPS, default_eval_cases


DECISION_PASS = "rf12_1_e2e_eval_set_pass"
DECISION_PASS_WITH_WARNINGS = "rf12_1_e2e_eval_set_pass_with_warnings"
DECISION_BLOCKED = "rf12_1_e2e_eval_set_blocked"


def build_report(*, eval_set: Path, out_dir: Path) -> dict[str, Any]:
    if not eval_set.is_file():
        write_json(eval_set, [case.as_dict() for case in default_eval_cases()])
    rows = read_json(eval_set)
    failures = []
    warnings = []
    groups = {group: 0 for group in GROUPS}
    for row in rows:
        group = str(row.get("group") or "")
        if group not in groups:
            failures.append({"case_id": row.get("case_id"), "failure": "unknown_group"})
            continue
        groups[group] += 1
        turns = row.get("turns") or []
        expected = row.get("expected") or {}
        if not turns:
            failures.append({"case_id": row.get("case_id"), "failure": "missing_turns"})
        if group == "followup_context_limited" and len(turns) < 2:
            failures.append({"case_id": row.get("case_id"), "failure": "followup_not_multiturn"})
        if group == "deterministic_smalltalk" and expected.get("provider_should_be_called") is not False:
            failures.append({"case_id": row.get("case_id"), "failure": "smalltalk_provider_not_false"})
        if expected.get("route") == "legal_answer" and not (expected.get("expected_citations") or expected.get("expected_required_facts")):
            failures.append({"case_id": row.get("case_id"), "failure": "legal_case_missing_expected_evidence"})
    missing_groups = [group for group, count in groups.items() if count == 0]
    if missing_groups:
        failures.append({"failure": "missing_groups", "groups": missing_groups})
    if len(rows) < 100:
        failures.append({"failure": "case_count_below_100", "case_count": len(rows)})
    elif len(rows) < 120:
        warnings.append({"warning": "case_count_below_target_120", "case_count": len(rows)})
    decision = DECISION_BLOCKED if failures else (DECISION_PASS_WITH_WARNINGS if warnings else DECISION_PASS)
    report = {
        "campaign": "RF12.1 eval set",
        "decision": decision,
        "case_count": len(rows),
        "group_counts": groups,
        "failures": failures,
        "warnings": warnings,
    }
    out_dir.mkdir(parents=True, exist_ok=True)
    write_json(out_dir / "rf12_1_eval_set_report.json", report)
    return report


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--eval-set", type=Path, default=Path("data/laws/eval/rf12_1/eval_set/rf12_1_eval_cases.json"))
    parser.add_argument("--out-dir", type=Path, default=Path("data/laws/eval/rf12_1/eval_set"))
    parser.add_argument("--ci", action="store_true")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    report = build_report(eval_set=args.eval_set, out_dir=args.out_dir)
    print({"decision": report["decision"], "case_count": report["case_count"]})
    return 1 if args.ci and report["decision"] == DECISION_BLOCKED else 0


if __name__ == "__main__":
    raise SystemExit(main())
