"""H3 final retrieval gate for C3 routed_intent_rerank.

H3 is allowed to open the frozen H3 holdout exactly once after Gold Owner
approval, protocol registration, and hash verification. It intentionally does
not tune the candidate.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import platform
import shutil
import statistics
import subprocess
import sys
import time
from pathlib import Path
from typing import Any

import yaml

from traffic_corpus.chunking.bm25 import build_bm25_index
from traffic_eval.retrieval.phase4_targeted_rerank import (
    PRODUCTION_CONTROL,
    RESEARCH_REFERENCE,
    run_variant,
)
from traffic_eval.retrieval.ablation import evaluate_case, load_gold_cases, load_jsonl, summarize_results


CAMPAIGN = "H3"
CANDIDATE = "routed_intent_rerank"
VALID_DECISIONS = {"final_retrieval_pass", "keep_frozen_control", "invalid_run"}
SLA_P95_MS = 100.0


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def git_value(*args: str) -> str | None:
    try:
        return subprocess.run(["git", *args], check=True, capture_output=True, text=True).stdout.strip()
    except (OSError, subprocess.CalledProcessError):
        return None


def normalized(path: Path) -> str:
    return path.as_posix().lstrip("./")


def load_h3_manifest(path: Path) -> dict[str, Any]:
    manifest = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    if manifest.get("status") != "frozen":
        raise ValueError("H3 manifest is not frozen")
    if manifest.get("max_runs") != 1:
        raise ValueError("H3 manifest must declare max_runs=1")
    root = path.parent
    for rel, expected in (manifest.get("artifact_hashes") or {}).items():
        artifact = root / rel
        if artifact.is_file() and sha256_file(artifact) != expected:
            raise ValueError(f"H3 manifest hash mismatch: {rel}")
    return manifest


def validate_official_inputs(gold_paths: list[Path], h3_manifest: Path | None) -> dict[str, Any] | None:
    if len(gold_paths) != 1:
        raise ValueError("official H3 must use exactly one holdout file")
    if normalized(gold_paths[0]) != "evals/gold/h3/holdout-frozen.yaml":
        raise ValueError("official H3 may only use evals/gold/h3/holdout-frozen.yaml")
    if h3_manifest is None:
        raise ValueError("official H3 requires --h3-manifest")
    return load_h3_manifest(h3_manifest)


def validate_protocol(args: argparse.Namespace, *, official_h3_manifest: Path | None) -> dict[str, Any] | None:
    if args.protocol is None:
        return None
    protocol = yaml.safe_load(args.protocol.read_text(encoding="utf-8")) or {}
    if protocol.get("candidate", {}).get("name") != CANDIDATE:
        raise ValueError("protocol candidate does not match H3 candidate")
    if protocol.get("control", {}).get("name") != PRODUCTION_CONTROL:
        raise ValueError("protocol control does not match H3 control")
    if protocol.get("reference", {}).get("name") != RESEARCH_REFERENCE:
        raise ValueError("protocol reference does not match H3 reference")
    if set(protocol.get("valid_decisions") or []) != VALID_DECISIONS:
        raise ValueError("protocol valid decisions do not match H3 decision set")
    run_config = protocol.get("run_config") or {}
    if run_config.get("top_k") != args.top_k:
        raise ValueError("protocol top_k does not match command")
    if run_config.get("candidate_k") != args.candidate_k:
        raise ValueError("protocol candidate_k does not match command")
    if run_config.get("repeats") != args.repeats:
        raise ValueError("protocol repeats does not match command")
    if run_config.get("c2_reranker_allowed") is not False:
        raise ValueError("protocol must disallow C2 reranker")
    inputs = protocol.get("inputs") or {}
    corpus = inputs.get("corpus") or {}
    if corpus.get("path") and normalized(args.chunks) != normalized(Path(corpus["path"])):
        raise ValueError("protocol corpus path does not match command")
    if corpus.get("sha256") and sha256_file(args.chunks) != corpus["sha256"]:
        raise ValueError("protocol corpus hash mismatch")
    if args.mode == "official":
        holdout = inputs.get("h3_holdout") or {}
        if holdout.get("path") and normalized(args.gold[0]) != normalized(Path(holdout["path"])):
            raise ValueError("protocol holdout path does not match command")
        if holdout.get("sha256") and sha256_file(args.gold[0]) != holdout["sha256"]:
            raise ValueError("protocol holdout hash mismatch")
        if official_h3_manifest is None:
            raise ValueError("official H3 requires H3 manifest for protocol validation")
        if holdout.get("manifest") and normalized(official_h3_manifest) != normalized(Path(holdout["manifest"])):
            raise ValueError("protocol H3 manifest path does not match command")
        if holdout.get("manifest_sha256") and sha256_file(official_h3_manifest) != holdout["manifest_sha256"]:
            raise ValueError("protocol H3 manifest hash mismatch")
    thresholds = protocol.get("thresholds") or {}
    if float(thresholds.get("sla_p95_ms", SLA_P95_MS)) != SLA_P95_MS:
        raise ValueError("protocol SLA does not match H3 harness SLA")
    return protocol


def signature(rows: list[dict[str, Any]]) -> list[tuple[str, tuple[str, ...]]]:
    return [(str(row["id"]), tuple(str(chunk) for chunk in row.get("retrieved_chunk_ids", []))) for row in rows]


def run_once(
    *,
    variant: str,
    index: dict[str, Any],
    chunks_by_id: dict[str, dict[str, Any]],
    cases: list[dict[str, Any]],
    top_k: int,
    candidate_k: int,
) -> list[dict[str, Any]]:
    results = []
    for case in cases:
        started = time.perf_counter()
        rows, filters = run_variant(
            variant=variant,
            query=str(case["query"]),
            index=index,
            chunks_by_id=chunks_by_id,
            top_k=top_k,
            candidate_k=candidate_k,
        )
        elapsed_ms = (time.perf_counter() - started) * 1000
        result = evaluate_case(case, rows, top_k=top_k, elapsed_ms=elapsed_ms, filters=filters)
        result["variant"] = variant
        result["retrieved_chunk_ids"] = [str(row["chunk_id"]) for row in rows]
        return_rows = [
            {
                "chunk_id": str(row["chunk_id"]),
                "score": row.get("score"),
                "bm25_rank": row.get("bm25_rank"),
                "doc_id": row.get("doc_id"),
            }
            for row in rows
        ]
        result["retrieved_rows"] = return_rows
        results.append(result)
    return results


def case_regressions(candidate: list[dict[str, Any]], control: list[dict[str, Any]]) -> list[str]:
    candidate_by_key = {(row["dataset"], row["id"]): row for row in candidate}
    regressions = []
    for row in control:
        key = (row["dataset"], row["id"])
        if row["all_relevant_at_10"] and not candidate_by_key[key]["all_relevant_at_10"]:
            regressions.append(f"{key[0]}::{key[1]}")
    return sorted(regressions)


def run_gate(*, chunks_path: Path, gold_paths: list[Path], top_k: int, candidate_k: int, repeats: int) -> dict[str, Any]:
    chunks = load_jsonl(chunks_path)
    chunks_by_id = {str(chunk["chunk_id"]): chunk for chunk in chunks}
    cases = load_gold_cases(gold_paths)
    chunk_ids = set(chunks_by_id)
    missing = sorted({chunk for case in cases for chunk in case["relevant_chunk_ids"] if chunk not in chunk_ids})
    if missing:
        raise ValueError(f"gold set contains missing chunk ids: {missing[:10]}")
    index = build_bm25_index(chunks)
    variants = [PRODUCTION_CONTROL, RESEARCH_REFERENCE, CANDIDATE]
    all_rows: dict[str, list[dict[str, Any]]] = {}
    deterministic: dict[str, bool] = {}
    for variant in variants:
        repeated = [
            run_once(
                variant=variant,
                index=index,
                chunks_by_id=chunks_by_id,
                cases=cases,
                top_k=top_k,
                candidate_k=candidate_k,
            )
            for _ in range(repeats)
        ]
        first = repeated[0]
        for i, row in enumerate(first):
            row["latency_ms"] = statistics.median(run_rows[i]["latency_ms"] for run_rows in repeated)
        all_rows[variant] = first
        deterministic[variant] = all(signature(rows) == signature(first) for rows in repeated[1:])
    metrics = {variant: summarize_results(rows) for variant, rows in all_rows.items()}
    regressions_vs_control = case_regressions(all_rows[CANDIDATE], all_rows[PRODUCTION_CONTROL])
    regressions_vs_reference = case_regressions(all_rows[CANDIDATE], all_rows[RESEARCH_REFERENCE])
    checks = {
        "zero_regression_vs_control": not regressions_vs_control,
        "all_recall_gte_control": metrics[CANDIDATE]["all_recall_at_10"] >= metrics[PRODUCTION_CONTROL]["all_recall_at_10"],
        "chunk_recall_gte_control": metrics[CANDIDATE]["mean_relevant_chunk_recall_at_10"] >= metrics[PRODUCTION_CONTROL]["mean_relevant_chunk_recall_at_10"],
        "doc_recall_gte_control": metrics[CANDIDATE]["mean_supporting_doc_recall_at_10"] >= metrics[PRODUCTION_CONTROL]["mean_supporting_doc_recall_at_10"],
        "mrr_gte_control": metrics[CANDIDATE]["mrr_at_10"] >= metrics[PRODUCTION_CONTROL]["mrr_at_10"],
        "supporting_doc_r10_not_decrease": metrics[CANDIDATE]["mean_supporting_doc_recall_at_10"] >= metrics[PRODUCTION_CONTROL]["mean_supporting_doc_recall_at_10"],
        "p95_sla": metrics[CANDIDATE]["latency_ms_p95"] <= SLA_P95_MS,
        "determinism_candidate": deterministic[CANDIDATE],
        "determinism_control": deterministic[PRODUCTION_CONTROL],
        "no_missing_case": len(all_rows[CANDIDATE]) == len(cases) == len(all_rows[PRODUCTION_CONTROL]),
        "no_empty_result": metrics[CANDIDATE]["empty_result_rate"] == 0.0,
    }
    decision = "final_retrieval_pass" if all(checks.values()) else "keep_frozen_control"
    return {
        "campaign": CAMPAIGN,
        "candidate": CANDIDATE,
        "control": PRODUCTION_CONTROL,
        "reference": RESEARCH_REFERENCE,
        "top_k": top_k,
        "candidate_k": candidate_k,
        "repeats": repeats,
        "case_count": len(cases),
        "metrics": metrics,
        "rows": all_rows,
        "deterministic": deterministic,
        "regressions_vs_control": regressions_vs_control,
        "regressions_vs_reference": regressions_vs_reference,
        "checks": checks,
        "decision": decision,
    }


def write_jsonl(path: Path, rows: list[dict[str, Any]]) -> None:
    with path.open("w", encoding="utf-8") as stream:
        for row in rows:
            stream.write(json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n")


def write_per_case(path: Path, report: dict[str, Any]) -> None:
    control = {(row["dataset"], row["id"]): row for row in report["rows"][PRODUCTION_CONTROL]}
    candidate = {(row["dataset"], row["id"]): row for row in report["rows"][CANDIDATE]}
    fields = [
        "dataset",
        "id",
        "domain",
        "control_all_relevant",
        "candidate_all_relevant",
        "control_chunk_recall",
        "candidate_chunk_recall",
        "control_doc_recall",
        "candidate_doc_recall",
        "control_rank",
        "candidate_rank",
        "candidate_regression",
        "control_latency_ms",
        "candidate_latency_ms",
    ]
    with path.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=fields)
        writer.writeheader()
        for key in sorted(candidate):
            c = candidate[key]
            b = control[key]
            writer.writerow(
                {
                    "dataset": key[0],
                    "id": key[1],
                    "domain": c.get("category"),
                    "control_all_relevant": b["all_relevant_at_10"],
                    "candidate_all_relevant": c["all_relevant_at_10"],
                    "control_chunk_recall": b["relevant_chunk_recall_at_10"],
                    "candidate_chunk_recall": c["relevant_chunk_recall_at_10"],
                    "control_doc_recall": b["supporting_doc_recall_at_10"],
                    "candidate_doc_recall": c["supporting_doc_recall_at_10"],
                    "control_rank": b["rank"],
                    "candidate_rank": c["rank"],
                    "candidate_regression": bool(b["all_relevant_at_10"] and not c["all_relevant_at_10"]),
                    "control_latency_ms": b["latency_ms"],
                    "candidate_latency_ms": c["latency_ms"],
                }
            )


def write_artifacts(out_dir: Path, report: dict[str, Any], args: argparse.Namespace, h3_manifest: dict[str, Any] | None) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)
    if args.protocol and args.protocol.is_file():
        shutil.copyfile(args.protocol, out_dir / "h3-gate-protocol.yaml")
    write_jsonl(out_dir / "h3-control-run.jsonl", report["rows"][PRODUCTION_CONTROL])
    write_jsonl(out_dir / "h3-reference-run.jsonl", report["rows"][RESEARCH_REFERENCE])
    write_jsonl(out_dir / "h3-candidate-run.jsonl", report["rows"][CANDIDATE])
    write_per_case(out_dir / "h3-per-case-comparison.csv", report)
    (out_dir / "h3-metrics-summary.yaml").write_text(
        yaml.safe_dump(
            {
                "candidate": CANDIDATE,
                "control": PRODUCTION_CONTROL,
                "reference": RESEARCH_REFERENCE,
                "metrics": report["metrics"],
                "checks": report["checks"],
                "decision": report["decision"],
                "regressions_vs_control": report["regressions_vs_control"],
                "regressions_vs_reference": report["regressions_vs_reference"],
            },
            allow_unicode=True,
            sort_keys=False,
        ),
        encoding="utf-8",
    )
    (out_dir / "h3-determinism-report.yaml").write_text(
        yaml.safe_dump({"deterministic": report["deterministic"]}, sort_keys=False),
        encoding="utf-8",
    )
    manifest = {
        "campaign": CAMPAIGN,
        "mode": args.mode,
        "git": {
            "commit": git_value("rev-parse", "HEAD"),
            "branch": git_value("branch", "--show-current"),
            "dirty": bool(git_value("status", "--porcelain")),
        },
        "runtime": {"python": sys.version, "platform": platform.platform()},
        "command": [sys.executable, "-m", "research.h3_final_retrieval_gate", *sys.argv[1:]],
        "inputs": [{"path": str(path), "sha256": sha256_file(path), "bytes": path.stat().st_size} for path in [args.chunks, *args.gold]],
        "h3_manifest_status": h3_manifest.get("status") if h3_manifest else None,
        "candidate": CANDIDATE,
        "control": PRODUCTION_CONTROL,
        "reference": RESEARCH_REFERENCE,
        "top_k": args.top_k,
        "candidate_k": args.candidate_k,
        "repeats": args.repeats,
        "sla_p95_ms": SLA_P95_MS,
        "protocol_sha256": sha256_file(args.protocol) if args.protocol and args.protocol.is_file() else None,
    }
    (out_dir / "h3-official-run-manifest.yaml").write_text(
        yaml.safe_dump(manifest, allow_unicode=True, sort_keys=False),
        encoding="utf-8",
    )
    lines = [
        "# H3 final retrieval decision",
        "",
        f"Decision: `{report['decision']}`",
        "",
        f"- Candidate: `{CANDIDATE}`",
        f"- Control: `{PRODUCTION_CONTROL}`",
        f"- Cases: `{report['case_count']}`",
        f"- Top-k: `{report['top_k']}`",
        f"- Candidate-k: `{report['candidate_k']}`",
        "",
        "## Checks",
        "",
    ]
    for key, value in report["checks"].items():
        lines.append(f"- `{key}`: `{value}`")
    (out_dir / "h3-final-decision.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mode", choices=("rehearsal", "official"), required=True)
    parser.add_argument("--chunks", type=Path, default=Path("data/laws/chunks/corpus_v1_chunks.jsonl"))
    parser.add_argument("--gold", type=Path, nargs="+", required=True)
    parser.add_argument("--h3-manifest", type=Path)
    parser.add_argument("--protocol", type=Path)
    parser.add_argument("--out-dir", type=Path, required=True)
    parser.add_argument("--top-k", type=int, default=10)
    parser.add_argument("--candidate-k", type=int, default=50)
    parser.add_argument("--repeats", type=int, default=3)
    return parser


def main(argv: list[str] | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    args = build_parser().parse_args(argv)
    if args.mode == "official" and args.out_dir.exists() and any(args.out_dir.iterdir()):
        raise ValueError(f"official output directory already contains files: {args.out_dir}")
    h3_manifest = validate_official_inputs(args.gold, args.h3_manifest) if args.mode == "official" else None
    validate_protocol(args, official_h3_manifest=args.h3_manifest if args.mode == "official" else None)
    report = run_gate(
        chunks_path=args.chunks,
        gold_paths=args.gold,
        top_k=args.top_k,
        candidate_k=args.candidate_k,
        repeats=args.repeats,
    )
    if report["decision"] not in VALID_DECISIONS:
        raise AssertionError(report["decision"])
    write_artifacts(args.out_dir, report, args, h3_manifest)
    print(json.dumps({"decision": report["decision"], "checks": report["checks"], "metrics": report["metrics"]}, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
