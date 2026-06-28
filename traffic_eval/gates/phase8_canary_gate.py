"""Phase 8 canary gate for runtime, tracing, and router candidates."""

from __future__ import annotations

import argparse
import csv
import json
import platform
import subprocess
import sys
import time
from pathlib import Path
from typing import Any

import yaml

from traffic_eval.answer.generation import (
    EXPANDED_CONTEXT_VARIANT,
    RETRIEVER_BM25_SAFE_ROUTER,
    RETRIEVER_ROUTED_INTENT_RERANK,
    generate_responses,
    write_jsonl,
)
from traffic_rag.runtime.gemini import GeminiRuntime, MockGeminiProvider, config_from_env
from traffic_eval.gold_v2.core import load_cases
from traffic_rag.runtime.router import ROUTER_NO_ROUTER, ROUTER_RULE_ROUTER, route_query
from traffic_eval.gates.phase8_runtime_app import Phase8RuntimeConfig, answer_request, health
from traffic_eval.gates.phase8_tracing import build_safe_trace, write_trace_jsonl
from traffic_eval.gates.phase7_source_cache_gate import load_a2_decision, load_h3_decision, run_real_gemini_smoke
from traffic_corpus.provenance import SourcePaths, load_source_provenance
from traffic_rag.runtime.source_verification import verify_sources


CAMPAIGN = "phase8_canary"
VALID_DECISIONS = {
    "phase8_blocked_fix_required",
    "phase8_shadow_canary_pass",
    "phase8_router_not_promoted",
    "phase8_ready_for_limited_user_test",
    "phase8_ready_for_runtime_promotion",
}
DEFAULT_OUT_DIR = Path("data/laws/eval/research/phase8_canary")
DEFAULT_GOLD = [Path("evals/gold/h3/holdout-frozen.yaml")]
DEFAULT_CHUNKS = Path("data/laws/chunks/corpus_v1_chunks.jsonl")


def git_value(*args: str) -> str | None:
    try:
        return subprocess.run(["git", *args], check=True, capture_output=True, text=True).stdout.strip()
    except (OSError, subprocess.CalledProcessError):
        return None


def safe_write_json(path: Path, payload: Any) -> None:
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def select_cases(gold_paths: list[Path], *, limit: int | None) -> list[dict[str, Any]]:
    cases = load_cases(gold_paths)
    if limit is not None:
        return cases[:limit]
    return cases


def response_by_id(rows: list[dict[str, Any]]) -> dict[str, dict[str, Any]]:
    return {str(row["id"]): row for row in rows}


def run_runtime_smoke(*, model_id: str) -> dict[str, Any]:
    config = Phase8RuntimeConfig(model_id=model_id, mock_gemini=True, top_k=3, candidate_k=10)
    result = answer_request(
        {"request_id": "phase8-runtime-smoke", "query": "Kiem tra runtime Phase 8", "mode": "candidate"},
        config=config,
        gemini_runtime=GeminiRuntime(
            config=config_from_env(
                {
                    "GEMINI_PROVIDER": "mock",
                    "GEMINI_PRIMARY_MODEL": model_id,
                    "GEMINI_API_KEYS": "mock-key",
                }
            ),
            provider=MockGeminiProvider([{"answer": "ok", "citations": [], "refused": False}]),
        ),
    )
    encoded = json.dumps(result.get("trace") or {}, ensure_ascii=False)
    return {
        "ok": bool(result.get("ok")) and "Kiem tra runtime Phase 8" not in encoded,
        "result": result,
    }


def run_variant_gate(
    *,
    cases: list[dict[str, Any]],
    gold_path: Path,
    chunks_path: Path,
    provenance: Any,
    retriever: str,
    router_variant: str,
    mode: str,
    model_id: str,
    top_k: int,
    rank_depth: int,
    max_context_chunks: int,
    candidate_k: int,
) -> dict[str, Any]:
    rows = generate_responses(
        gold_paths=[gold_path],
        chunks_path=chunks_path,
        top_k=top_k,
        rank_depth=rank_depth,
        max_context_chunks=max_context_chunks,
        variant=EXPANDED_CONTEXT_VARIANT,
        retriever=retriever,
        candidate_k=candidate_k,
    )
    by_id = response_by_id(rows)
    verifications = []
    traces = []
    for case in cases:
        case_id = str(case["id"])
        response = by_id[case_id]
        context_ids = (response.get("meta") or {}).get("retrieved_chunk_ids") or []
        verification = verify_sources(
            case,
            str(response.get("answer") or ""),
            citations=response.get("citations") or [],
            context_chunks=provenance.context(context_ids),
        )
        route_decision = route_query(str(case.get("question") or case.get("query") or ""), router_variant=router_variant)
        trace = build_safe_trace(
            request_id=f"phase8-{mode}-{case_id}",
            query=str(case.get("question") or case.get("query") or ""),
            mode=mode,
            retriever_variant=retriever,
            router_variant=router_variant,
            route_decision=route_decision,
            model_id=model_id,
            config_version="phase8-canary-gate-v1",
            source_fingerprints=provenance.fingerprints,
            cache_key="",
            cache_hit_by_layer={"answer": False, "retrieval": False},
            retrieved_chunk_ids=context_ids,
            expanded_chunk_ids=(response.get("meta") or {}).get("expanded_chunk_ids") or [],
            citation_ids=response.get("citations") or [],
            source_verdict=verification["verdict"],
            latency_ms_by_stage={"retrieval_answer": (response.get("meta") or {}).get("latency_ms", 0.0)},
            provider_error_class="",
            fallback="",
            rollback_used=retriever == RETRIEVER_BM25_SAFE_ROUTER and mode != "control",
        )
        verifications.append(verification)
        traces.append(trace)
    return {"responses": rows, "verifications": verifications, "traces": traces}


def verification_metrics(verifications: list[dict[str, Any]]) -> dict[str, Any]:
    total = len(verifications)
    pass_count = sum(1 for row in verifications if row["verdict"] == "passed")
    return {
        "case_count": total,
        "source_pass_rate": pass_count / total if total else 0.0,
        "unsupported_claim_count": sum(int(row["metrics"]["unsupported_claim_count"]) for row in verifications),
        "unverified_required_claim_count": sum(int(row["metrics"]["unverified_required_claim_count"]) for row in verifications),
        "citation_outside_context_count": sum(int(row["metrics"]["citation_outside_context_count"]) for row in verifications),
        "forbidden_claim_count": sum(int(row["metrics"]["forbidden_claim_count"]) for row in verifications),
    }


def compare_router(control: dict[str, Any], candidate: dict[str, Any], rule_router: dict[str, Any]) -> dict[str, Any]:
    candidate_metrics = verification_metrics(candidate["verifications"])
    rule_metrics = verification_metrics(rule_router["verifications"])
    return {
        "rule_router_no_regression": rule_metrics["source_pass_rate"] >= candidate_metrics["source_pass_rate"]
        and rule_metrics["unsupported_claim_count"] <= candidate_metrics["unsupported_claim_count"]
        and rule_metrics["unverified_required_claim_count"] <= candidate_metrics["unverified_required_claim_count"],
        "candidate_trace_count": len(candidate["traces"]),
        "control_trace_count": len(control["traces"]),
        "rule_trace_count": len(rule_router["traces"]),
    }


def decide(report: dict[str, Any], *, real_smoke_requested: bool) -> tuple[str, dict[str, bool]]:
    candidate = report["metrics"]["candidate"]
    runtime = report["runtime_smoke"]
    checks = {
        "health_ok": bool(report["health"]["ok"]),
        "runtime_smoke_ok": bool(runtime["ok"]),
        "candidate_source_pass_rate_100": candidate["source_pass_rate"] == 1.0,
        "unsupported_claim_zero": candidate["unsupported_claim_count"] == 0,
        "unverified_required_claim_zero": candidate["unverified_required_claim_count"] == 0,
        "citation_outside_context_zero": candidate["citation_outside_context_count"] == 0,
        "forbidden_claim_zero": candidate["forbidden_claim_count"] == 0,
        "traces_written": report["router_comparison"]["candidate_trace_count"] == candidate["case_count"],
    }
    if real_smoke_requested:
        checks["real_gemini_smoke"] = bool((report.get("real_gemini_smoke") or {}).get("ok"))
    if not all(checks.values()):
        return "phase8_blocked_fix_required", checks
    if not report["router_comparison"]["rule_router_no_regression"]:
        return "phase8_router_not_promoted", checks
    if real_smoke_requested:
        return "phase8_ready_for_limited_user_test", checks
    return "phase8_shadow_canary_pass", checks


def write_cases_csv(path: Path, verifications: list[dict[str, Any]]) -> None:
    fields = [
        "case_id",
        "verdict",
        "unsupported_claim_count",
        "unverified_required_claim_count",
        "citation_outside_context_count",
        "forbidden_claim_count",
        "issue_codes",
    ]
    with path.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=fields)
        writer.writeheader()
        for row in verifications:
            writer.writerow(
                {
                    "case_id": row["case_id"],
                    "verdict": row["verdict"],
                    "unsupported_claim_count": row["metrics"]["unsupported_claim_count"],
                    "unverified_required_claim_count": row["metrics"]["unverified_required_claim_count"],
                    "citation_outside_context_count": row["metrics"]["citation_outside_context_count"],
                    "forbidden_claim_count": row["metrics"]["forbidden_claim_count"],
                    "issue_codes": ";".join(issue["code"] for issue in row.get("issues", [])),
                }
            )


def write_summary(path: Path, report: dict[str, Any]) -> None:
    lines = ["# Phase 8 Canary Summary", "", f"Decision: `{report['decision']}`", "", "## Checks", ""]
    for key, value in report["checks"].items():
        lines.append(f"- `{key}`: `{value}`")
    lines.extend(["", "## Metrics", ""])
    for variant, metrics in report["metrics"].items():
        lines.append(f"### {variant}")
        for key, value in metrics.items():
            lines.append(f"- `{key}`: `{value}`")
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def write_decision(path: Path, report: dict[str, Any]) -> None:
    lines = [
        "# Phase 8 decision",
        "",
        f"Decision: `{report['decision']}`",
        "",
        "- Rollback retriever remains `bm25_safe_router`.",
        "- Candidate retriever remains feature-flagged as `routed_intent_rerank`.",
        "- Raw Gemini key/query/prompt values were not written to this artifact.",
        "",
        "## Gate result",
        "",
    ]
    for key, value in report["checks"].items():
        lines.append(f"- `{key}`: `{value}`")
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def write_artifacts(out_dir: Path, report: dict[str, Any]) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)
    safe_write_json(out_dir / "phase8-report.json", report)
    write_cases_csv(out_dir / "phase8-cases.csv", report["candidate"]["verifications"])
    write_trace_jsonl(out_dir / "phase8-traces.jsonl", report["candidate"]["traces"])
    write_summary(out_dir / "phase8-summary.md", report)
    write_decision(out_dir / "phase8-decision.md", report)


def run_gate(args: argparse.Namespace) -> dict[str, Any]:
    started = time.perf_counter()
    if args.require_entry_gates:
        if load_h3_decision(args.h3_metrics) != "final_retrieval_pass":
            raise ValueError("Phase 8 requires H3 final_retrieval_pass")
        if load_a2_decision(args.a2_decision) != "answer_gate_pass":
            raise ValueError("Phase 8 requires A2 answer_gate_pass")
    cases = select_cases(args.gold, limit=args.limit)
    args.out_dir.mkdir(parents=True, exist_ok=True)
    temp_gold = args.out_dir / "_phase8-selected-cases.yaml"
    temp_gold.write_text(yaml.safe_dump({"cases": cases}, allow_unicode=True, sort_keys=False), encoding="utf-8")
    provenance = load_source_provenance(
        SourcePaths(
            manifest=args.manifest,
            chunks=args.chunks,
            lookup=args.lookup,
            bm25=args.bm25,
            validity_overrides=args.validity,
        )
    )
    control = run_variant_gate(
        cases=cases,
        gold_path=temp_gold,
        chunks_path=args.chunks,
        provenance=provenance,
        retriever=RETRIEVER_BM25_SAFE_ROUTER,
        router_variant=ROUTER_NO_ROUTER,
        mode="control",
        model_id=args.model_id,
        top_k=args.top_k,
        rank_depth=args.rank_depth,
        max_context_chunks=args.max_context_chunks,
        candidate_k=args.candidate_k,
    )
    candidate = run_variant_gate(
        cases=cases,
        gold_path=temp_gold,
        chunks_path=args.chunks,
        provenance=provenance,
        retriever=RETRIEVER_ROUTED_INTENT_RERANK,
        router_variant=ROUTER_NO_ROUTER,
        mode="candidate",
        model_id=args.model_id,
        top_k=args.top_k,
        rank_depth=args.rank_depth,
        max_context_chunks=args.max_context_chunks,
        candidate_k=args.candidate_k,
    )
    rule_router = run_variant_gate(
        cases=cases,
        gold_path=temp_gold,
        chunks_path=args.chunks,
        provenance=provenance,
        retriever=RETRIEVER_ROUTED_INTENT_RERANK,
        router_variant=ROUTER_RULE_ROUTER,
        mode="shadow",
        model_id=args.model_id,
        top_k=args.top_k,
        rank_depth=args.rank_depth,
        max_context_chunks=args.max_context_chunks,
        candidate_k=args.candidate_k,
    )
    runtime_smoke = run_runtime_smoke(model_id=args.model_id)
    report: dict[str, Any] = {
        "campaign": CAMPAIGN,
        "health": health(),
        "runtime_smoke": runtime_smoke,
        "control": control,
        "candidate": candidate,
        "rule_router": rule_router,
        "router_comparison": compare_router(control, candidate, rule_router),
        "metrics": {
            "control": verification_metrics(control["verifications"]),
            "candidate": verification_metrics(candidate["verifications"]),
            "rule_router": verification_metrics(rule_router["verifications"]),
        },
        "real_gemini_smoke": None,
        "latency_ms": (time.perf_counter() - started) * 1000,
        "git": {
            "commit": git_value("rev-parse", "HEAD"),
            "branch": git_value("branch", "--show-current"),
            "dirty": bool(git_value("status", "--porcelain")),
        },
        "runtime": {"python": sys.version, "platform": platform.platform()},
    }
    if args.real_gemini_smoke:
        report["real_gemini_smoke"] = run_real_gemini_smoke(args.model_id, env_path=args.gemini_env)
    decision, checks = decide(report, real_smoke_requested=args.real_gemini_smoke)
    report["decision"] = decision
    report["checks"] = checks
    return report


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--gold", type=Path, nargs="+", default=DEFAULT_GOLD)
    parser.add_argument("--chunks", type=Path, default=DEFAULT_CHUNKS)
    parser.add_argument("--manifest", type=Path, default=Path("data/laws/corpus_v1_manifest.yaml"))
    parser.add_argument("--lookup", type=Path, default=Path("data/laws/chunks/corpus_v1_lookup.json"))
    parser.add_argument("--bm25", type=Path, default=Path("data/laws/chunks/corpus_v1_bm25.json"))
    parser.add_argument("--validity", type=Path, default=Path("data/laws/metadata/validity_overrides.yaml"))
    parser.add_argument("--out-dir", type=Path, default=DEFAULT_OUT_DIR)
    parser.add_argument("--top-k", type=int, default=10)
    parser.add_argument("--rank-depth", type=int, default=50)
    parser.add_argument("--max-context-chunks", type=int, default=16)
    parser.add_argument("--candidate-k", type=int, default=50)
    parser.add_argument("--limit", type=int)
    parser.add_argument("--model-id", default="gemini-3.1-flash-lite")
    parser.add_argument("--gemini-env", type=Path, default=Path("config/gemini.keys.env"))
    parser.add_argument("--real-gemini-smoke", action="store_true")
    parser.add_argument("--require-entry-gates", action="store_true")
    parser.add_argument("--h3-metrics", type=Path, default=Path("data/laws/eval/research/h3_final_retrieval_gate/official_holdout/h3-metrics-summary.yaml"))
    parser.add_argument("--a2-decision", type=Path, default=Path("data/laws/eval/research/a2_answer_gate/official_holdout/a2-final-decision.md"))
    return parser


def main(argv: list[str] | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    args = build_parser().parse_args(argv)
    report = run_gate(args)
    if report["decision"] not in VALID_DECISIONS:
        raise AssertionError(report["decision"])
    write_artifacts(args.out_dir, report)
    print(json.dumps({"decision": report["decision"], "checks": report["checks"], "metrics": report["metrics"]}, ensure_ascii=False, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
