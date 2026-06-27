"""Finalize C1/C2 research campaign decisions from machine-readable gates."""

from __future__ import annotations

import argparse
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load_gate(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))["gate"]


def write_json(path: Path, value: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(value, ensure_ascii=False, indent=2, sort_keys=True),
        encoding="utf-8",
    )


def finalize(root: Path) -> dict[str, Any]:
    now = datetime.now(timezone.utc).isoformat()
    c1_root = root / "c1_research_control_recovery"
    c2_root = root / "c2_conservative_rerank"
    c1_gate = json.loads((c1_root / "c1_r3" / "ci_gate.json").read_text(encoding="utf-8"))
    frozen = c1_root / "frozen_control.json"
    c2_r1 = [
        load_gate(c2_root / name / "ci_gate.json")
        for name in ("c2_r1_phrase", "c2_r1_location", "c2_r1_combined")
    ]
    c2_r2 = [
        load_gate(c2_root / name / "ci_gate.json")
        for name in ("c2_r2_margin0_conf08", "c2_r2_margin0_conf06")
    ]
    c1 = {
        "campaign": "c1_research_control_recovery",
        "status": "candidate_frozen_pending_fresh_holdout",
        "completed_at_utc": now,
        "selected_candidate": "calibrated_doc_guard",
        "dev_validation_retrieval_gate_passed": bool(c1_gate["passed"]),
        "answer_gate_run": False,
        "fresh_holdout_run": False,
        "final_promotion": False,
        "variant_evaluations": 5,
        "max_variant_evaluations": 6,
        "frozen_control": str(frozen),
        "frozen_control_sha256": sha256_file(frozen),
        "reason": "Retrieval gates passed; final promotion is blocked by the missing replacement holdout.",
    }
    c2 = {
        "campaign": "c2_conservative_one_chunk_rerank",
        "status": "keep_c1_control",
        "completed_at_utc": now,
        "rounds_run": 2,
        "variant_evaluations": 5,
        "max_variant_evaluations": 6,
        "best_newly_fixed_count": max(
            gate["newly_fixed_count"] for gate in [*c2_r1, *c2_r2]
        ),
        "required_fixed_count": c2_r1[0]["required_fixes"],
        "zero_regression_all_runs": all(
            not gate["regression_cases"] for gate in [*c2_r1, *c2_r2]
        ),
        "stop_rule": "two_consecutive_rounds_without_additional_fixed_cases",
        "fresh_holdout_run": False,
        "final_promotion": False,
    }
    sequence = {
        "sequence": "c1_then_c2",
        "completed_at_utc": now,
        "c1": c1,
        "c2": c2,
        "production_integration_started": False,
        "legacy_test_used": False,
        "terminal_decision": "keep_frozen_c1_research_candidate_pending_new_holdout",
    }
    write_json(c1_root / "final_decision.json", c1)
    write_json(c2_root / "final_decision.json", c2)
    write_json(root / "c1_c2_final_decision.json", sequence)
    (root / "c1_c2_campaign.log").write_text(
        f"{now} C1 status={c1['status']} candidate=calibrated_doc_guard "
        f"variants=5/6 holdout=false\n"
        f"{now} C2 status={c2['status']} rounds=2 variants=5/6 "
        f"fixed={c2['best_newly_fixed_count']}/{c2['required_fixed_count']} "
        "holdout=false\n",
        encoding="utf-8",
    )
    return sequence


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Finalize C1/C2 decisions.")
    parser.add_argument(
        "--root",
        type=Path,
        default=Path("data/laws/eval/research"),
    )
    args = parser.parse_args(argv)
    result = finalize(args.root)
    print(json.dumps(result, ensure_ascii=False, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
