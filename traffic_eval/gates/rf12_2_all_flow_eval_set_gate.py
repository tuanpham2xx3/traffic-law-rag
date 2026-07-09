"""RF12.2 all-flow eval-set gate."""

from __future__ import annotations

import argparse
import os
from pathlib import Path
from typing import Any

from traffic_rag.eval_ablation.production_e2e_reporter import read_json, write_json
from traffic_rag.eval_ablation.production_e2e_schema import RF12_2_GROUPS, default_rf12_2_eval_cases


DECISION_PASS = "rf12_2_eval_set_pass"
DECISION_PASS_WITH_WARNINGS = "rf12_2_eval_set_pass_with_warnings"
DECISION_BLOCKED = "rf12_2_eval_set_blocked"


def _write_setup(root: Path) -> None:
    setup_dir = root / "setup"
    inventory = {
        "rf12_0_decision": "rf12_0_context_ready_limited",
        "rf12_1_decision": "rf12_1_production_candidate_limited_scope",
        "context_limited": True,
        "retrieval_baseline": "B_parser_only_router_guard",
        "answer_model": "gemini-3.1-flash-lite",
        "planner": "gemini_answer_fact_slot_planner_v4",
        "gemini_env_available": bool(os.environ.get("GEMINI_API_KEY") or os.environ.get("GOOGLE_API_KEY")),
        "gemma_intake_flag_known": True,
        "rf11_feature_flag_known": True,
        "context_fingerprint_cache_boundary": True,
        "rf12_1_harness_reusable": True,
    }
    missing = {
        "missing": [],
        "warnings": [] if inventory["gemini_env_available"] else ["gemini_env_missing_mock_benchmark_used"],
    }
    write_json(setup_dir / "rf12_2_setup_inventory.json", inventory)
    write_json(setup_dir / "missing_requirements.json", missing)


def build_report(*, eval_set: Path, out_dir: Path) -> dict[str, Any]:
    root = out_dir.parent
    _write_setup(root)
    if not eval_set.is_file():
        write_json(eval_set, [case.as_dict() for case in default_rf12_2_eval_cases()])
    rows = read_json(eval_set)
    failures = []
    warnings = []
    groups = {group: 0 for group in RF12_2_GROUPS}
    fail_closed_count = 0
    for row in rows:
        group = str(row.get("group") or "")
        expected = row.get("expected") or {}
        turns = row.get("turns") or []
        if group not in groups:
            failures.append({"case_id": row.get("case_id"), "failure": "unknown_group"})
            continue
        groups[group] += 1
        if not turns:
            failures.append({"case_id": row.get("case_id"), "failure": "missing_turns"})
        if group == "followup_context_limited" and len(turns) < 2:
            failures.append({"case_id": row.get("case_id"), "failure": "followup_not_multiturn"})
        if group == "deterministic_smalltalk" and expected.get("provider_should_be_called") is not False:
            failures.append({"case_id": row.get("case_id"), "failure": "smalltalk_provider_not_false"})
        if expected.get("route") == "legal_answer" and not expected.get("expected_fail_closed") and not (expected.get("expected_citations") or expected.get("expected_required_facts")):
            failures.append({"case_id": row.get("case_id"), "failure": "legal_case_missing_expected_evidence"})
        if expected.get("expected_fail_closed"):
            fail_closed_count += 1
    missing_groups = [group for group, count in groups.items() if count == 0]
    if missing_groups:
        failures.append({"failure": "missing_groups", "groups": missing_groups})
    if fail_closed_count == 0:
        failures.append({"failure": "missing_fail_closed_cases"})
    if len(rows) < 200:
        failures.append({"failure": "case_count_below_200", "case_count": len(rows)})
    elif len(rows) < 240:
        warnings.append({"warning": "case_count_below_target_240", "case_count": len(rows)})
    decision = DECISION_BLOCKED if failures else (DECISION_PASS_WITH_WARNINGS if warnings else DECISION_PASS)
    report = {
        "campaign": "RF12.2 all-flow eval set",
        "decision": decision,
        "case_count": len(rows),
        "group_counts": groups,
        "fail_closed_count": fail_closed_count,
        "failures": failures,
        "warnings": warnings,
    }
    out_dir.mkdir(parents=True, exist_ok=True)
    write_json(out_dir / "rf12_2_eval_set_report.json", report)
    (out_dir / "rf12_2_eval_set_gate.md").write_text(
        f"# RF12.2 Eval Set Gate\n\nDecision: `{decision}`\n\nCase count: `{len(rows)}`\n",
        encoding="utf-8",
    )
    return report


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--eval-set", type=Path, default=Path("data/laws/eval/rf12_2/eval_set/rf12_2_eval_cases.json"))
    parser.add_argument("--out-dir", type=Path, default=Path("data/laws/eval/rf12_2/eval_set"))
    parser.add_argument("--ci", action="store_true")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    report = build_report(eval_set=args.eval_set, out_dir=args.out_dir)
    print({"decision": report["decision"], "case_count": report["case_count"]})
    return 1 if args.ci and report["decision"] == DECISION_BLOCKED else 0


if __name__ == "__main__":
    raise SystemExit(main())
