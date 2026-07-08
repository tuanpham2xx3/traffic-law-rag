"""Real-corpus answer rehearsal for framework_scenario_candidate.

This gate reuses the deterministic offline answer harness, but points it at the
real corpus chunks and a small smoke gold set. It is still a rehearsal gate, not
an A2 official decision or production promotion gate.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any, Iterable

from traffic_eval.gates import framework_scenario_answer_offline_gate as offline


CAMPAIGN = "framework_scenario_answer_real_corpus_gate"
DEFAULT_GOLD_PATHS = [Path("tests/fixtures/framework-scenario-answer-real-corpus-gold-v1.yaml")]
DEFAULT_CHUNKS_PATH = Path("data/laws/chunks/corpus_v1_chunks.jsonl")
DEFAULT_OUT_DIR = Path("data/laws/eval/framework_scenario_answer_real_corpus")
PASS_DECISION = "framework_scenario_answer_real_corpus_pass"
BLOCK_DECISION = "framework_scenario_answer_real_corpus_blocked"


def _normalized(path: Path) -> str:
    return path.as_posix().lstrip("./")


def _raw_queries(paths: Iterable[Path]) -> list[str]:
    return offline._raw_queries(paths)


def _artifact_text(out_dir: Path) -> str:
    return offline._artifact_text(out_dir)


def adapt_report(report: dict[str, Any], args: argparse.Namespace) -> dict[str, Any]:
    checks = dict(report["checks"])
    checks.update(
        {
            "real_corpus_chunks_used": _normalized(args.chunks) == _normalized(DEFAULT_CHUNKS_PATH),
            "real_corpus_chunks_exists": args.chunks.is_file(),
            "gold_case_count_min": int(report["metrics"].get("gold_cases") or 0) >= args.min_cases,
            "frozen_context_policy": report["config"].get("answer_generator") == offline.GENERATOR
            and int(report["config"].get("top_k") or 0) == args.top_k
            and int(report["config"].get("candidate_k") or 0) == args.candidate_k,
        }
    )
    decision = PASS_DECISION if report["decision"] == offline.PASS_DECISION and all(checks.values()) else BLOCK_DECISION
    report = dict(report)
    report.update(
        {
            "campaign": CAMPAIGN,
            "decision": decision,
            "checks": checks,
            "scope": {
                **report["scope"],
                "fixture_backed": False,
                "real_corpus_smoke": True,
                "production_default_changed": False,
                "a2_protocol_changed": False,
                "promotion_gate": False,
            },
        }
    )
    return report


def write_real_corpus_notes(out_dir: Path, report: dict[str, Any]) -> None:
    lines = [
        "# Framework Scenario Answer Real-Corpus Gate",
        "",
        f"Decision: `{report['decision']}`",
        "",
        "This gate uses the real corpus chunk file with a small smoke gold set.",
        "It does not change production defaults, rollback, canary traffic, or A2.",
        "",
        "## Checks",
        "",
    ]
    for key, value in report["checks"].items():
        lines.append(f"- `{key}`: `{value}`")
    lines.extend(
        [
            "",
            "## Metrics",
            "",
            f"- `gold_cases`: `{report['metrics'].get('gold_cases')}`",
            f"- `evaluated_cases`: `{report['metrics'].get('evaluated_cases')}`",
            f"- `candidate_required_fact_recall`: `{report['metrics'].get('candidate_required_fact_recall')}`",
            f"- `candidate_citation_recall`: `{report['metrics'].get('candidate_citation_recall')}`",
            f"- `control_required_fact_recall`: `{report['metrics'].get('control_required_fact_recall')}`",
            f"- `control_citation_recall`: `{report['metrics'].get('control_citation_recall')}`",
            f"- `candidate_latency_p95_ms`: `{report['metrics'].get('candidate_latency_p95_ms')}`",
        ]
    )
    (out_dir / "real_corpus_summary.md").write_text("\n".join(lines).rstrip() + "\n", encoding="utf-8")
    (out_dir / "real_corpus_decision.md").write_text(
        "\n".join(
            [
                "# Framework Scenario Answer Real-Corpus Decision",
                "",
                f"Decision: `{report['decision']}`",
                "",
                "This is a smoke rehearsal over the real corpus, not a canary or promotion approval.",
            ]
        )
        + "\n",
        encoding="utf-8",
    )


def write_artifacts(out_dir: Path, report: dict[str, Any]) -> None:
    offline.write_artifacts(out_dir, report)
    write_real_corpus_notes(out_dir, report)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--gold", type=Path, nargs="+", default=DEFAULT_GOLD_PATHS)
    parser.add_argument("--chunks", type=Path, default=DEFAULT_CHUNKS_PATH)
    parser.add_argument("--out-dir", type=Path, default=DEFAULT_OUT_DIR)
    parser.add_argument("--top-k", type=int, default=10)
    parser.add_argument("--rank-depth", type=int, default=50)
    parser.add_argument("--max-context-chunks", type=int, default=16)
    parser.add_argument("--candidate-k", type=int, default=50)
    parser.add_argument("--min-cases", type=int, default=5)
    parser.add_argument("--ci", action="store_true")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    report = adapt_report(offline.run_gate(args), args)
    write_artifacts(args.out_dir, report)
    raw_queries = _raw_queries(args.gold)
    artifact_text = _artifact_text(args.out_dir)
    if offline.RAW_QUERY_SENTINEL in artifact_text or any(query and query in artifact_text for query in raw_queries):
        report["checks"]["artifact_redaction_passed"] = False
        report["decision"] = BLOCK_DECISION
        write_artifacts(args.out_dir, report)
    print(
        json.dumps(
            {
                "decision": report["decision"],
                "checks": report["checks"],
                "metrics": report["metrics"],
                "out_dir": str(args.out_dir),
            },
            ensure_ascii=False,
            indent=2,
            sort_keys=True,
        )
    )
    return 1 if args.ci and report["decision"] == BLOCK_DECISION else 0


if __name__ == "__main__":
    raise SystemExit(main())
