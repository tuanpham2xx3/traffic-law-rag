"""Bounded-demo supervisor: inspect gates and emit the next locked action.

This is deliberately deterministic. It never changes Gold/corpus and never
claims completion from a partial artifact. Workers write artifacts; the
supervisor validates the ledger and selects the next checkpoint.
"""
from __future__ import annotations

import argparse, json, time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
LEDGER = ROOT / "reports/current-law-v1/execution-ledger-20261016.json"
PLAN = ROOT / "docs/plans/bounded-demo-execution-runbook-20261016.md"

def load() -> dict:
    return json.loads(LEDGER.read_text(encoding="utf-8"))

def checkpoint_state(data: dict) -> dict[str, str]:
    state = {}
    for row in data.get("actions", []) + data.get("checkpoints", []):
        step = str(row.get("step") or row.get("checkpoint") or "")
        result = str(row.get("result") or row.get("gate") or "")
        if step:
            state[step] = result
    return state

def next_action(data: dict) -> str:
    status = str(data.get("status") or "")
    if status.startswith("STOP_NOT_MET"):
        return "resolve controlled blocker(s) recorded in the ledger; do not promote or run later gates"
    if "P4" in status and "FAIL" in status:
        return "repair/replay remaining P4 hard-fail cases; do not run P5"
    if "P3" in status and "FAIL" in status:
        return "repair/replay P3 claim trace; do not run P4"
    if "P1" in status and "FAIL" in status:
        return "repair/replay P1 profiles; do not run P3"
    if status == "DONE_ALL_GATES":
        return "none"
    return str(data.get("next_locked_action") or "read runbook and select first unfinished gate")

def repair_queue() -> list[dict[str, str]]:
    summary = ROOT / "reports/current-law-v1/p4-failures-live-20261016-summary.json"
    if not summary.exists():
        return []
    remaining = json.loads(summary.read_text(encoding="utf-8")).get("remaining", [])
    routes = {
        "temporal_029": ("source_alignment", "map 08-VBHN-BTC-2023 to bounded corpus or emit STOP_NOT_MET_SOURCE_COVERAGE"),
        "gqv2_val_tt79_repeals_tt24_with_exception": ("relation_citation", "complete repeal exception citation contract"),
        "gqv2_new_dev_006_inspection_any_center": ("retrieval_source", "repair inspection-any-center source/profile mapping"),
        "gqv2_new_dev_024_expired_license_one_year_fine": ("gold_label_mismatch", "preserve Gold and document query/label mismatch; do not fabricate answer"),
    }
    return [{"case_id": case, "worker_route": routes.get(case, ("p4_general", "inspect and add regression"))[0], "action": routes.get(case, ("p4_general", "inspect and add regression"))[1], "retry_budget": "3"} for case in remaining]

def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--watchdog-seconds", type=int, default=1800)
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()
    data = load()
    payload = {
        "plan": str(PLAN.relative_to(ROOT)),
        "ledger": str(LEDGER.relative_to(ROOT)),
        "status": data.get("status"),
        "next_action": next_action(data),
        "repair_queue": repair_queue(),
        "watchdog_seconds": args.watchdog_seconds,
        "generated_at": int(time.time()),
        "stop_allowed_only_for": ["DONE_ALL_GATES", "STOP_NOT_MET_*"],
    }
    print(json.dumps(payload, ensure_ascii=False, indent=2) if args.json else payload["next_action"])
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
