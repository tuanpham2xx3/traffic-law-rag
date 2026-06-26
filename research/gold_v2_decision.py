"""Compare Phase 4 candidates against the true best Gold v2 baseline."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any


def choose_best(summary: dict[str, dict[str, float]]) -> str:
    return max(
        summary,
        key=lambda name: (
            summary[name]["all_recall_at_10"],
            summary[name]["mean_relevant_chunk_recall_at_10"],
            summary[name]["mean_supporting_doc_recall_at_10"],
            summary[name]["mrr_at_10"],
            -summary[name]["latency_ms_avg"],
        ),
    )


def compare_reports(baseline: dict[str, Any], phase4: dict[str, Any]) -> dict[str, Any]:
    baseline_name = choose_best(baseline["summary"])
    phase4_candidates = {name: row for name, row in phase4["summary"].items() if name.startswith(("rerank_", "graph_"))}
    candidate_name = choose_best(phase4_candidates)
    base = baseline["summary"][baseline_name]
    candidate = phase4_candidates[candidate_name]
    checks = {
        "all_recall": candidate["all_recall_at_10"] >= base["all_recall_at_10"],
        "chunk_recall": candidate["mean_relevant_chunk_recall_at_10"] >= base["mean_relevant_chunk_recall_at_10"],
        "doc_recall": candidate["mean_supporting_doc_recall_at_10"] >= base["mean_supporting_doc_recall_at_10"],
        "mrr": candidate["mrr_at_10"] >= base["mrr_at_10"],
        "empty_result": candidate["empty_result_rate"] <= base["empty_result_rate"],
    }
    return {
        "gold_case_count": baseline["case_count"],
        "true_baseline": baseline_name,
        "best_phase4_candidate": candidate_name,
        "baseline_metrics": base,
        "candidate_metrics": candidate,
        "gate_checks": checks,
        "phase4_beats_true_baseline": all(checks.values()),
        "decision": "promote_phase4" if all(checks.values()) else f"keep_{baseline_name}",
        "warning": (
            "Phase 4 internal gate uses a different baseline from the true best baseline."
            if (phase4.get("gate") or {}).get("baseline_variant") not in {None, baseline_name}
            else ""
        ),
    }


def write_markdown(path: Path, report: dict[str, Any]) -> None:
    base = report["baseline_metrics"]
    candidate = report["candidate_metrics"]
    lines = [
        "# Gold v2 retrieval decision",
        "",
        f"- Retrieval-eligible cases: `{report['gold_case_count']}`",
        f"- True best baseline: `{report['true_baseline']}`",
        f"- Best Phase 4 candidate: `{report['best_phase4_candidate']}`",
        f"- Decision: `{report['decision']}`",
        "",
        "| Metric | True baseline | Phase 4 candidate | Candidate passes |",
        "|---|---:|---:|---|",
        f"| All Recall@10 | {base['all_recall_at_10']:.3f} | {candidate['all_recall_at_10']:.3f} | {report['gate_checks']['all_recall']} |",
        f"| Mean Chunk Recall@10 | {base['mean_relevant_chunk_recall_at_10']:.3f} | {candidate['mean_relevant_chunk_recall_at_10']:.3f} | {report['gate_checks']['chunk_recall']} |",
        f"| Supporting Doc Recall@10 | {base['mean_supporting_doc_recall_at_10']:.3f} | {candidate['mean_supporting_doc_recall_at_10']:.3f} | {report['gate_checks']['doc_recall']} |",
        f"| MRR@10 | {base['mrr_at_10']:.3f} | {candidate['mrr_at_10']:.3f} | {report['gate_checks']['mrr']} |",
        f"| Avg latency ms | {base['latency_ms_avg']:.3f} | {candidate['latency_ms_avg']:.3f} | informational |",
        "",
        (
            f"> {report['warning']}"
            if report.get("warning")
            else "> Phase 4 internal gate and cross-report decision both use the true best baseline."
        ),
    ]
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--baseline", type=Path, required=True)
    parser.add_argument("--phase4", type=Path, required=True)
    parser.add_argument("--out-dir", type=Path, default=Path("data/laws/eval/research/gold_v2_decision"))
    args = parser.parse_args()
    baseline = json.loads(args.baseline.read_text(encoding="utf-8"))
    phase4 = json.loads(args.phase4.read_text(encoding="utf-8"))
    report = compare_reports(baseline, phase4)
    args.out_dir.mkdir(parents=True, exist_ok=True)
    (args.out_dir / "decision.json").write_text(json.dumps(report, ensure_ascii=False, indent=2, sort_keys=True), encoding="utf-8")
    write_markdown(args.out_dir / "decision.md", report)
    print(json.dumps(report, ensure_ascii=False, indent=2, sort_keys=True))
    return 0 if report["decision"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
