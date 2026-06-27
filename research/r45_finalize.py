"""Generate auditable round artifacts and the terminal R45 campaign decision."""

from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


ROUND_SPECS = {
    "p4_r1": {
        "phase": "phase4",
        "hypothesis": "Three route-gated deterministic rerank policies can improve the frozen Phase 4 backlog without regression.",
        "report": "phase4_report.json",
    },
    "p4_r2": {
        "phase": "phase4",
        "hypothesis": "An intent-specific scorer can remove validity regressions while retaining Phase 4 fixes.",
        "report": "phase4_report.json",
    },
    "p4_r3": {
        "phase": "phase4",
        "hypothesis": "The locked final intent router can meet the 3-of-5 candidate gate with zero regression.",
        "report": "phase4_report.json",
    },
    "p5_r1": {
        "phase": "phase5",
        "hypothesis": "Typed route-gated graph expansion with a two-chunk budget can improve Phase 5 support safely.",
        "report": "phase5_report.json",
    },
    "p5_r2": {
        "phase": "phase5",
        "hypothesis": "Typed rank-depth promotion with a two-chunk budget can recover Phase 5 support safely.",
        "report": "phase5_report.json",
    },
}


def _write_json(path: Path, value: Any) -> None:
    path.write_text(
        json.dumps(value, ensure_ascii=False, indent=2, sort_keys=True),
        encoding="utf-8",
    )


def _router_report(report: dict[str, Any], phase: str) -> dict[str, Any]:
    candidate = report["best_candidate_variant"]
    rows = [row for row in report["results"] if row["variant"] == candidate]
    routed = []
    for row in rows:
        details = (row.get("filters") or {}).get(phase) or {}
        if details.get("routed"):
            routed.append(
                {
                    "dataset": row["dataset"],
                    "id": row["id"],
                    "details": details,
                }
            )
    return {
        "candidate_variant": candidate,
        "cases": len(rows),
        "routed_cases": len(routed),
        "coverage": len(routed) / len(rows) if rows else 0.0,
        "routes": routed,
    }


def finalize_round(root: Path, name: str, spec: dict[str, str]) -> dict[str, Any]:
    round_dir = root / name
    report = json.loads((round_dir / spec["report"]).read_text(encoding="utf-8"))
    gate_name = "phase4_passed" if spec["phase"] == "phase4" else "phase5_passed"
    passed = bool(report["gate"][gate_name])
    regressions = report["gate"].get("new_regression_cases", report.get("new_regressions", []))
    if isinstance(regressions, int):
        regressions = report.get("new_regressions", [])
    manifest = {
        "campaign": "r45_bounded_improvement",
        "round": name,
        "created_at_utc": datetime.now(timezone.utc).isoformat(),
        "phase": spec["phase"],
        "hypothesis": spec["hypothesis"],
        "variants": report["variants"],
        "selected_candidate": report["best_candidate_variant"],
        "config": report.get("config", {}),
        "runtime": report.get("run_metadata", report.get("runtime", {})),
        "gold_paths": report.get("gold_paths", []),
        "chunks_path": report.get("chunks_path"),
        "triage_path": report.get("triage_path"),
    }
    _write_json(round_dir / "run_manifest.json", manifest)
    (round_dir / "hypothesis.md").write_text(
        f"# {name.upper()} Hypothesis\n\n{spec['hypothesis']}\n",
        encoding="utf-8",
    )
    _write_json(
        round_dir / "ci_gate.json",
        {"passed": passed, "gate": report["gate"]},
    )
    _write_json(
        round_dir / "regressions.json",
        {
            "count": report["gate"].get("new_regression_count", len(regressions)),
            "cases": regressions,
        },
    )
    router = _router_report(report, spec["phase"])
    _write_json(round_dir / "router_report.json", router)
    decision = {
        "status": "passed" if passed else "failed",
        "candidate": report["best_candidate_variant"],
        "gate": report["gate"],
    }
    _write_json(round_dir / "round_decision.json", decision)
    return {
        "round": name,
        "phase": spec["phase"],
        "hypothesis": spec["hypothesis"],
        "variants": [
            value
            for value in report["variants"]
            if value not in {"bm25_safe_router", "bm25_baseline"}
        ],
        "candidate": report["best_candidate_variant"],
        "passed": passed,
        "newly_fixed_count": report["gate"].get("newly_fixed_count", 0),
        "regression_count": report["gate"].get("new_regression_count", 0),
        "latency_gate": report["gate"].get("latency_gate"),
    }


def finalize_campaign(root: Path) -> dict[str, Any]:
    rounds = [finalize_round(root, name, spec) for name, spec in ROUND_SPECS.items()]
    variant_evaluations = sum(len(row["variants"]) for row in rounds)
    terminal = {
        "campaign": "r45_bounded_improvement",
        "status": "keep_bm25_safe_router",
        "completed_at_utc": datetime.now(timezone.utc).isoformat(),
        "promotion_candidate": None,
        "phase4": {
            "status": "not_promoted",
            "rounds": 3,
            "reason": "Final candidate fixed 2/5 cases; required 3/5.",
        },
        "phase5": {
            "status": "stopped_early",
            "rounds": 2,
            "reason": "Two consecutive rounds fixed no cases and introduced regressions.",
        },
        "budget": {
            "variant_evaluations": variant_evaluations,
            "max_variant_evaluations": 14,
            "within_budget": variant_evaluations <= 14,
        },
        "final_gate": {
            "eligible": False,
            "answer_eval_run": False,
            "fresh_holdout_run": False,
            "reason": "No branch candidate passed development and validation retrieval gates.",
        },
        "known_limitations": [
            "Five frozen Phase 4 cases were not fully resolved.",
            "Eight frozen Phase 5 cases were not resolved by bounded graph/rank-depth policies.",
            "The local benchmark environment is not yet verified as production-equivalent.",
            "A fresh locked holdout has not been created; it was not needed because no candidate reached final gate.",
        ],
        "rounds": rounds,
        "probes_excluded_from_budget": ["p4_r1_probe", "p5_r1_probe"],
    }
    _write_json(root / "final_decision.json", terminal)
    with (root / "experiment_registry.jsonl").open("w", encoding="utf-8") as handle:
        for row in rounds:
            handle.write(json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n")
    lines = [
        "# R45 Bounded Campaign Decision",
        "",
        "- Status: `keep_bm25_safe_router`",
        "- Phase 4: `not_promoted` after 3 rounds.",
        "- Phase 5: `stopped_early` after 2 non-improving rounds.",
        f"- Variant evaluations: `{variant_evaluations}/14`.",
        "- Final answer/holdout gate: not run because no retrieval candidate qualified.",
        "",
        "## Decision",
        "",
        "Keep `bm25_safe_router` as production control. Do not open another Phase 6.x.",
        "Carry unresolved cases as known limitations or a separately approved future campaign.",
    ]
    (root / "final_decision.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    log_lines = [
        f"{terminal['completed_at_utc']} campaign=R45 status={terminal['status']}",
        *[
            (
                f"round={row['round']} phase={row['phase']} candidate={row['candidate']} "
                f"passed={row['passed']} fixed={row['newly_fixed_count']} "
                f"regressions={row['regression_count']} latency_gate={row['latency_gate']}"
            )
            for row in rounds
        ],
        (
            f"budget variant_evaluations={variant_evaluations} max=14 "
            f"within_budget={variant_evaluations <= 14}"
        ),
        "final_gate eligible=false answer_eval_run=false fresh_holdout_run=false",
    ]
    (root / "campaign.log").write_text("\n".join(log_lines) + "\n", encoding="utf-8")
    return terminal


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Finalize R45 campaign artifacts.")
    parser.add_argument(
        "--root",
        type=Path,
        default=Path("data/laws/eval/research/r45_bounded_campaign"),
    )
    args = parser.parse_args(argv)
    terminal = finalize_campaign(args.root)
    print(json.dumps(terminal, ensure_ascii=False, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
