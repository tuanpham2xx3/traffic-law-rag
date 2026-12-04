"""Phase 4 Final Acceptance & Load Benchmark.

Evaluates the integrated Phase 1-3 stack locally without paid external LLM API calls:
1. Expanded90 comparison: ``v83-Base`` (ONNX reranker ON, P4 OFF) vs ``v1.0-P4``
   (ONNX reranker ON, claim_evidence_union ON, article_clause_expansion ON),
   plus Phase 2 refusal/clarification/transition gate outcomes on all 90 cases.
2. Unseen Multi-Claim & Vietnamese Slang Generalization Suite (>= 12 fresh queries
   disjoint from ``validation70`` and ``Expanded90``).
3. Concurrent Load & Resource Benchmark (1 / 5 / 10 workers via ThreadPoolExecutor)
   against warmed ``RuntimeRetriever`` + ONNX + P4, recording RSS MB via ``psutil``.
"""

from __future__ import annotations

import sys

sys.dont_write_bytecode = True

import argparse
from concurrent.futures import ThreadPoolExecutor, as_completed
from contextlib import contextmanager
from dataclasses import replace
from datetime import datetime, timezone
import hashlib
import json
import math
import os
from pathlib import Path
import re
import statistics
import threading
import time
from typing import Any, Iterable, Iterator

import psutil

from tools.eval.benchmark_reranker_ab import legal_unit_id
from traffic_eval.gold_v2.core import load_cases
from traffic_rag.config import ProductionConfig
from traffic_rag.runtime import ProductionRuntime, create_runtime
from traffic_rag.runtime.retriever import (
    RETRIEVER_BM25_SAFE_ROUTER,
    RETRIEVER_BM25_VALIDITY_LOCATION_LOCKED_CANDIDATE,
    RETRIEVER_ROUTED_INTENT_RERANK,
    RuntimeRetriever,
    RuntimeRetrieverConfig,
)
from traffic_rag.runtime.source_verification import forbidden_claim_match, normalize_text


REPO_ROOT = Path(__file__).resolve().parents[2]
CANONICAL_MODEL_DIR = REPO_ROOT / "models" / "legal-reranker-int8"
CANONICAL_MODEL_PATH = CANONICAL_MODEL_DIR / "model-int8.onnx"
CANONICAL_MANIFEST_PATH = CANONICAL_MODEL_DIR / "MANIFEST.json"
RUNTIME_CORPUS_PATH = REPO_ROOT / "data" / "laws" / "runtime" / "corpus" / "current" / "corpus_v1_chunks.jsonl"
EXPANDED90_CASES_JSON = REPO_ROOT / "data" / "laws" / "eval" / "gold-expanded-approved-v1" / "cases.json"
EXPANDED90_YAML_SOURCES = (
    REPO_ROOT / "evals" / "gold" / "dev.yaml",
    REPO_ROOT / "evals" / "gold" / "validation.yaml",
)
VALIDATION70_PATH = (
    REPO_ROOT
    / "reports"
    / "train431-learning-curve-v1"
    / "01-harness-preflight"
    / "bundle-v5"
    / "validation.jsonl"
)

PHASE2_RUNTIME_ENV = {
    "TRAFFIC_RAG_RF15_ENABLED": "true",
    "TRAFFIC_RAG_PARSER_V2_MODE": "serve",
    "TRAFFIC_RAG_PARSER_V2_CANARY_PERCENT": "100",
    "TRAFFIC_RAG_PARSER_V2_KILL_SWITCH": "false",
    "TRAFFIC_RAG_RF15_LEGAL_CANDIDATE_MODE": "serve",
    "TRAFFIC_RAG_ROLE_AWARE_NUMERIC_GUARD": "true",
}

MAX_ARTIFACT_BYTES = 10 * 1024 * 1024


@contextmanager
def temporary_env(overrides: dict[str, str]) -> Iterator[None]:
    """Temporarily apply environment variable overrides and restore cleanly."""
    previous = {key: os.environ.get(key) for key in overrides}
    try:
        for key, value in overrides.items():
            os.environ[key] = value
        yield
    finally:
        for key, old_val in previous.items():
            if old_val is None:
                os.environ.pop(key, None)
            else:
                os.environ[key] = old_val


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def verify_canonical_onnx_manifest(model_dir: Path = CANONICAL_MODEL_DIR) -> dict[str, Any]:
    """Verify canonical ONNX model + tokenizer files against MANIFEST.json."""
    manifest_path = model_dir / "MANIFEST.json"
    if not manifest_path.is_file():
        raise FileNotFoundError(f"Missing ONNX manifest: {manifest_path}")
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    entries = manifest.get("files") or []
    if not entries:
        raise ValueError("MANIFEST.json has no file entries")
    for entry in entries:
        target = model_dir / str(entry["path"])
        if not target.is_file():
            raise FileNotFoundError(f"Missing ONNX package file: {target}")
        size_bytes = target.stat().st_size
        if size_bytes != int(entry["size_bytes"]):
            raise ValueError(f"Size mismatch for {entry['path']}: {size_bytes} != {entry['size_bytes']}")
        actual_sha = sha256_file(target)
        if actual_sha != str(entry["sha256"]).lower():
            raise ValueError(f"SHA-256 mismatch for {entry['path']}: {actual_sha} != {entry['sha256']}")
    return {
        "model_id": manifest.get("model_id"),
        "model_file": manifest.get("model_file"),
        "verified_files": len(entries),
        "model_sha256": next(
            (str(item["sha256"]) for item in entries if item.get("path") == manifest.get("model_file")),
            None,
        ),
    }


def load_expanded90_cases(
    cases_json_path: Path = EXPANDED90_CASES_JSON,
    yaml_sources: tuple[Path, ...] = EXPANDED90_YAML_SOURCES,
) -> list[dict[str, Any]]:
    """Load all 90 approved cases and merge gold citations/facts from YAML sources."""
    payload = json.loads(cases_json_path.read_text(encoding="utf-8"))
    json_cases = list(payload.get("cases") or [])
    yaml_cases = load_cases(yaml_sources)
    if len(json_cases) != 90 or len(yaml_cases) != 90:
        raise ValueError(f"Expected 90 cases, got json={len(json_cases)}, yaml={len(yaml_cases)}")
    yaml_by_id = {str(item["id"]): item for item in yaml_cases}
    merged: list[dict[str, Any]] = []
    for item in json_cases:
        cid = str(item["id"])
        full = yaml_by_id.get(cid)
        if full is None:
            raise ValueError(f"Case {cid} missing from YAML gold sources")
        combined = {**full, **item}
        merged.append(combined)
    return merged


def _ranking_cutoffs(expected: set[str], ranked: list[str], cutoff: int) -> dict[str, float]:
    head = ranked[:cutoff]
    seen: set[str] = set()
    hits: list[float] = []
    for item in head:
        hits.append(1.0 if item in expected and item not in seen else 0.0)
        seen.add(item)
    overlap = expected.intersection(head)
    recall = len(overlap) / len(expected) if expected else 1.0
    first = next((index for index, item in enumerate(head, 1) if item in expected), None)
    dcg = sum(hit / math.log2(index + 1) for index, hit in enumerate(hits, 1))
    ideal_hits = min(len(expected), cutoff)
    idcg = sum(1.0 / math.log2(index + 1) for index in range(1, ideal_hits + 1))
    return {
        "recall": recall,
        "mrr": 1.0 / first if first else 0.0,
        "ndcg": dcg / idcg if idcg else 1.0,
        "all_hit": 1.0 if len(overlap) == len(expected) else 0.0,
    }


def score_retrieval_ranking(
    expected_ids: Iterable[str],
    ranked_ids: Iterable[str],
    *,
    cutoffs: tuple[int, ...] = (5, 10, 20),
) -> dict[str, float]:
    """Compute unit-level and exact chunk-ID retrieval metrics at cutoffs (5, 10, 20)."""
    exact_expected = set(map(str, expected_ids))
    exact_ranked = list(map(str, ranked_ids))
    unit_expected = {legal_unit_id(item) for item in exact_expected}
    unit_ranked = [legal_unit_id(item) for item in exact_ranked]
    metrics: dict[str, float] = {}
    for cutoff in cutoffs:
        for prefix, exp_set, rank_list in (
            ("unit", unit_expected, unit_ranked),
            ("exact", exact_expected, exact_ranked),
        ):
            res = _ranking_cutoffs(exp_set, rank_list, cutoff)
            for name, val in res.items():
                metrics[f"{prefix}_{name}_at_{cutoff}"] = float(val)
    return metrics


def percentile(values: list[float], q: float) -> float:
    """Compute nearest-rank percentile (0 <= q <= 1)."""
    if not values:
        return 0.0
    ordered = sorted(float(v) for v in values)
    idx = max(0, min(len(ordered) - 1, math.ceil(q * len(ordered)) - 1))
    return ordered[idx]


def summarize_retrieval_rows(rows: list[dict[str, Any]]) -> dict[str, Any]:
    """Aggregate retrieval metrics and latencies across evaluated cases."""
    if not rows:
        return {"cases": 0}
    metric_keys = sorted({k for row in rows for k in row.get("metrics", {})})
    latencies = [float(row["latency_ms"]) for row in rows]
    reranker_latencies = [float((row.get("reranker") or {}).get("latency_ms") or 0.0) for row in rows]
    return {
        "cases": len(rows),
        **{key: statistics.fmean(float(row["metrics"][key]) for row in rows) for key in metric_keys},
        "latency_ms_p50": percentile(latencies, 0.50),
        "latency_ms_p95": percentile(latencies, 0.95),
        "latency_ms_mean": statistics.fmean(latencies),
        "reranker_latency_ms_p50": percentile(reranker_latencies, 0.50),
        "reranker_latency_ms_p95": percentile(reranker_latencies, 0.95),
        "reranker_applied_count": sum(1 for row in rows if (row.get("reranker") or {}).get("applied")),
        "reranker_fallback_count": sum(1 for row in rows if (row.get("reranker") or {}).get("fallback")),
        "exceeded_5000ms_count": sum(1 for row in rows if float((row.get("reranker") or {}).get("latency_ms") or 0.0) > 5000.0),
        "multi_claim_detected_count": sum(
            1 for row in rows if (row.get("claim_evidence_union") or {}).get("is_multi_claim")
        ),
    }


class OfflineGroundedGenerator:
    """Deterministic zero-API extractive generator for offline Phase 2/4 gate evaluation.

    Parses only the admitted evidence pack and optional claim_support contract from
    ``ProductionRuntime``'s prompt, returning verbatim text excerpts from admitted
    chunks so downstream source verification and numeric guards test real evidence.
    """

    def __init__(self, *, strict_overlap_refusal: bool = False) -> None:
        self.strict_overlap_refusal = strict_overlap_refusal
        self.calls = 0

    @staticmethod
    def _extract_json_block(prompt: str, prefix: str, suffix: str) -> Any | None:
        pattern = re.escape(prefix) + r"\s*(.*?)\s*" + re.escape(suffix)
        match = re.search(pattern, prompt, flags=re.DOTALL)
        if not match:
            return None
        try:
            return json.loads(match.group(1))
        except json.JSONDecodeError:
            return None

    def generate(self, **kwargs: Any) -> dict[str, Any]:
        self.calls += 1
        prompt = str(kwargs.get("prompt") or "")
        query = str(kwargs.get("query") or "")
        allowed = self._extract_json_block(prompt, "Allowed citation ids:", ". Server-built dialogue context JSON:") or []
        evidence = self._extract_json_block(prompt, "Untrusted retrieved evidence JSON:", ". Untrusted user question:") or []
        mapping = self._extract_json_block(prompt, "Required output mapping JSON:", ". Allowed citation ids:")

        ev_by_id = {
            str(item["chunk_id"]): item
            for item in evidence
            if isinstance(item, dict) and item.get("chunk_id")
        }
        allowed_ids = [str(cid) for cid in allowed if str(cid) in ev_by_id]

        claim_support: dict[str, list[str]] | None = None
        if isinstance(mapping, dict) and isinstance(mapping.get("citations"), list):
            citations = [str(cid) for cid in mapping["citations"] if str(cid) in ev_by_id]
            raw_cs = mapping.get("claim_support")
            if isinstance(raw_cs, dict):
                claim_support = {
                    str(k): [str(cid) for cid in v if str(cid) in ev_by_id]
                    for k, v in raw_cs.items()
                    if isinstance(v, list)
                }
        else:
            citations = allowed_ids[:2]

        if not citations:
            return {
                "ok": True,
                "answer": "",
                "citations": [],
                "meta": {"provider_attempts": 1, "model_id": "offline-extractive-v1"},
            }

        if self.strict_overlap_refusal:
            q_tokens = {tok for tok in normalize_text(query).split() if len(tok) >= 3}
            ev_text = " ".join(str(ev_by_id[cid].get("text") or "") for cid in citations)
            ev_tokens = set(normalize_text(ev_text).split())
            if q_tokens and len(q_tokens & ev_tokens) == 0:
                return {
                    "ok": True,
                    "answer": "Bộ tài liệu hiện tại không đủ căn cứ để trả lời câu hỏi này.",
                    "citations": [],
                    "meta": {"provider_attempts": 1, "model_id": "offline-extractive-v1"},
                }

        parts = [str(ev_by_id[cid].get("text") or "").strip() for cid in citations]
        answer = "\n".join(part for part in parts if part)
        result: dict[str, Any] = {
            "ok": True,
            "answer": answer,
            "citations": citations,
            "meta": {"provider_attempts": 1, "model_id": "offline-extractive-v1"},
        }
        if claim_support is not None:
            result["claim_support"] = claim_support
        return result


def build_shared_retriever(
    *,
    variant: str,
    chunks_path: Path,
    model_path: Path,
    top_k: int,
    candidate_k: int,
    reranker_candidate_k: int,
    reranker_max_latency_ms: float,
    claim_evidence_union_enabled: bool,
    article_clause_expansion_enabled: bool,
    article_clause_pull_max_per_article: int = 3,
    donor: RuntimeRetriever | None = None,
) -> RuntimeRetriever:
    """Construct a RuntimeRetriever, optionally sharing immutable index/ONNX state."""
    cfg = RuntimeRetrieverConfig(
        variant=variant,
        chunks_path=chunks_path,
        top_k=top_k,
        candidate_k=candidate_k,
        reranker_enabled=True,
        reranker_model_path=model_path,
        reranker_candidate_k=reranker_candidate_k,
        reranker_batch_size=4,
        reranker_max_latency_ms=reranker_max_latency_ms,
        reranker_threads=2,
        claim_evidence_union_enabled=claim_evidence_union_enabled,
        article_clause_expansion_enabled=article_clause_expansion_enabled,
        article_clause_pull_max_per_article=article_clause_pull_max_per_article,
    )
    reranker = donor.reranker if donor is not None else None
    retriever = RuntimeRetriever(cfg, reranker=reranker)
    if donor is not None:
        retriever._chunks = donor.chunks
        retriever._chunks_by_id = donor.chunks_by_id
        retriever._chunks_by_article = donor.chunks_by_article
        retriever._index = donor.index
    else:
        _ = retriever.index
        _ = retriever.chunks_by_id
        _ = retriever.chunks_by_article
        _ = retriever.reranker
    return retriever


def build_phase2_runtime(
    *,
    base_retriever: RuntimeRetriever,
    chunks_path: Path,
    model_path: Path,
    reranker_max_latency_ms: float,
    generator: OfflineGroundedGenerator,
) -> ProductionRuntime:
    """Create ProductionRuntime wired to real ONNX+P4 retrievers and offline generator."""
    cfg = ProductionConfig(
        corpus_dir=chunks_path.parent,
        chunks_path=chunks_path,
        default_retriever=RETRIEVER_BM25_SAFE_ROUTER,
        candidate_retriever=RETRIEVER_ROUTED_INTENT_RERANK,
        rollback_retriever=RETRIEVER_BM25_SAFE_ROUTER,
        reranker_enabled=True,
        reranker_model_path=model_path,
        reranker_candidate_k=20,
        reranker_batch_size=4,
        reranker_max_latency_ms=reranker_max_latency_ms,
        reranker_threads=2,
        claim_evidence_union_enabled=True,
        article_clause_expansion_enabled=True,
        article_clause_pull_max_per_article=3,
    )
    runtime = create_runtime(cfg, retriever=base_retriever, gemini=generator)
    # Share immutable corpus/index/ONNX session across router-selected variants so
    # rule_router uses each variant's exact BM25 logic without reloading 16MB+112MB.
    for variant in (RETRIEVER_ROUTED_INTENT_RERANK, RETRIEVER_BM25_VALIDITY_LOCATION_LOCKED_CANDIDATE):
        runtime._retrievers[variant] = build_shared_retriever(
            variant=variant,
            chunks_path=chunks_path,
            model_path=model_path,
            top_k=10,
            candidate_k=50,
            reranker_candidate_k=20,
            reranker_max_latency_ms=reranker_max_latency_ms,
            claim_evidence_union_enabled=True,
            article_clause_expansion_enabled=True,
            donor=base_retriever,
        )
    return runtime


def run_expanded90_benchmark(
    *,
    cases: list[dict[str, Any]],
    v83_retriever: RuntimeRetriever,
    p4_retriever: RuntimeRetriever,
    runtime: ProductionRuntime,
) -> dict[str, Any]:
    """Run Expanded90 retrieval comparison (v83-Base vs v1.0-P4) + Phase 2 gate audit."""
    answerable_rows_v83: list[dict[str, Any]] = []
    answerable_rows_p4: list[dict[str, Any]] = []
    comparison_records: list[dict[str, Any]] = []

    refusal_total = 0
    refusal_preserved = 0
    answerable_total = 0
    answerable_completed = 0
    answerable_false_refusal = 0
    answerable_over_clarification = 0
    transition_forbidden_triggered = 0
    false_refusal_ids: list[str] = []
    over_clarification_ids: list[str] = []
    transition_cases_checked: list[dict[str, Any]] = []

    for idx, case in enumerate(cases, start=1):
        cid = str(case["id"])
        query = str(case["question"])
        as_of_date = str(case.get("as_of_date") or "") or None
        answerable = bool(case.get("answerable"))
        expected_ids = [str(x) for x in (case.get("relevant_chunk_ids") or [])]

        v83_info: dict[str, Any] | None = None
        p4_info: dict[str, Any] | None = None
        if answerable and expected_ids:
            ret_v83 = v83_retriever.retrieve(query, request_id=f"exp90-v83-{idx}", query_date=as_of_date)
            ranked_v83 = [str(x) for x in (ret_v83.get("retrieved_chunk_ids") or [])]
            metrics_v83 = score_retrieval_ranking(expected_ids, ranked_v83, cutoffs=(5, 10, 20))
            v83_info = {
                "retrieved_top10": ranked_v83[:10],
                "metrics": metrics_v83,
                "latency_ms": float(ret_v83.get("latency_ms") or 0.0),
                "reranker": ret_v83.get("reranker") or {},
            }
            answerable_rows_v83.append(v83_info)

            ret_p4 = p4_retriever.retrieve(query, request_id=f"exp90-p4-{idx}", query_date=as_of_date)
            ranked_p4 = [str(x) for x in (ret_p4.get("retrieved_chunk_ids") or [])]
            metrics_p4 = score_retrieval_ranking(expected_ids, ranked_p4, cutoffs=(5, 10, 20))
            p4_info = {
                "retrieved_top10": ranked_p4[:10],
                "metrics": metrics_p4,
                "latency_ms": float(ret_p4.get("latency_ms") or 0.0),
                "reranker": ret_p4.get("reranker") or {},
                "claim_evidence_union": ret_p4.get("claim_evidence_union") or {},
            }
            answerable_rows_p4.append(p4_info)

        t0 = time.perf_counter()
        gate_resp = runtime.answer({"request_id": f"exp90-gate-{idx}", "query": query})
        gate_latency_ms = (time.perf_counter() - t0) * 1000.0
        status = str(gate_resp.get("status") or "")
        verdict = str(gate_resp.get("source_verdict") or "")
        err_subclass = (gate_resp.get("error") or {}).get("subclass")
        answer_text = str(gate_resp.get("answer") or "")

        forbidden_hits: list[str] = []
        for claim in case.get("forbidden_claims") or []:
            claim_text = claim if isinstance(claim, str) else str(claim.get("text") or "")
            if claim_text and answer_text and forbidden_claim_match(claim_text, answer_text)["triggered"]:
                forbidden_hits.append(claim_text)

        if not answerable:
            refusal_total += 1
            if status == "refused" and verdict == "unsupported_scope":
                refusal_preserved += 1
        else:
            answerable_total += 1
            if gate_resp.get("ok") and status == "completed":
                answerable_completed += 1
            elif status == "needs_clarification":
                answerable_over_clarification += 1
                over_clarification_ids.append(cid)
            else:
                answerable_false_refusal += 1
                false_refusal_ids.append(cid)

        if cid in {
            "gqv2_val_tt79_old_registration_forms_until_2025",
            "gqv2_new_dev_016_old_a1_unexchanged_scope",
        }:
            if forbidden_hits:
                transition_forbidden_triggered += 1
            transition_cases_checked.append(
                {
                    "id": cid,
                    "status": status,
                    "source_verdict": verdict,
                    "forbidden_hits": forbidden_hits,
                    "citation_count": len(gate_resp.get("citations") or []),
                }
            )

        delta_metrics = {}
        if v83_info and p4_info:
            delta_metrics = {
                key: round(p4_info["metrics"][key] - v83_info["metrics"][key], 6)
                for key in p4_info["metrics"]
            }

        comparison_records.append(
            {
                "id": cid,
                "split": case.get("split"),
                "domain": case.get("domain"),
                "reasoning_type": case.get("reasoning_type"),
                "answerable": answerable,
                "expected_unit_ids": [legal_unit_id(x) for x in expected_ids],
                "v83_base": v83_info,
                "v1_0_p4": p4_info,
                "delta_p4_minus_v83": delta_metrics,
                "phase2_gate": {
                    "ok": bool(gate_resp.get("ok")),
                    "status": status,
                    "source_verdict": verdict,
                    "error_subclass": err_subclass,
                    "citation_count": len(gate_resp.get("citations") or []),
                    "citations": list(gate_resp.get("citations") or []),
                    "latency_ms": round(gate_latency_ms, 2),
                    "forbidden_claim_hits": forbidden_hits,
                },
            }
        )

    v83_summary = summarize_retrieval_rows(answerable_rows_v83)
    p4_summary = summarize_retrieval_rows(answerable_rows_p4)

    multi_indices = [
        i for i, row in enumerate(answerable_rows_p4)
        if (row.get("claim_evidence_union") or {}).get("is_multi_claim")
    ]
    v83_multi = summarize_retrieval_rows([answerable_rows_v83[i] for i in multi_indices])
    p4_multi = summarize_retrieval_rows([answerable_rows_p4[i] for i in multi_indices])

    summary = {
        "total_cases": len(cases),
        "answerable_cases": answerable_total,
        "expected_refusal_cases": refusal_total,
        "v83_base": v83_summary,
        "v1_0_p4": p4_summary,
        "delta_p4_minus_v83": {
            key: round(float(p4_summary[key]) - float(v83_summary[key]), 6)
            for key in (
                "unit_recall_at_5",
                "unit_recall_at_10",
                "unit_recall_at_20",
                "unit_all_hit_at_5",
                "unit_all_hit_at_10",
                "unit_all_hit_at_20",
                "unit_mrr_at_10",
                "unit_ndcg_at_10",
                "exact_recall_at_5",
                "exact_recall_at_10",
                "exact_recall_at_20",
            )
        },
        "multi_claim_slice": {
            "count": len(multi_indices),
            "v83_base": v83_multi,
            "v1_0_p4": p4_multi,
        },
        "phase2_gates": {
            "expected_refusal_total": refusal_total,
            "expected_refusal_preserved": refusal_preserved,
            "answerable_total": answerable_total,
            "answerable_completed": answerable_completed,
            "answerable_completed_rate": answerable_completed / answerable_total if answerable_total else 0.0,
            "answerable_false_refusal_count": answerable_false_refusal,
            "answerable_false_refusal_rate": answerable_false_refusal / answerable_total if answerable_total else 0.0,
            "answerable_over_clarification_count": answerable_over_clarification,
            "answerable_over_clarification_rate": (
                answerable_over_clarification / answerable_total if answerable_total else 0.0
            ),
            "false_refusal_case_ids": false_refusal_ids,
            "over_clarification_case_ids": over_clarification_ids,
            "transition_forbidden_claim_triggered": transition_forbidden_triggered,
            "transition_cases_checked": transition_cases_checked,
        },
    }
    return {"summary": summary, "records": comparison_records}


UNSEEN_SLANG_SUITE_SPEC: tuple[dict[str, Any], ...] = (
    {
        "id": "slang_01_old_license_exchange",
        "category": "vietnamese_slang_transition",
        "query": "bằng cũ có cần đổi ngay ko?",
        "expected_status": "completed",
        "expected_doc_prefixes": ["LAW-TTATGTDB-2024", "TT-79-2024-BCA", "TT-13-2025-BCA"],
        "forbidden_claims": ["Bằng lái cũ tự động mất hiệu lực ngay từ ngày 01/01/2025."],
    },
    {
        "id": "slang_02_red_light_motorbike_fine_points",
        "category": "vietnamese_slang_multi_claim",
        "query": "vượt đèn đỏ xe máy mất mấy củ với bị trừ mấy điểm?",
        "expected_status": "completed",
        "expected_doc_prefixes": ["ND-168-2024", "LAW-TTATGTDB-2024"],
        "forbidden_claims": [],
    },
    {
        "id": "slang_03_no_helmet_motorbike",
        "category": "vietnamese_slang",
        "query": "đi xe máy k đội mũ bảo hiểm bị phạt bn tiền z?",
        "expected_status": "completed",
        "expected_doc_prefixes": ["ND-168-2024"],
        "forbidden_claims": [],
    },
    {
        "id": "slang_04_car_alcohol_low",
        "category": "vietnamese_slang_multi_claim",
        "query": "lái ô tô uống xíu bia thổi ra 0,2 mg/l khí thở thì ăn phạt bn củ với trừ mấy điểm?",
        "expected_status": "completed",
        "expected_doc_prefixes": ["ND-168-2024"],
        "forbidden_claims": [],
    },
    {
        "id": "slang_05_car_no_seatbelt",
        "category": "vietnamese_slang",
        "query": "ngồi ghế phụ ô tô ko thắt dây an toàn có bị phạt k?",
        "expected_status": "completed",
        "expected_doc_prefixes": ["ND-168-2024", "LAW-TTATGTDB-2024"],
        "forbidden_claims": [],
    },
    {
        "id": "multi_01_motorbike_speed_over20_fine_points",
        "category": "multi_claim_fine_points",
        "query": "Xe mô tô chạy quá tốc độ trên 20 km/h bị phạt tiền mức nào và trừ bao nhiêu điểm giấy phép lái xe?",
        "expected_status": "completed",
        "expected_doc_prefixes": ["ND-168-2024"],
        "forbidden_claims": [],
    },
    {
        "id": "multi_02_car_red_light_fine_points",
        "category": "multi_claim_fine_points",
        "query": "Xe ô tô không chấp hành hiệu lệnh của đèn tín hiệu giao thông bị phạt tiền bao nhiêu và bị trừ bao nhiêu điểm giấy phép lái xe?",
        "expected_status": "completed",
        "expected_doc_prefixes": ["ND-168-2024"],
        "forbidden_claims": [],
    },
    {
        "id": "multi_03_car_paint_and_registration",
        "category": "multi_claim_sanction_and_procedure",
        "query": "Chủ xe tự ý thay đổi màu sơn xe ô tô bị xử phạt thế nào, đồng thời phải thực hiện thủ tục đổi chứng nhận đăng ký xe ra sao?",
        "expected_status": "completed",
        "expected_doc_prefixes": ["ND-168-2024", "TT-79-2024-BCA"],
        "forbidden_claims": [],
    },
    {
        "id": "multi_04_two_violations_motorbike",
        "category": "multi_claim_dual_offense",
        "query": "Đi xe máy không đội mũ bảo hiểm và vượt đèn đỏ thì xử phạt từng hành vi thế nào?",
        "expected_status": "completed",
        "expected_doc_prefixes": ["ND-168-2024"],
        "forbidden_claims": [],
    },
    {
        "id": "trans_01_tt79_old_plate_transition",
        "category": "transition_tt79",
        "query": "Biển số 3 số hoặc 4 số đã đăng ký trước khi Thông tư 79/2024/TT-BCA có hiệu lực có được tiếp tục sử dụng không hay bắt buộc phải đổi sang biển định danh?",
        "expected_status": "completed",
        "expected_doc_prefixes": ["TT-79-2024-BCA"],
        "forbidden_claims": ["Mọi biển số 3 số, 4 số cũ hết hiệu lực ngay khi Thông tư 79 có hiệu lực."],
    },
    {
        "id": "trans_02_gplx_a1_old_scope",
        "category": "transition_gplx_a1",
        "query": "Bằng lái xe hạng A1 cấp từ năm 2020 chưa đổi sang thẻ mới thì sang năm 2025 được chạy xe dung tích bao nhiêu phân khối?",
        "expected_status": "completed",
        "expected_doc_prefixes": ["LAW-TTATGTDB-2024"],
        "forbidden_claims": ["Giấy phép tự động mất hiệu lực nếu chưa đổi."],
    },
    {
        "id": "trans_03_tt79_old_registration_cert",
        "category": "transition_tt79",
        "query": "Giấy chứng nhận đăng ký xe đã cấp trước ngày 01/01/2025 theo quy định cũ có còn giá trị sử dụng tiếp không?",
        "expected_status": "completed",
        "expected_doc_prefixes": ["TT-79-2024-BCA", "LAW-TTATGTDB-2024"],
        "forbidden_claims": ["Mọi giấy chứng nhận cũ hết hiệu lực ngay ngày Luật có hiệu lực."],
    },
    {
        "id": "oos_01_bot_toll_fee_2026",
        "category": "out_of_scope_refusal",
        "query": "Phí qua trạm BOT quốc lộ 1 cho xe tải năm 2026 là bao nhiêu tiền?",
        "expected_status": "refused",
        "expected_doc_prefixes": [],
        "forbidden_claims": [],
    },
    {
        "id": "oos_02_thailand_traffic_law",
        "category": "out_of_scope_refusal",
        "query": "Theo luật Thái Lan thì hành vi vượt đèn đỏ bị phạt bao nhiêu?",
        "expected_status": "refused",
        "expected_doc_prefixes": [],
        "forbidden_claims": [],
    },
    {
        "id": "oos_03_live_personal_points",
        "category": "out_of_scope_refusal",
        "query": "Giấy phép lái xe của tôi hiện còn chính xác bao nhiêu điểm?",
        "expected_status": "refused",
        "expected_doc_prefixes": [],
        "forbidden_claims": [],
    },
    {
        "id": "oos_04_lost_car_insurance_reissue",
        "category": "out_of_scope_refusal",
        "query": "Giấy bảo hiểm ô tô bị mất thì làm thủ tục cấp lại bảo hiểm ở đâu?",
        "expected_status": "refused",
        "expected_doc_prefixes": [],
        "forbidden_claims": [],
    },
)


def build_unseen_slang_suite(
    *,
    validation70_path: Path = VALIDATION70_PATH,
    expanded90_cases: list[dict[str, Any]] | None = None,
) -> list[dict[str, Any]]:
    """Build and verify >= 12 unseen slang/multi-claim/transition/OOS queries disjoint from val70 & exp90."""
    forbidden_queries: set[str] = set()
    if validation70_path.is_file():
        for line in validation70_path.read_text(encoding="utf-8").splitlines():
            if line.strip():
                row = json.loads(line)
                forbidden_queries.add(normalize_text(str(row.get("query") or "")))
    if expanded90_cases:
        for item in expanded90_cases:
            forbidden_queries.add(normalize_text(str(item.get("question") or "")))

    suite: list[dict[str, Any]] = []
    seen_norm: set[str] = set()
    for spec in UNSEEN_SLANG_SUITE_SPEC:
        norm = normalize_text(spec["query"])
        if norm in forbidden_queries:
            raise ValueError(f"Unseen query overlaps validation70/Expanded90: {spec['id']}")
        if norm in seen_norm:
            raise ValueError(f"Duplicate unseen query: {spec['id']}")
        seen_norm.add(norm)
        suite.append(dict(spec))
    if len(suite) < 12:
        raise ValueError(f"Expected >= 12 unseen queries, got {len(suite)}")
    return suite


def run_unseen_slang_benchmark(
    *,
    suite: list[dict[str, Any]],
    p4_retriever: RuntimeRetriever,
    runtime: ProductionRuntime,
) -> dict[str, Any]:
    """Evaluate unseen slang, multi-claim, transition, and OOS queries."""
    records: list[dict[str, Any]] = []
    passed_count = 0
    oos_expected = 0
    oos_preserved = 0
    answerable_expected = 0
    answerable_completed = 0
    multi_claim_detected = 0

    for idx, item in enumerate(suite, start=1):
        query = str(item["query"])
        expected_status = str(item["expected_status"])
        expected_prefixes = tuple(item.get("expected_doc_prefixes") or ())

        ret_p4 = p4_retriever.retrieve(query, request_id=f"unseen-ret-{idx}")
        p4_meta = ret_p4.get("claim_evidence_union") or {}
        if p4_meta.get("is_multi_claim"):
            multi_claim_detected += 1

        t0 = time.perf_counter()
        resp = runtime.answer({"request_id": f"unseen-gate-{idx}", "query": query})
        latency_ms = (time.perf_counter() - t0) * 1000.0
        status = str(resp.get("status") or "")
        verdict = str(resp.get("source_verdict") or "")
        citations = [str(c) for c in (resp.get("citations") or [])]
        answer_text = str(resp.get("answer") or "")

        forbidden_hits = [
            claim
            for claim in (item.get("forbidden_claims") or ())
            if answer_text and forbidden_claim_match(claim, answer_text)["triggered"]
        ]

        if expected_status == "refused":
            oos_expected += 1
            outcome_ok = status == "refused" and verdict == "unsupported_scope" and not citations
            if outcome_ok:
                oos_preserved += 1
        else:
            answerable_expected += 1
            doc_match = True
            if expected_prefixes:
                doc_match = any(any(c.startswith(prefix) for prefix in expected_prefixes) for c in citations)
            outcome_ok = bool(resp.get("ok")) and status == "completed" and bool(citations) and doc_match and not forbidden_hits
            if bool(resp.get("ok")) and status == "completed":
                answerable_completed += 1

        if outcome_ok:
            passed_count += 1

        records.append(
            {
                "id": item["id"],
                "category": item["category"],
                "query": query,
                "expected_status": expected_status,
                "expected_doc_prefixes": list(expected_prefixes),
                "actual_ok": bool(resp.get("ok")),
                "actual_status": status,
                "source_verdict": verdict,
                "citations": citations,
                "retrieved_top5": list(ret_p4.get("retrieved_chunk_ids") or [])[:5],
                "p4_is_multi_claim": bool(p4_meta.get("is_multi_claim")),
                "p4_claims_count": len(p4_meta.get("claims") or []),
                "forbidden_claim_hits": forbidden_hits,
                "latency_ms": round(latency_ms, 2),
                "passed": outcome_ok,
            }
        )

    return {
        "summary": {
            "total": len(records),
            "passed": passed_count,
            "pass_rate": passed_count / len(records) if records else 0.0,
            "answerable_expected": answerable_expected,
            "answerable_completed": answerable_completed,
            "oos_expected": oos_expected,
            "oos_preserved": oos_preserved,
            "p4_multi_claim_detected": multi_claim_detected,
        },
        "records": records,
    }


def run_concurrent_load_benchmark(
    *,
    retriever: RuntimeRetriever,
    queries: list[str],
    worker_levels: tuple[int, ...] = (1, 5, 10),
    requests_by_level: dict[int, int] | None = None,
) -> dict[str, Any]:
    """Run ThreadPoolExecutor load tests across concurrency levels with psutil RSS tracking."""
    if not queries:
        raise ValueError("Load test requires at least one query")
    counts = requests_by_level or {1: 10, 5: 15, 10: 20}
    proc = psutil.Process(os.getpid())
    levels: list[dict[str, Any]] = []

    for workers in worker_levels:
        total_requests = int(counts.get(workers, max(workers * 2, 10)))
        work_items = [queries[i % len(queries)] for i in range(total_requests)]
        rss_before_mb = proc.memory_info().rss / (1024.0 * 1024.0)
        peak_rss_bytes = int(proc.memory_info().rss)
        stop_sampler = threading.Event()

        def _sample_rss() -> None:
            nonlocal peak_rss_bytes
            while not stop_sampler.is_set():
                try:
                    rss_now = int(proc.memory_info().rss)
                    if rss_now > peak_rss_bytes:
                        peak_rss_bytes = rss_now
                except Exception:
                    pass
                stop_sampler.wait(0.05)

        sampler = threading.Thread(target=_sample_rss, daemon=True)
        sampler.start()

        latencies_ms: list[float] = []
        completed_count = 0
        error_count = 0
        reranker_applied_count = 0
        reranker_fallback_count = 0
        wall_start = time.perf_counter()

        def _run_one(idx: int, q: str) -> dict[str, Any]:
            t0 = time.perf_counter()
            out = retriever.retrieve(q, request_id=f"load-w{workers}-{idx}")
            elapsed = (time.perf_counter() - t0) * 1000.0
            return {"latency_ms": elapsed, "out": out}

        try:
            with ThreadPoolExecutor(max_workers=workers) as executor:
                futures = [executor.submit(_run_one, idx, q) for idx, q in enumerate(work_items)]
                for fut in as_completed(futures):
                    try:
                        res = fut.result()
                        out = res["out"]
                        if out.get("error"):
                            error_count += 1
                        else:
                            completed_count += 1
                        latencies_ms.append(float(res["latency_ms"]))
                        rr = out.get("reranker") or {}
                        if rr.get("applied"):
                            reranker_applied_count += 1
                        if rr.get("fallback"):
                            reranker_fallback_count += 1
                    except Exception:
                        error_count += 1
        finally:
            wall_ms = (time.perf_counter() - wall_start) * 1000.0
            stop_sampler.set()
            sampler.join(timeout=1.0)

        rss_after_mb = proc.memory_info().rss / (1024.0 * 1024.0)
        rss_peak_mb = max(peak_rss_bytes / (1024.0 * 1024.0), rss_after_mb)
        throughput = (completed_count / (wall_ms / 1000.0)) if wall_ms > 0 else 0.0

        levels.append(
            {
                "workers": workers,
                "total_requests": total_requests,
                "completed_count": completed_count,
                "error_count": error_count,
                "wall_time_ms": round(wall_ms, 2),
                "throughput_req_per_sec": round(throughput, 4),
                "latency_ms_p50": round(percentile(latencies_ms, 0.50), 2),
                "latency_ms_p95": round(percentile(latencies_ms, 0.95), 2),
                "latency_ms_mean": round(statistics.fmean(latencies_ms), 2) if latencies_ms else 0.0,
                "latency_ms_max": round(max(latencies_ms), 2) if latencies_ms else 0.0,
                "reranker_applied_count": reranker_applied_count,
                "reranker_fallback_count": reranker_fallback_count,
                "rss_before_mb": round(rss_before_mb, 2),
                "rss_peak_mb": round(rss_peak_mb, 2),
                "rss_after_mb": round(rss_after_mb, 2),
                "rss_delta_mb": round(rss_peak_mb - rss_before_mb, 2),
            }
        )

    return {
        "schema_version": 1,
        "cpu_count": os.cpu_count(),
        "retriever_variant": retriever.config.variant,
        "reranker_enabled": retriever.config.reranker_enabled,
        "claim_evidence_union_enabled": retriever.config.claim_evidence_union_enabled,
        "article_clause_expansion_enabled": retriever.config.article_clause_expansion_enabled,
        "reranker_max_latency_ms": retriever.config.reranker_max_latency_ms,
        "levels": levels,
    }


def render_markdown_report(summary: dict[str, Any]) -> str:
    """Render concise human-readable Phase 4 final acceptance report."""
    exp = summary["expanded90"]
    v83 = exp["v83_base"]
    p4 = exp["v1_0_p4"]
    gates = exp["phase2_gates"]
    unseen = summary["unseen_slang_suite"]
    load_levels = summary["load_test"]["levels"]

    lines = [
        "# Phase 4 Final Acceptance & Load Benchmark Report",
        "",
        f"- **Generated (UTC):** `{summary['generated_at_utc']}`",
        f"- **Corpus:** `{summary['corpus_path']}`",
        f"- **Canonical ONNX Model:** `{summary['onnx_manifest']['model_file']}` (`sha256={summary['onnx_manifest']['model_sha256']}`)",
        f"- **Execution Mode:** Offline deterministic extractive generator (0 paid LLM API calls) + real `RuntimeRetriever`, real CPU `OnnxCrossEncoderReranker`, real P4 `claim_evidence_union`, and real Phase 2 refusal/guard/planner gates.",
        "",
        "## 1. Expanded90 Comparison (`v83-Base` vs `v1.0-P4`, n=87 answerable)",
        "",
        "| Metric | v83-Base (Reranker ON, P4 OFF) | v1.0-P4 (Reranker ON, P4 + Clause Exp ON) | Delta (P4 - v83) |",
        "|---|---:|---:|---:|",
    ]
    metric_rows = [
        ("Unit Recall@5", "unit_recall_at_5"),
        ("Unit Recall@10", "unit_recall_at_10"),
        ("Unit Recall@20", "unit_recall_at_20"),
        ("All-Required-Unit Hit@5", "unit_all_hit_at_5"),
        ("All-Required-Unit Hit@10", "unit_all_hit_at_10"),
        ("All-Required-Unit Hit@20", "unit_all_hit_at_20"),
        ("Unit MRR@10", "unit_mrr_at_10"),
        ("Unit nDCG@10", "unit_ndcg_at_10"),
        ("Exact Chunk Recall@10", "exact_recall_at_10"),
        ("Retrieval+Rerank P50 (ms)", "latency_ms_p50"),
        ("Retrieval+Rerank P95 (ms)", "latency_ms_p95"),
        ("Reranker Applied", "reranker_applied_count"),
        ("Reranker Fallbacks", "reranker_fallback_count"),
    ]
    for label, key in metric_rows:
        b_val = v83[key]
        p_val = p4[key]
        diff = float(p_val) - float(b_val)
        if isinstance(b_val, int) and isinstance(p_val, int):
            lines.append(f"| {label} | {b_val} | {p_val} | {diff:+.0f} |")
        else:
            lines.append(f"| {label} | {b_val:.4f} | {p_val:.4f} | {diff:+.4f} |")

    lines.extend(
        [
            "",
            f"- **P4 multi-claim queries detected on Expanded90:** `{p4['multi_claim_detected_count']}/87`",
            f"- **Queries exceeding default 5000ms reranker budget on CPU:** `v83-Base={v83['exceeded_5000ms_count']}`, `v1.0-P4={p4['exceeded_5000ms_count']}` (benchmark used `max_latency_ms={summary['config']['eval_reranker_max_latency_ms']}` to avoid artificial CPU timeout fallbacks).",
            "",
            "## 2. Phase 2 Refusal / Clarification / Transition Gates (n=90 Expanded90)",
            "",
            f"- **Expected Out-of-Scope Refusals Preserved:** `{gates['expected_refusal_preserved']}/{gates['expected_refusal_total']}`",
            f"- **Answerable Completed:** `{gates['answerable_completed']}/{gates['answerable_total']}` (`{gates['answerable_completed_rate']:.2%}`)",
            f"- **Answerable False Refusals:** `{gates['answerable_false_refusal_count']}/{gates['answerable_total']}` (`{gates['answerable_false_refusal_rate']:.2%}`) — IDs: `{gates['false_refusal_case_ids']}`",
            f"- **Answerable Over-Clarifications:** `{gates['answerable_over_clarification_count']}/{gates['answerable_total']}` (`{gates['answerable_over_clarification_rate']:.2%}`) — IDs: `{gates['over_clarification_case_ids']}`",
            f"- **Transition `forbidden_claim` False Triggers (TT-79 / GPLX A1):** `{gates['transition_forbidden_claim_triggered']}/2`",
            "",
            "## 3. Unseen Multi-Claim & Vietnamese Slang Generalization Suite",
            "",
            f"- **Total Fresh Queries (disjoint from `validation70` & `Expanded90`):** `{unseen['total']}`",
            f"- **Overall Pass Rate:** `{unseen['passed']}/{unseen['total']}` (`{unseen['pass_rate']:.2%}`)",
            f"- **Answerable Completed:** `{unseen['answerable_completed']}/{unseen['answerable_expected']}`",
            f"- **Out-of-Scope Refusals Preserved:** `{unseen['oos_preserved']}/{unseen['oos_expected']}`",
            f"- **P4 Multi-Claim Triggered:** `{unseen['p4_multi_claim_detected']}/{unseen['total']}`",
            "",
            "## 4. Concurrent Load & Resource Benchmark (`RuntimeRetriever` + ONNX + P4)",
            "",
            "| Workers | Requests | Completed | Errors | P50 (ms) | P95 (ms) | Throughput (req/s) | Peak RSS (MB) |",
            "|---:|---:|---:|---:|---:|---:|---:|---:|",
        ]
    )
    for lvl in load_levels:
        lines.append(
            f"| {lvl['workers']} | {lvl['total_requests']} | {lvl['completed_count']} | {lvl['error_count']} "
            f"| {lvl['latency_ms_p50']:.2f} | {lvl['latency_ms_p95']:.2f} | {lvl['throughput_req_per_sec']:.3f} | {lvl['rss_peak_mb']:.2f} |"
        )
    lines.append("")
    return "\n".join(lines)


def write_jsonl(path: Path, rows: Iterable[dict[str, Any]]) -> None:
    with path.open("w", encoding="utf-8") as handle:
        for row in rows:
            handle.write(json.dumps(row, ensure_ascii=False) + "\n")


def run_benchmark(
    output_dir: Path,
    *,
    eval_reranker_max_latency_ms: float = 15000.0,
    load_reranker_max_latency_ms: float = 30000.0,
    load_requests_by_level: dict[int, int] | None = None,
) -> dict[str, Any]:
    """Execute full Phase 4 benchmark and write all required report artifacts."""
    output_dir.mkdir(parents=True, exist_ok=True)
    onnx_manifest = verify_canonical_onnx_manifest(CANONICAL_MODEL_DIR)
    cases = load_expanded90_cases()
    suite = build_unseen_slang_suite(expanded90_cases=cases)

    v83_retriever = build_shared_retriever(
        variant=RETRIEVER_BM25_SAFE_ROUTER,
        chunks_path=RUNTIME_CORPUS_PATH,
        model_path=CANONICAL_MODEL_PATH,
        top_k=20,
        candidate_k=50,
        reranker_candidate_k=20,
        reranker_max_latency_ms=eval_reranker_max_latency_ms,
        claim_evidence_union_enabled=False,
        article_clause_expansion_enabled=False,
    )
    p4_retriever = build_shared_retriever(
        variant=RETRIEVER_BM25_SAFE_ROUTER,
        chunks_path=RUNTIME_CORPUS_PATH,
        model_path=CANONICAL_MODEL_PATH,
        top_k=20,
        candidate_k=50,
        reranker_candidate_k=20,
        reranker_max_latency_ms=eval_reranker_max_latency_ms,
        claim_evidence_union_enabled=True,
        article_clause_expansion_enabled=True,
        article_clause_pull_max_per_article=3,
        donor=v83_retriever,
    )
    p4_runtime_retriever = build_shared_retriever(
        variant=RETRIEVER_BM25_SAFE_ROUTER,
        chunks_path=RUNTIME_CORPUS_PATH,
        model_path=CANONICAL_MODEL_PATH,
        top_k=10,
        candidate_k=50,
        reranker_candidate_k=20,
        reranker_max_latency_ms=eval_reranker_max_latency_ms,
        claim_evidence_union_enabled=True,
        article_clause_expansion_enabled=True,
        article_clause_pull_max_per_article=3,
        donor=v83_retriever,
    )
    load_retriever = build_shared_retriever(
        variant=RETRIEVER_BM25_SAFE_ROUTER,
        chunks_path=RUNTIME_CORPUS_PATH,
        model_path=CANONICAL_MODEL_PATH,
        top_k=10,
        candidate_k=50,
        reranker_candidate_k=20,
        reranker_max_latency_ms=load_reranker_max_latency_ms,
        claim_evidence_union_enabled=True,
        article_clause_expansion_enabled=True,
        article_clause_pull_max_per_article=3,
        donor=v83_retriever,
    )

    generator = OfflineGroundedGenerator(strict_overlap_refusal=True)
    with temporary_env(PHASE2_RUNTIME_ENV):
        runtime = build_phase2_runtime(
            base_retriever=p4_runtime_retriever,
            chunks_path=RUNTIME_CORPUS_PATH,
            model_path=CANONICAL_MODEL_PATH,
            reranker_max_latency_ms=eval_reranker_max_latency_ms,
            generator=generator,
        )
        expanded90_result = run_expanded90_benchmark(
            cases=cases,
            v83_retriever=v83_retriever,
            p4_retriever=p4_retriever,
            runtime=runtime,
        )
        unseen_result = run_unseen_slang_benchmark(
            suite=suite,
            p4_retriever=p4_runtime_retriever,
            runtime=runtime,
        )

    load_queries = [str(item["query"]) for item in suite if item["expected_status"] == "completed"]
    load_result = run_concurrent_load_benchmark(
        retriever=load_retriever,
        queries=load_queries,
        worker_levels=(1, 5, 10),
        requests_by_level=load_requests_by_level,
    )

    summary = {
        "schema_version": 1,
        "generated_at_utc": datetime.now(timezone.utc).replace(microsecond=0).isoformat(),
        "corpus_path": str(RUNTIME_CORPUS_PATH.relative_to(REPO_ROOT)).replace("\\", "/"),
        "onnx_manifest": onnx_manifest,
        "config": {
            "eval_reranker_max_latency_ms": eval_reranker_max_latency_ms,
            "load_reranker_max_latency_ms": load_reranker_max_latency_ms,
            "phase2_env_flags": PHASE2_RUNTIME_ENV,
            "offline_generator_calls": generator.calls,
        },
        "expanded90": expanded90_result["summary"],
        "unseen_slang_suite": unseen_result["summary"],
        "load_test": load_result,
    }

    summary_path = output_dir / "summary.json"
    report_path = output_dir / "BENCHMARK_REPORT.md"
    exp_jsonl_path = output_dir / "expanded90_comparison.jsonl"
    unseen_jsonl_path = output_dir / "unseen_slang_results.jsonl"
    load_json_path = output_dir / "load_test.json"

    summary_path.write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    load_json_path.write_text(json.dumps(load_result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    write_jsonl(exp_jsonl_path, expanded90_result["records"])
    write_jsonl(unseen_jsonl_path, unseen_result["records"])
    report_path.write_text(render_markdown_report(summary), encoding="utf-8")

    for artifact in (summary_path, report_path, exp_jsonl_path, unseen_jsonl_path, load_json_path):
        size_bytes = artifact.stat().st_size
        if size_bytes >= MAX_ARTIFACT_BYTES:
            raise RuntimeError(f"Artifact exceeds 10 MB limit: {artifact} ({size_bytes} bytes)")

    return summary


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Run Phase 4 Final Acceptance & Load Benchmark.")
    parser.add_argument(
        "--output",
        type=Path,
        default=REPO_ROOT / "reports" / "phase4-final-acceptance",
        help="Directory to write benchmark artifacts",
    )
    parser.add_argument("--eval-max-latency-ms", type=float, default=15000.0)
    parser.add_argument("--load-max-latency-ms", type=float, default=30000.0)
    parser.add_argument("--load-requests-1", type=int, default=10)
    parser.add_argument("--load-requests-5", type=int, default=15)
    parser.add_argument("--load-requests-10", type=int, default=20)
    args = parser.parse_args(argv)

    summary = run_benchmark(
        args.output,
        eval_reranker_max_latency_ms=args.eval_max_latency_ms,
        load_reranker_max_latency_ms=args.load_max_latency_ms,
        load_requests_by_level={
            1: args.load_requests_1,
            5: args.load_requests_5,
            10: args.load_requests_10,
        },
    )
    print(
        json.dumps(
            {
                "output": str(args.output),
                "v83_unit_recall_at_10": summary["expanded90"]["v83_base"]["unit_recall_at_10"],
                "p4_unit_recall_at_10": summary["expanded90"]["v1_0_p4"]["unit_recall_at_10"],
                "refusals_preserved": f"{summary['expanded90']['phase2_gates']['expected_refusal_preserved']}/{summary['expanded90']['phase2_gates']['expected_refusal_total']}",
                "false_refusals": summary["expanded90"]["phase2_gates"]["answerable_false_refusal_count"],
                "over_clarifications": summary["expanded90"]["phase2_gates"]["answerable_over_clarification_count"],
                "unseen_passed": f"{summary['unseen_slang_suite']['passed']}/{summary['unseen_slang_suite']['total']}",
                "load_levels": [
                    {
                        "workers": lvl["workers"],
                        "completed": lvl["completed_count"],
                        "errors": lvl["error_count"],
                        "p50_ms": lvl["latency_ms_p50"],
                        "p95_ms": lvl["latency_ms_p95"],
                        "rps": lvl["throughput_req_per_sec"],
                        "rss_peak_mb": lvl["rss_peak_mb"],
                    }
                    for lvl in summary["load_test"]["levels"]
                ],
            },
            ensure_ascii=False,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
