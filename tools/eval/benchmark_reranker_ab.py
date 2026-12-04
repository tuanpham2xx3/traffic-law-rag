"""Offline A/B benchmark for the CPU ONNX legal reranker.

The script deliberately exercises only retrieval.  It never mutates the live
service and emits the pre-rerank pool together with the final ranking so a
miss can be attributed to candidate generation or reranking.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import re
import statistics
import sys
from dataclasses import asdict, replace
from pathlib import Path
from typing import Any, Iterable

from traffic_eval.gold_v2.core import load_cases
from traffic_rag.runtime.retriever import RuntimeRetriever, RuntimeRetrieverConfig


def legal_unit_id(chunk_id: str) -> str:
    parts = str(chunk_id or "").split("::")
    if len(parts) < 2:
        return str(chunk_id or "")
    doc_id = re.sub(r"-P[12]$", "", parts[0], flags=re.IGNORECASE)
    location = parts[1:]
    if location and re.fullmatch(r"\d{4,}", location[-1]):
        location = location[:-1]
    return "::".join((doc_id, *location))


def _ranking_metrics(expected: set[str], ranked: list[str], cutoff: int) -> dict[str, float]:
    head = ranked[:cutoff]
    # Canonical legal units can recur as different corpus chunks. A relevant
    # unit earns binary gain once, at its ORIGINAL position. Do not deduplicate
    # before slicing or shift later ranks: that would evaluate a different TopK.
    seen: set[str] = set()
    hits = []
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


def score_ranking(
    expected_ids: Iterable[str], ranked_ids: Iterable[str], *, cutoffs: tuple[int, ...] = (10, 20)
) -> dict[str, float]:
    exact_expected = set(map(str, expected_ids))
    exact_ranked = list(map(str, ranked_ids))
    stable_expected = {legal_unit_id(item) for item in exact_expected}
    stable_ranked = [legal_unit_id(item) for item in exact_ranked]
    output: dict[str, float] = {}
    for cutoff in cutoffs:
        for prefix, expected, ranked in (
            ("exact", exact_expected, exact_ranked),
            ("stable", stable_expected, stable_ranked),
        ):
            for name, value in _ranking_metrics(expected, ranked, cutoff).items():
                output[f"{prefix}_{name}_at_{cutoff}"] = value
    return output


def _percentile(values: list[float], percentile: float) -> float:
    if not values:
        return 0.0
    ordered = sorted(values)
    return ordered[max(0, math.ceil(percentile * len(ordered)) - 1)]


def _summarize(rows: list[dict[str, Any]]) -> dict[str, Any]:
    metric_names = sorted({key for row in rows for key in row.get("metrics", {})})
    latencies = [float(row["latency_ms"]) for row in rows]
    reranker_latencies = [float(row.get("reranker", {}).get("latency_ms") or 0.0) for row in rows]
    return {
        "cases": len(rows),
        **{name: statistics.fmean(row["metrics"][name] for row in rows) for name in metric_names},
        "latency_ms_p50": _percentile(latencies, 0.50),
        "latency_ms_p95": _percentile(latencies, 0.95),
        "reranker_latency_ms_p50": _percentile(reranker_latencies, 0.50),
        "reranker_latency_ms_p95": _percentile(reranker_latencies, 0.95),
        "reranker_applied": sum(bool(row.get("reranker", {}).get("applied")) for row in rows),
        "reranker_fallbacks": sum(bool(row.get("reranker", {}).get("fallback")) for row in rows),
    }


def run(args: argparse.Namespace) -> dict[str, Any]:
    all_cases = load_cases(args.gold)
    if len({str(c['id']) for c in all_cases}) != len(all_cases):
        raise ValueError('duplicate_gold_case_ids')
    cases = [case for case in all_cases if case.get("answerable") and case.get("relevant_chunk_ids")]
    base = RuntimeRetrieverConfig(
        variant=args.variant,
        chunks_path=args.chunks,
        top_k=args.top_k,
        candidate_k=args.candidate_k,
    )
    configs = {
        "control": base,
        "onnx_candidate": replace(
            base,
            reranker_enabled=True,
            reranker_model_path=args.model,
            reranker_candidate_k=args.candidate_k,
            reranker_batch_size=args.batch_size,
            reranker_threads=args.threads,
            reranker_max_latency_ms=args.max_latency_ms,
        ),
    }
    result: dict[str, Any] = {
        "schema_version": 2,
        "metric_policy": "binary-first-legal-unit-gain-original-top-k-positions-v2",
        "historical_metrics_not_directly_comparable_without_rescore": True,
        "planned_gold_cases": len(all_cases),
        "planned_answerable_with_relevant_ids": len(cases),
        "rows": {}, "summary": {},
    }
    source_packs = []
    for name, config in configs.items():
        retriever = RuntimeRetriever(config)
        rows = []
        for case in cases:
            retrieved = retriever.retrieve(
                str(case["question"]), query_date=str(case.get("as_of_date") or "") or None
            )
            ranked = list(map(str, retrieved.get("retrieved_chunk_ids") or []))
            pool = list(map(str, retrieved.get("candidate_pool_ids") or []))
            rows.append(
                {
                    "id": case["id"],
                    "domain": case.get("domain"),
                    "reasoning_type": case.get("reasoning_type"),
                    "expected": list(map(str, case["relevant_chunk_ids"])),
                    "pre_rerank_top50": pool,
                    "post_rerank": ranked,
                    "candidate_pool_metrics": score_ranking(case["relevant_chunk_ids"], pool, cutoffs=(10, 20, 50)),
                    "metrics": score_ranking(case["relevant_chunk_ids"], ranked),
                    "latency_ms": float(retrieved.get("latency_ms") or 0.0),
                    "reranker": retrieved.get("reranker") or {},
                }
            )
            if name == 'onnx_candidate' and getattr(args, 'source_packs_output', None):
                source_packs.append(_source_pack(case, retrieved, retriever))
        result["rows"][name] = rows
        result["summary"][name] = _summarize(rows)
        if name == 'onnx_candidate' and getattr(args, 'source_packs_output', None):
            scored_ids = {str(c['id']) for c in cases}
            for case in all_cases:
                if str(case['id']) not in scored_ids:
                    retrieved = retriever.retrieve(str(case['question']),
                        query_date=str(case.get('as_of_date') or '') or None)
                    source_packs.append(_source_pack(case, retrieved, retriever))
    control = result["summary"]["control"]
    candidate = result["summary"]["onnx_candidate"]
    result["decision"] = {
        "promote": (
            candidate["stable_mrr_at_10"] > control["stable_mrr_at_10"]
            and candidate["stable_recall_at_10"] >= control["stable_recall_at_10"]
            and candidate["stable_all_hit_at_10"] >= control["stable_all_hit_at_10"]
            and candidate["reranker_fallbacks"] == 0
        ),
        "gates": {
            "mrr_improves": candidate["stable_mrr_at_10"] > control["stable_mrr_at_10"],
            "recall_not_lower": candidate["stable_recall_at_10"] >= control["stable_recall_at_10"],
            "all_hit_not_lower": candidate["stable_all_hit_at_10"] >= control["stable_all_hit_at_10"],
            "no_fallback": candidate["reranker_fallbacks"] == 0,
        },
    }
    result['input_provenance'] = _provenance(args, configs)
    if getattr(args, 'source_packs_output', None):
        by_id = {c['id']: c for c in source_packs}
        result['_generation_source_packs'] = {
            'version': 'fresh-retrieval-source-packs-v1', 'shadow_only': True,
            'promoted': False, 'gold_target_used_for_retrieval': False,
            'input_provenance': result['input_provenance'],
            'planned_query_count': len(all_cases),
            'cases': [by_id[str(c['id'])] for c in all_cases],
        }
    return result


def _source_pack(case, retrieved, retriever):
    """Strict allowlist: no Gold answers, labels, expected facts or target IDs.

    Rank first using only question/date. Preserve exact retrieved order and
    entire source records; subsequent context budgeting is a separate contract.
    """
    ids = list(map(str, retrieved.get('retrieved_chunk_ids') or []))
    sources = [retriever.chunks_by_id[cid] for cid in ids]
    return {'id': str(case['id']), 'question': str(case['question']),
        'as_of_date': str(case.get('as_of_date') or ''), 'trusted_context': [],
        'retrieval': {'retrieved_chunk_ids': ids,
            'candidate_pool_ids': list(map(str, retrieved.get('candidate_pool_ids') or [])),
            'variant': retriever.config.variant, 'reranker': retrieved.get('reranker') or {},
            'latency_ms': retrieved.get('latency_ms'),
            'query_date': str(case.get('as_of_date') or '')},
        'admitted_chunks': sources,
        'source_body_sha256': {cid: hashlib.sha256(str(chunk['text']).encode('utf-8')).hexdigest()
            for cid, chunk in zip(ids, sources, strict=True)}}


def _file_hash(path):
    h = hashlib.sha256()
    with Path(path).open('rb') as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b''):
            h.update(block)
    return h.hexdigest()


def _provenance(args, configs):
    pinned = [*args.gold, args.chunks, args.model, args.model.parent / 'tokenizer.json']
    code_paths = {Path(__file__)}
    for name, module in list(sys.modules.items()):
        if name.startswith(('traffic_rag', 'traffic_corpus', 'traffic_eval')):
            path = getattr(module, '__file__', None)
            if path and str(path).endswith('.py'):
                code_paths.add(Path(path))
    return {'inputs': {str(p): _file_hash(p) for p in pinned},
            'code_pins': {str(p): _file_hash(p) for p in sorted(code_paths)},
            'configs': {k: json.loads(json.dumps(asdict(v), default=str)) for k, v in configs.items()},
            'python_version': sys.version,
            'retrieval_only_no_generation_or_provider_calls': True,
            'default_as_of_date_not_current_law_validation': True}


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--gold", type=Path, nargs="+", required=True)
    parser.add_argument("--chunks", type=Path, required=True)
    parser.add_argument("--model", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--variant", default="bm25_safe_router")
    parser.add_argument("--top-k", type=int, default=20)
    parser.add_argument("--candidate-k", type=int, default=50)
    parser.add_argument("--batch-size", type=int, default=4)
    parser.add_argument("--threads", type=int, default=2)
    parser.add_argument("--max-latency-ms", type=float, default=30_000.0)
    parser.add_argument('--source-packs-output', type=Path)
    args = parser.parse_args()
    if args.output.exists() or (args.source_packs_output and args.source_packs_output.exists()):
        raise FileExistsError('immutable_benchmark_output_exists')
    payload = run(args)
    source_packs = payload.pop('_generation_source_packs', None)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    if source_packs is not None:
        args.source_packs_output.parent.mkdir(parents=True, exist_ok=True)
        args.source_packs_output.write_text(json.dumps(source_packs, ensure_ascii=False, indent=2), encoding='utf-8')
    print(json.dumps({"summary": payload["summary"], "decision": payload["decision"]}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
