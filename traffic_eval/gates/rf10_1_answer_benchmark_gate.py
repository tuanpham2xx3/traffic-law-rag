"""RF10.1 answer-generation benchmark result gate."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

from traffic_rag.eval_ablation.answer_benchmark import CONTROL_VARIANT, RF10_1_CAMPAIGN
from traffic_rag.eval_ablation.schemas import MODEL_LOCK


DEFAULT_REPORT = Path("data/laws/eval/rf10_1/answer_benchmark/rf10_1_answer_benchmark_report.json")
DEFAULT_OUT_DIR = Path("data/laws/eval/rf10_1/answer_benchmark")
DECISION_PASS = "rf10_1_answer_benchmark_pass"
DECISION_BLOCKED = "rf10_1_answer_benchmark_blocked"


def build_report(
    path: Path,
    *,
    min_cases: int,
    min_ok_rate: float,
    min_citation_faithfulness: float,
    min_expected_citation_hit: float,
) -> dict[str, Any]:
    missing: list[dict[str, Any]] = []
    if not path.is_file():
        return {
            "campaign": RF10_1_CAMPAIGN,
            "gate": "rf10_1_answer_benchmark_gate",
            "decision": DECISION_BLOCKED,
            "missing": [{"requirement": "answer_benchmark_report", "status": "missing", "path": str(path)}],
        }
    report = json.loads(path.read_text(encoding="utf-8"))
    summary = report.get("summary") or {}
    if report.get("model_id") != MODEL_LOCK:
        missing.append({"requirement": "gemini_model_lock", "status": "unresolved", "actual": report.get("model_id")})
    if report.get("retrieval_control") != CONTROL_VARIANT:
        missing.append({"requirement": "retrieval_control_b", "status": "unresolved", "actual": report.get("retrieval_control")})
    if int(summary.get("cases") or 0) < min_cases:
        missing.append({"requirement": "min_case_count", "status": "unresolved", "actual": summary.get("cases"), "minimum": min_cases})
    if float(summary.get("ok_rate") or 0.0) < min_ok_rate:
        missing.append({"requirement": "ok_rate_threshold", "status": "unresolved", "actual": summary.get("ok_rate"), "minimum": min_ok_rate})
    if float(summary.get("citation_faithfulness_rate") or 0.0) < min_citation_faithfulness:
        missing.append(
            {
                "requirement": "citation_faithfulness_threshold",
                "status": "unresolved",
                "actual": summary.get("citation_faithfulness_rate"),
                "minimum": min_citation_faithfulness,
            }
        )
    if float(summary.get("expected_citation_hit_rate") or 0.0) < min_expected_citation_hit:
        missing.append(
            {
                "requirement": "expected_citation_hit_threshold",
                "status": "unresolved",
                "actual": summary.get("expected_citation_hit_rate"),
                "minimum": min_expected_citation_hit,
            }
        )
    decision = DECISION_BLOCKED if missing else DECISION_PASS
    return {
        "campaign": RF10_1_CAMPAIGN,
        "gate": "rf10_1_answer_benchmark_gate",
        "decision": decision,
        "report_path": str(path),
        "model_id": report.get("model_id"),
        "retrieval_control": report.get("retrieval_control"),
        "summary": summary,
        "missing": missing,
    }


def write_artifacts(out_dir: Path, gate_report: dict[str, Any]) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "rf10_1_answer_benchmark_gate.json").write_text(
        json.dumps(gate_report, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    lines = [
        "# RF10.1 Answer Benchmark Gate",
        "",
        f"Decision: `{gate_report['decision']}`",
        f"Model: `{gate_report.get('model_id')}`",
        f"Retrieval control: `{gate_report.get('retrieval_control')}`",
        f"Cases: `{(gate_report.get('summary') or {}).get('cases')}`",
        "",
        "## Missing Requirements",
        "",
    ]
    if gate_report["missing"]:
        for row in gate_report["missing"]:
            lines.append(f"- `{row['requirement']}`: `{row['status']}`")
    else:
        lines.append("- None.")
    (out_dir / "rf10_1_answer_benchmark_gate.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--report", type=Path, default=DEFAULT_REPORT)
    parser.add_argument("--out-dir", type=Path, default=DEFAULT_OUT_DIR)
    parser.add_argument("--min-cases", type=int, default=50)
    parser.add_argument("--min-ok-rate", type=float, default=0.90)
    parser.add_argument("--min-citation-faithfulness", type=float, default=0.95)
    parser.add_argument("--min-expected-citation-hit", type=float, default=0.40)
    parser.add_argument("--ci", action="store_true")
    return parser


def main(argv: list[str] | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    args = build_parser().parse_args(argv)
    report = build_report(
        args.report,
        min_cases=args.min_cases,
        min_ok_rate=args.min_ok_rate,
        min_citation_faithfulness=args.min_citation_faithfulness,
        min_expected_citation_hit=args.min_expected_citation_hit,
    )
    write_artifacts(args.out_dir, report)
    print(
        json.dumps(
            {
                "decision": report["decision"],
                "cases": (report.get("summary") or {}).get("cases"),
                "out_dir": str(args.out_dir),
            },
            ensure_ascii=False,
            sort_keys=True,
        )
    )
    return 1 if args.ci and report["decision"] == DECISION_BLOCKED else 0


if __name__ == "__main__":
    raise SystemExit(main())
