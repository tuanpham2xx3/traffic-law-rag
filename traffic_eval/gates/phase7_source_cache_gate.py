"""Phase 7 source verification, cache, and Gemini smoke gate."""

from __future__ import annotations

import argparse
import csv
import hashlib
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
from traffic_rag.runtime.cache import CacheIdentity, FileJsonRAGCache, build_cache_key
from traffic_corpus.provenance import SourcePaths, load_source_provenance
from traffic_rag.runtime.source_verification import VERIFIER_VERSION, verify_sources


CAMPAIGN = "phase7_source_cache"
CONTROL = RETRIEVER_BM25_SAFE_ROUTER
CANDIDATE = RETRIEVER_ROUTED_INTENT_RERANK
GENERATOR = EXPANDED_CONTEXT_VARIANT
VALID_DECISIONS = {"phase7_blocked_fix_required", "phase7_pass_shadow_only", "phase7_ready_for_canary"}
DEFAULT_OUT_DIR = Path("data/laws/eval/research/phase7_source_cache")
DEFAULT_GOLD = [Path("evals/gold/h3/holdout-frozen.yaml")]
DEFAULT_CHUNKS = Path("data/laws/chunks/corpus_v1_chunks.jsonl")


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


def safe_write_json(path: Path, payload: Any) -> None:
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def load_h3_decision(path: Path) -> str:
    metrics = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    return str(metrics.get("decision") or "")


def load_a2_decision(path: Path) -> str:
    text = path.read_text(encoding="utf-8")
    marker = "Decision: `"
    if marker not in text:
        return ""
    return text.split(marker, 1)[1].split("`", 1)[0]


def select_cases(gold_paths: list[Path], *, limit: int | None) -> list[dict[str, Any]]:
    cases = load_cases(gold_paths)
    if limit is not None:
        return cases[:limit]
    return cases


def response_by_id(rows: list[dict[str, Any]]) -> dict[str, dict[str, Any]]:
    return {str(row["id"]): row for row in rows}


def run_cache_checks(
    *,
    cache_dir: Path,
    cases: list[dict[str, Any]],
    source_fingerprints: dict[str, str | None],
    model_id: str,
    prompt_version: str,
    verifier_version: str,
) -> dict[str, Any]:
    cache = FileJsonRAGCache(cache_dir / "phase7-cache.json")
    checks = []
    normalized_fingerprints = {key: str(value or "") for key, value in source_fingerprints.items()}
    for case in cases[: min(5, len(cases))]:
        identity = CacheIdentity(
            query=str(case.get("question") or case.get("query") or ""),
            retriever_variant=CANDIDATE,
            top_k=10,
            candidate_k=50,
            rank_depth=50,
            max_context_chunks=16,
            context_policy="phase6_7_article_sibling_rank_backfill_v1",
            answer_generator_variant=GENERATOR,
            gemini_model_id=model_id,
            prompt_version=prompt_version,
            source_verifier_version=verifier_version,
            source_fingerprints=normalized_fingerprints,
        )
        key = build_cache_key(identity, namespace="answer")
        payload = {"case_id": case["id"], "value": "warm-check", "fingerprints": normalized_fingerprints}
        cache.set(identity, namespace="answer", value=payload)
        cold = cache.get(identity, namespace="answer")
        stale = dict(normalized_fingerprints)
        stale["chunks_sha256"] = "stale-" + str(stale.get("chunks_sha256") or "")
        stale_identity = CacheIdentity(
            query=identity.query,
            retriever_variant=identity.retriever_variant,
            top_k=identity.top_k,
            candidate_k=identity.candidate_k,
            rank_depth=identity.rank_depth,
            max_context_chunks=identity.max_context_chunks,
            context_policy=identity.context_policy,
            answer_generator_variant=identity.answer_generator_variant,
            gemini_model_id=identity.gemini_model_id,
            prompt_version=identity.prompt_version,
            source_verifier_version=identity.source_verifier_version,
            source_fingerprints=stale,
        )
        stale_read = cache.get(stale_identity, namespace="answer")
        checks.append(
            {
                "case_id": str(case["id"]),
                "key": key,
                "cold_warm_match": cold == payload,
                "stale_miss": stale_read is None,
            }
        )
    return {
        "checks": checks,
        "cold_warm_output_identity": all(row["cold_warm_match"] for row in checks),
        "stale_invalidation": all(row["stale_miss"] for row in checks),
    }


def run_mock_gemini_smoke(model_id: str) -> dict[str, Any]:
    runtime = GeminiRuntime(
        config=config_from_env(
            {
                "GEMINI_PROVIDER": "mock",
                "GEMINI_PRIMARY_MODEL": model_id,
                "GEMINI_API_KEYS": "mock-key",
                "GEMINI_MAX_RETRIES_PER_KEY": "1",
            }
        ),
        provider=MockGeminiProvider(
            [
                {
                    "answer": "Mock answer.",
                    "citations": ["MOCK::chunk"],
                    "refused": False,
                }
            ]
        ),
    )
    result = runtime.generate(
        prompt="Return a short answer.",
        request_id="phase7-mock-smoke",
        query="mock query must not appear in metadata",
    )
    metadata = result["meta"]
    return {
        "ok": result["ok"] is True
        and metadata["request_id"] == "phase7-mock-smoke"
        and "mock query" not in json.dumps(metadata, ensure_ascii=False),
        "metadata": metadata,
    }


def run_real_gemini_smoke(model_id: str, *, env_path: Path) -> dict[str, Any]:
    config = config_from_env({}, env_path=env_path)
    if config.model_id != model_id:
        model_id = config.model_id
    runtime = GeminiRuntime(config=config)
    result = runtime.generate(
        prompt=(
            "Return strict JSON only with keys answer, citations, refused. "
            "Answer this smoke check with answer='ok', citations=[], refused=false."
        ),
        request_id="phase7-real-gemini-smoke",
        query="phase7 real smoke",
    )
    metadata = result["meta"]
    return {
        "ok": bool(result.get("ok")) and "phase7 real smoke" not in json.dumps(metadata, ensure_ascii=False),
        "metadata": metadata,
        "error": result.get("error"),
    }


def compute_gate_metrics(verifications: list[dict[str, Any]], cache_summary: dict[str, Any], gemini_summary: dict[str, Any]) -> dict[str, Any]:
    total = len(verifications)
    unsupported = sum(int(row["metrics"]["unsupported_claim_count"]) for row in verifications)
    unverified = sum(int(row["metrics"]["unverified_required_claim_count"]) for row in verifications)
    outside_context = sum(int(row["metrics"]["citation_outside_context_count"]) for row in verifications)
    forbidden = sum(int(row["metrics"]["forbidden_claim_count"]) for row in verifications)
    source_pass = sum(1 for row in verifications if row["verdict"] == "passed")
    return {
        "case_count": total,
        "source_verification_pass_rate": source_pass / total if total else 0.0,
        "unsupported_claim_count": unsupported,
        "unverified_required_claim_count": unverified,
        "citation_outside_context_count": outside_context,
        "forbidden_claim_count": forbidden,
        "cold_warm_output_identity": bool(cache_summary["cold_warm_output_identity"]),
        "stale_invalidation": bool(cache_summary["stale_invalidation"]),
        "mock_gemini_smoke": bool(gemini_summary["mock"]["ok"]),
        "real_gemini_smoke": bool((gemini_summary.get("real") or {}).get("ok")) if "real" in gemini_summary else None,
    }


def decide(metrics: dict[str, Any], *, real_smoke_requested: bool) -> tuple[str, dict[str, bool]]:
    checks = {
        "source_verification_pass_rate_100": metrics["source_verification_pass_rate"] == 1.0,
        "unsupported_claim_zero": metrics["unsupported_claim_count"] == 0,
        "unverified_required_claim_zero": metrics["unverified_required_claim_count"] == 0,
        "citation_outside_context_zero": metrics["citation_outside_context_count"] == 0,
        "forbidden_claim_zero": metrics["forbidden_claim_count"] == 0,
        "cold_warm_output_identity": bool(metrics["cold_warm_output_identity"]),
        "stale_invalidation": bool(metrics["stale_invalidation"]),
        "mock_gemini_smoke": bool(metrics["mock_gemini_smoke"]),
    }
    if real_smoke_requested:
        checks["real_gemini_smoke"] = bool(metrics["real_gemini_smoke"])
    if not all(checks.values()):
        return "phase7_blocked_fix_required", checks
    if not real_smoke_requested:
        return "phase7_pass_shadow_only", checks
    return "phase7_ready_for_canary", checks


def write_per_case(path: Path, verifications: list[dict[str, Any]]) -> None:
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
    lines = [
        "# Phase 7 Source/Cache/Gemini Summary",
        "",
        f"Decision: `{report['decision']}`",
        "",
        "## Checks",
        "",
    ]
    for key, value in report["checks"].items():
        lines.append(f"- `{key}`: `{value}`")
    lines.extend(["", "## Metrics", ""])
    for key, value in report["metrics"].items():
        lines.append(f"- `{key}`: `{value}`")
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def write_decision(path: Path, report: dict[str, Any]) -> None:
    lines = [
        "# Phase 7 decision",
        "",
        f"Decision: `{report['decision']}`",
        "",
        "- Rollback retriever remains `bm25_safe_router`.",
        "- Candidate retriever remains feature-flagged as `routed_intent_rerank`.",
        "- Real Gemini key values were not written to this artifact.",
        "",
        "## Gate result",
        "",
    ]
    for key, value in report["checks"].items():
        lines.append(f"- `{key}`: `{value}`")
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def run_gate(args: argparse.Namespace) -> dict[str, Any]:
    started = time.perf_counter()
    if args.require_entry_gates:
        if load_h3_decision(args.h3_metrics) != "final_retrieval_pass":
            raise ValueError("Phase 7 requires H3 final_retrieval_pass")
        if load_a2_decision(args.a2_decision) != "answer_gate_pass":
            raise ValueError("Phase 7 requires A2 answer_gate_pass")

    cases = select_cases(args.gold, limit=args.limit)
    temp_gold = args.out_dir / "_phase7-selected-cases.yaml"
    args.out_dir.mkdir(parents=True, exist_ok=True)
    temp_gold.write_text(yaml.safe_dump({"cases": cases}, allow_unicode=True, sort_keys=False), encoding="utf-8")

    responses = generate_responses(
        gold_paths=[temp_gold],
        chunks_path=args.chunks,
        top_k=args.top_k,
        rank_depth=args.rank_depth,
        max_context_chunks=args.max_context_chunks,
        variant=GENERATOR,
        retriever=args.retriever,
        candidate_k=args.candidate_k,
    )
    responses_path = args.out_dir / "phase7-responses.jsonl"
    write_jsonl(responses_path, responses)
    by_id = response_by_id(responses)

    provenance = load_source_provenance(
        SourcePaths(
            manifest=args.manifest,
            chunks=args.chunks,
            lookup=args.lookup,
            bm25=args.bm25,
            validity_overrides=args.validity,
        )
    )
    verifications = [
        verify_sources(
            case,
            str(by_id[str(case["id"])].get("answer") or ""),
            citations=by_id[str(case["id"])].get("citations") or [],
            context_chunks=provenance.context((by_id[str(case["id"])].get("meta") or {}).get("retrieved_chunk_ids") or []),
        )
        for case in cases
        if str(case["id"]) in by_id
    ]
    cache_summary = run_cache_checks(
        cache_dir=args.out_dir / "cache",
        cases=cases,
        source_fingerprints=provenance.fingerprints,
        model_id=args.model_id,
        prompt_version=args.prompt_version,
        verifier_version=args.verifier_version,
    )
    gemini_summary: dict[str, Any] = {"mock": run_mock_gemini_smoke(args.model_id)}
    if args.real_gemini_smoke:
        gemini_summary["real"] = run_real_gemini_smoke(args.model_id, env_path=args.gemini_env)
    metrics = compute_gate_metrics(verifications, cache_summary, gemini_summary)
    decision, checks = decide(metrics, real_smoke_requested=args.real_gemini_smoke)
    report = {
        "campaign": CAMPAIGN,
        "decision": decision,
        "checks": checks,
        "metrics": metrics,
        "retriever": args.retriever,
        "answer_generator": GENERATOR,
        "model_id": args.model_id,
        "prompt_version": args.prompt_version,
        "verifier_version": args.verifier_version,
        "source_fingerprints": provenance.fingerprints,
        "cache": cache_summary,
        "gemini": gemini_summary,
        "verifications": verifications,
        "latency_ms": (time.perf_counter() - started) * 1000,
        "git": {
            "commit": git_value("rev-parse", "HEAD"),
            "branch": git_value("branch", "--show-current"),
            "dirty": bool(git_value("status", "--porcelain")),
        },
        "runtime": {"python": sys.version, "platform": platform.platform()},
    }
    return report


def write_artifacts(out_dir: Path, report: dict[str, Any]) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)
    safe_write_json(out_dir / "phase7-report.json", report)
    write_per_case(out_dir / "phase7-cases.csv", report["verifications"])
    write_summary(out_dir / "phase7-summary.md", report)
    write_decision(out_dir / "phase7-decision.md", report)
    with (out_dir / "phase7-debug-replay.jsonl").open("w", encoding="utf-8") as stream:
        for row in report["verifications"]:
            stream.write(
                json.dumps(
                    {
                        "case_id": row["case_id"],
                        "verdict": row["verdict"],
                        "claims": row["claims"],
                        "issues": row["issues"],
                    },
                    ensure_ascii=False,
                    sort_keys=True,
                )
                + "\n"
            )


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--gold", type=Path, nargs="+", default=DEFAULT_GOLD)
    parser.add_argument("--chunks", type=Path, default=DEFAULT_CHUNKS)
    parser.add_argument("--manifest", type=Path, default=Path("data/laws/corpus_v1_manifest.yaml"))
    parser.add_argument("--lookup", type=Path, default=Path("data/laws/chunks/corpus_v1_lookup.json"))
    parser.add_argument("--bm25", type=Path, default=Path("data/laws/chunks/corpus_v1_bm25.json"))
    parser.add_argument("--validity", type=Path, default=Path("data/laws/metadata/validity_overrides.yaml"))
    parser.add_argument("--out-dir", type=Path, default=DEFAULT_OUT_DIR)
    parser.add_argument("--retriever", choices=[CONTROL, CANDIDATE], default=CANDIDATE)
    parser.add_argument("--top-k", type=int, default=10)
    parser.add_argument("--rank-depth", type=int, default=50)
    parser.add_argument("--max-context-chunks", type=int, default=16)
    parser.add_argument("--candidate-k", type=int, default=50)
    parser.add_argument("--limit", type=int)
    parser.add_argument("--model-id", default="gemini-3.1-flash-lite")
    parser.add_argument("--prompt-version", default="phase7-source-cache-prompt-v1")
    parser.add_argument("--verifier-version", default=VERIFIER_VERSION)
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
