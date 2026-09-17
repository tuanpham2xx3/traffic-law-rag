"""Generic candidate-vs-control gate for profile-free Gold v2 benchmarks."""

from __future__ import annotations

import argparse
import hashlib
import json
import statistics
from pathlib import Path
from typing import Any

from traffic_eval.answer.eval import run as run_answer_eval
from traffic_eval.answer.eval import write_report_files
from traffic_eval.answer.generation import (
    EXPANDED_CONTEXT_VARIANT,
    RETRIEVER_BM25_SAFE_ROUTER,
    RETRIEVER_FRAMEWORK_SCENARIO_CANDIDATE,
    SUPPORTED_FACT_VARIANT,
    generate_responses,
    write_jsonl,
)


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def latency(responses: list[dict[str, Any]]) -> dict[str, float]:
    values = sorted(float((row.get("meta") or {}).get("latency_ms") or 0.0) for row in responses)
    if not values:
        return {"p50_ms": 0.0, "p95_ms": 0.0}
    return {
        "p50_ms": statistics.median(values),
        "p95_ms": values[max(0, min(len(values) - 1, int(len(values) * 0.95) - 1))],
    }


def decision(control: dict[str, float], candidate: dict[str, float], *, p95_ms: float) -> tuple[str, dict[str, bool]]:
    checks = {
        "required_fact_not_worse": candidate["required_fact_recall"] >= control["required_fact_recall"],
        "citation_recall_not_worse": candidate["citation_recall"] >= control["citation_recall"],
        "citation_precision_not_worse": candidate["citation_precision"] >= control["citation_precision"],
        "refusal_accuracy_not_worse": candidate["refusal_accuracy"] >= control["refusal_accuracy"],
        "forbidden_claim_rate_zero": candidate["forbidden_claim_rate"] == 0.0,
        "internal_term_leak_rate_zero": candidate["internal_term_leak_rate"] == 0.0,
        "latency_p95_within_500ms": p95_ms <= 500.0,
    }
    return ("pass" if all(checks.values()) else "fail"), checks


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--gold", type=Path, required=True)
    parser.add_argument("--chunks", type=Path, required=True)
    parser.add_argument("--out-dir", type=Path, required=True)
    parser.add_argument("--top-k", type=int, default=10)
    parser.add_argument("--candidate-k", type=int, default=50)
    parser.add_argument(
        "--variant",
        choices=(SUPPORTED_FACT_VARIANT, EXPANDED_CONTEXT_VARIANT),
        default=SUPPORTED_FACT_VARIANT,
    )
    parser.add_argument("--max-context-chunks", type=int, default=16)
    args = parser.parse_args(argv)
    args.out_dir.mkdir(parents=True, exist_ok=True)

    responses: dict[str, list[dict[str, Any]]] = {}
    reports: dict[str, dict[str, Any]] = {}
    for label, retriever in (
        ("control", RETRIEVER_BM25_SAFE_ROUTER),
        ("candidate", RETRIEVER_FRAMEWORK_SCENARIO_CANDIDATE),
    ):
        rows = generate_responses(
            gold_paths=[args.gold],
            chunks_path=args.chunks,
            top_k=args.top_k,
            rank_depth=args.top_k,
            max_context_chunks=args.max_context_chunks,
            variant=args.variant,
            retriever=retriever,
            candidate_k=args.candidate_k,
        )
        responses[label] = rows
        response_path = args.out_dir / label / "responses.jsonl"
        write_jsonl(response_path, rows)
        report = run_answer_eval([args.gold], response_path)
        reports[label] = report
        write_report_files(report, args.out_dir / label / "answer_eval_report.json")

    control = reports["control"]["overall"]
    candidate = reports["candidate"]["overall"]
    candidate_latency = latency(responses["candidate"])
    outcome, checks = decision(control, candidate, p95_ms=candidate_latency["p95_ms"])
    summary = {
        "schema_version": "corpus-v2-generalization-gate-v1",
        "measurement_scope": "gold_conditioned_evidence_oracle_not_end_to_end_answer_quality",
        "warning": (
            "The offline generator copies Gold required_facts and expected_citations "
            "when their support chunks are present. Its fact/citation scores measure "
            "evidence coverage, not independent answer generation."
        ),
        "inputs": {
            "gold": str(args.gold),
            "gold_sha256": sha256_file(args.gold),
            "chunks": str(args.chunks),
            "chunks_sha256": sha256_file(args.chunks),
            "code_sha256": {
                path: sha256_file(Path(path))
                for path in (
                    "traffic_corpus/chunking/bm25.py",
                    "traffic_rag/query_understanding/query_decomposer.py",
                    "traffic_rag/query_understanding/legal_evidence_profiles.py",
                    "traffic_rag/runtime/retriever.py",
                )
            },
        },
        "config": {
            "top_k": args.top_k,
            "candidate_k": args.candidate_k,
            "variant": args.variant,
            "max_context_chunks": args.max_context_chunks,
        },
        "decision": outcome,
        "decision_scope": "candidate_vs_control_non_regression_only_not_product_promotion",
        "checks": checks,
        "control": control,
        "candidate": candidate,
        "latency": {
            "control": latency(responses["control"]),
            "candidate": candidate_latency,
        },
        "case_count": reports["candidate"]["evaluated_cases"],
    }
    (args.out_dir / "summary.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
        newline="\n",
    )
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return 0 if outcome == "pass" else 1


if __name__ == "__main__":
    raise SystemExit(main())
