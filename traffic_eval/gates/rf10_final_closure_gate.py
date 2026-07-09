"""RF10 final cleaned benchmark closure gate."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any, Mapping

from traffic_rag.eval_ablation.answer_benchmark import CONTROL_VARIANT, PROMPT_VARIANT_FACT_SLOT_PLANNER_V4
from traffic_rag.eval_ablation.schemas import CAMPAIGN, MODEL_LOCK, sha256_file


DEFAULT_EVAL_CASES = Path("data/laws/eval/rf10_6/eval_set_answer_gold_cleaned/eval_cases_answer_gold_cleaned.json")
DEFAULT_ANSWER_REPORT = Path("data/laws/eval/rf10_6/answer_scale_100_final/rf10_1_answer_benchmark_report.json")
DEFAULT_SCALE_GATE = Path("data/laws/eval/rf10_6/answer_scale_100_final_gate/rf10_4_scale_answer_benchmark_report.json")
DEFAULT_TRIAGE_REPORT = Path("data/laws/eval/rf10_6/answer_scale_100_final_triage/rf10_5_reviewed_answer_triage_report.json")
DEFAULT_METADATA_GUARD = Path("data/laws/eval/rf10_6/metadata_fact_guard/rf10_metadata_fact_guard_report.json")
DEFAULT_RETRIEVAL_DECISION = Path("data/laws/eval/rf10/decision_triage/decision_report.json")
DEFAULT_OUT_DIR = Path("data/laws/eval/rf10_6/final_closure")
DECISION_CLOSED = "rf10_closed_cleaned_100_case_answer_benchmark_pass"
DECISION_BLOCKED = "rf10_final_closure_blocked"


def _load_json(path: Path) -> dict[str, Any] | None:
    if not path.is_file():
        return None
    return json.loads(path.read_text(encoding="utf-8"))


def _write_json(path: Path, value: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def _missing(name: str, status: str, **extra: Any) -> dict[str, Any]:
    row = {"requirement": name, "status": status}
    row.update(extra)
    return row


def _summary(report: Mapping[str, Any] | None) -> Mapping[str, Any]:
    return (report or {}).get("summary") or {}


def build_report(
    *,
    eval_cases: Path,
    answer_report: Path,
    scale_gate: Path,
    triage_report: Path,
    metadata_guard: Path,
    retrieval_decision: Path,
    min_cases: int,
    min_coverage: float,
    min_citation_faithfulness: float,
) -> dict[str, Any]:
    paths = {
        "eval_cases": eval_cases,
        "answer_report": answer_report,
        "scale_gate": scale_gate,
        "triage_report": triage_report,
        "metadata_guard": metadata_guard,
    }
    missing: list[dict[str, Any]] = []
    loaded: dict[str, dict[str, Any] | None] = {}
    for name, path in paths.items():
        loaded[name] = _load_json(path)
        if loaded[name] is None:
            missing.append(_missing(name, "missing", path=str(path)))

    answer = loaded.get("answer_report")
    scale = loaded.get("scale_gate")
    triage = loaded.get("triage_report")
    guard = loaded.get("metadata_guard")
    answer_summary = _summary(answer)
    scale_candidate = (scale or {}).get("candidate") or {}

    if answer:
        if answer.get("model_id") != MODEL_LOCK:
            missing.append(_missing("model_lock", "unresolved", actual=answer.get("model_id"), required=MODEL_LOCK))
        if answer.get("retrieval_control") != CONTROL_VARIANT:
            missing.append(_missing("retrieval_control", "unresolved", actual=answer.get("retrieval_control"), required=CONTROL_VARIANT))
        if (answer.get("inputs") or {}).get("prompt_variant") != PROMPT_VARIANT_FACT_SLOT_PLANNER_V4:
            missing.append(
                _missing(
                    "prompt_variant",
                    "unresolved",
                    actual=(answer.get("inputs") or {}).get("prompt_variant"),
                    required=PROMPT_VARIANT_FACT_SLOT_PLANNER_V4,
                )
            )
        if int(answer_summary.get("cases") or 0) < min_cases:
            missing.append(_missing("min_cases", "insufficient", actual=answer_summary.get("cases"), required=min_cases))
        if float(answer_summary.get("citation_faithfulness_rate") or 0.0) < min_citation_faithfulness:
            missing.append(
                _missing(
                    "citation_faithfulness",
                    "insufficient",
                    actual=answer_summary.get("citation_faithfulness_rate"),
                    required=min_citation_faithfulness,
                )
            )
    if scale:
        if scale.get("decision") != "rf10_4_scale_answer_benchmark_pass":
            missing.append(_missing("rf10_4_scale_gate_pass", "unresolved", actual=scale.get("decision")))
        if float(scale_candidate.get("mean_required_fact_coverage") or 0.0) < min_coverage:
            missing.append(
                _missing(
                    "required_fact_coverage",
                    "insufficient",
                    actual=scale_candidate.get("mean_required_fact_coverage"),
                    required=min_coverage,
                )
            )
    if triage:
        if triage.get("decision") != "rf10_5_reviewed_answer_triage_complete":
            missing.append(_missing("rf10_5_triage_complete", "unresolved", actual=triage.get("decision")))
        if int(triage.get("low_coverage_count") or 0) != 0:
            missing.append(_missing("low_coverage_zero", "unresolved", actual=triage.get("low_coverage_count"), required=0))
    if guard and guard.get("decision") != "rf10_metadata_fact_guard_pass":
        missing.append(_missing("metadata_fact_guard_pass", "unresolved", actual=guard.get("decision")))

    retrieval = _load_json(retrieval_decision)
    decision = DECISION_BLOCKED if missing else DECISION_CLOSED
    manifest = {
        "campaign": CAMPAIGN,
        "decision": decision,
        "official_answer_eval_input": str(eval_cases),
        "model": MODEL_LOCK,
        "retrieval_control": CONTROL_VARIANT,
        "prompt_variant": PROMPT_VARIANT_FACT_SLOT_PLANNER_V4,
        "artifact_sha256": {
            "eval_cases": sha256_file(eval_cases),
            "answer_report": sha256_file(answer_report),
            "scale_gate": sha256_file(scale_gate),
            "triage_report": sha256_file(triage_report),
            "metadata_guard": sha256_file(metadata_guard),
            "retrieval_decision": sha256_file(retrieval_decision),
        },
        "retrieval_decision": (retrieval or {}).get("decision"),
        "answer_summary": answer_summary,
        "scale_candidate": scale_candidate,
        "triage_summary": {
            "low_coverage_count": (triage or {}).get("low_coverage_count"),
            "regression_count": (triage or {}).get("regression_count"),
            "regression_by_cause": (triage or {}).get("regression_by_cause"),
        },
        "graphiti_gain": "unproven_until_concrete_graph_facts_artifact_is_consumed",
    }
    return {
        "campaign": CAMPAIGN,
        "gate": "rf10_final_closure_gate",
        "decision": decision,
        "missing": missing,
        "thresholds": {
            "min_cases": min_cases,
            "min_coverage": min_coverage,
            "min_citation_faithfulness": min_citation_faithfulness,
        },
        "inputs": {name: str(path) for name, path in {**paths, "retrieval_decision": retrieval_decision}.items()},
        "manifest": manifest,
    }


def write_artifacts(out_dir: Path, report: Mapping[str, Any]) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)
    _write_json(out_dir / "rf10_final_closure_report.json", {k: v for k, v in report.items() if k != "manifest"})
    _write_json(out_dir / "rf10_final_manifest.json", report["manifest"])
    _write_json(out_dir / "missing_requirements.json", report.get("missing") or [])
    manifest = report.get("manifest") or {}
    summary = manifest.get("answer_summary") or {}
    scale = manifest.get("scale_candidate") or {}
    triage = manifest.get("triage_summary") or {}
    lines = [
        "# RF10 Final Closure",
        "",
        f"Decision: `{report['decision']}`",
        f"Official answer eval input: `{manifest.get('official_answer_eval_input')}`",
        f"Model: `{manifest.get('model')}`",
        f"Retrieval control: `{manifest.get('retrieval_control')}`",
        f"Prompt variant: `{manifest.get('prompt_variant')}`",
        "",
        "## Final Metrics",
        "",
        f"- Cases: `{summary.get('cases')}`",
        f"- OK rate: `{summary.get('ok_rate')}`",
        f"- Citation faithfulness: `{summary.get('citation_faithfulness_rate')}`",
        f"- Expected citation hit: `{summary.get('expected_citation_hit_rate')}`",
        f"- Required fact coverage: `{scale.get('mean_required_fact_coverage')}`",
        f"- Low coverage cases: `{triage.get('low_coverage_count')}`",
        "",
        "## Missing Requirements",
        "",
    ]
    if report.get("missing"):
        for row in report.get("missing") or []:
            lines.append(f"- `{row.get('requirement')}`: `{row.get('status')}`")
    else:
        lines.append("- None.")
    (out_dir / "rf10_final_closure_summary.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--eval-cases", type=Path, default=DEFAULT_EVAL_CASES)
    parser.add_argument("--answer-report", type=Path, default=DEFAULT_ANSWER_REPORT)
    parser.add_argument("--scale-gate", type=Path, default=DEFAULT_SCALE_GATE)
    parser.add_argument("--triage-report", type=Path, default=DEFAULT_TRIAGE_REPORT)
    parser.add_argument("--metadata-guard", type=Path, default=DEFAULT_METADATA_GUARD)
    parser.add_argument("--retrieval-decision", type=Path, default=DEFAULT_RETRIEVAL_DECISION)
    parser.add_argument("--out-dir", type=Path, default=DEFAULT_OUT_DIR)
    parser.add_argument("--min-cases", type=int, default=100)
    parser.add_argument("--min-coverage", type=float, default=0.99)
    parser.add_argument("--min-citation-faithfulness", type=float, default=0.97)
    parser.add_argument("--ci", action="store_true")
    return parser


def main(argv: list[str] | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    args = build_parser().parse_args(argv)
    report = build_report(
        eval_cases=args.eval_cases,
        answer_report=args.answer_report,
        scale_gate=args.scale_gate,
        triage_report=args.triage_report,
        metadata_guard=args.metadata_guard,
        retrieval_decision=args.retrieval_decision,
        min_cases=args.min_cases,
        min_coverage=args.min_coverage,
        min_citation_faithfulness=args.min_citation_faithfulness,
    )
    write_artifacts(args.out_dir, report)
    print(
        json.dumps(
            {
                "decision": report["decision"],
                "missing_count": len(report.get("missing") or []),
                "out_dir": str(args.out_dir),
            },
            ensure_ascii=False,
            sort_keys=True,
        )
    )
    return 1 if args.ci and report["decision"] != DECISION_CLOSED else 0


if __name__ == "__main__":
    raise SystemExit(main())
