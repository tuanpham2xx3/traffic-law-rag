"""Evaluate deterministic fusion of two retrieval rankings from a benchmark report.

This is deliberately an offline evaluator: it reuses captured top-k rankings so
weight/reserve experiments do not rerun retrieval or call a model.
"""

from __future__ import annotations

import argparse
import json
import time
from collections import defaultdict
from pathlib import Path
from typing import Any


def reciprocal_rank_fuse(
    primary: list[str],
    secondary: list[str],
    *,
    primary_weight: float,
    secondary_weight: float,
    top_k: int,
    rrf_k: int = 60,
) -> list[str]:
    scores: dict[str, float] = defaultdict(float)
    first_seen: dict[str, tuple[int, int]] = {}
    for source, (ranking, weight) in enumerate(
        ((primary, primary_weight), (secondary, secondary_weight))
    ):
        for rank, chunk_id in enumerate(ranking, start=1):
            scores[chunk_id] += weight / (rrf_k + rank)
            first_seen.setdefault(chunk_id, (source, rank))
    return sorted(
        scores,
        key=lambda chunk_id: (-scores[chunk_id], first_seen[chunk_id], chunk_id),
    )[:top_k]


def reserve_fuse(
    primary: list[str], secondary: list[str], *, reserve: int, top_k: int
) -> list[str]:
    if reserve <= 0:
        return primary[:top_k]
    kept = primary[: max(0, top_k - reserve)]
    additions = [chunk_id for chunk_id in secondary if chunk_id not in kept][:reserve]
    result = kept + additions
    if len(result) < top_k:
        result.extend(
            chunk_id
            for chunk_id in primary
            if chunk_id not in result
        )
    return result[:top_k]


def metrics(cases: list[dict[str, Any]], rankings: dict[str, list[str]]) -> dict[str, Any]:
    any_hits = all_hits = 0
    recall_sum = mrr_sum = 0.0
    failures: list[dict[str, Any]] = []
    for case in cases:
        relevant = [str(value) for value in case.get("relevant_chunk_ids", [])]
        ranked = rankings[case["id"]]
        positions = {chunk_id: rank for rank, chunk_id in enumerate(ranked, start=1)}
        matched = [chunk_id for chunk_id in relevant if chunk_id in positions]
        any_hit = bool(matched)
        all_hit = len(matched) == len(relevant) if relevant else True
        recall = len(matched) / len(relevant) if relevant else 1.0
        rank = min((positions[chunk_id] for chunk_id in matched), default=0)
        any_hits += int(any_hit)
        all_hits += int(all_hit)
        recall_sum += recall
        mrr_sum += 1.0 / rank if rank else 0.0
        if not all_hit:
            failures.append(
                {
                    "id": case["id"],
                    "missing": [chunk_id for chunk_id in relevant if chunk_id not in positions],
                    "matched": matched,
                }
            )
    count = len(cases)
    return {
        "cases": count,
        "any_recall_at_10": any_hits / count,
        "all_recall_at_10": all_hits / count,
        "mean_relevant_chunk_recall_at_10": recall_sum / count,
        "mrr_at_10": mrr_sum / count,
        "failures": failures,
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--report", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--primary", default="bm25_location_locked_structural_completion")
    parser.add_argument("--secondary", default="framework_scenario_candidate")
    parser.add_argument("--top-k", type=int, default=10)
    parser.add_argument("--chunks", type=Path)
    parser.add_argument("--live-variant", default="structural_framework_rrf_candidate")
    args = parser.parse_args()

    report = json.loads(args.report.read_text(encoding="utf-8"))
    output: dict[str, Any] = {
        "source_report": str(args.report),
        "primary": args.primary,
        "secondary": args.secondary,
        "top_k": args.top_k,
        "datasets": {},
    }
    variants: list[tuple[str, str, tuple[float, float] | int]] = [
        ("rrf_3_1", "rrf", (3.0, 1.0)),
        ("rrf_2_1", "rrf", (2.0, 1.0)),
        ("rrf_3_2", "rrf", (3.0, 2.0)),
        ("rrf_1_1", "rrf", (1.0, 1.0)),
        ("reserve_1", "reserve", 1),
        ("reserve_2", "reserve", 2),
        ("reserve_3", "reserve", 3),
    ]

    for dataset_name, dataset in report["datasets"].items():
        rows = dataset["results"]
        by_variant = {
            variant: {row["id"]: row for row in rows if row["variant"] == variant}
            for variant in (args.primary, args.secondary)
        }
        primary_cases = list(by_variant[args.primary].values())
        dataset_output: dict[str, Any] = {}
        for name, mode, setting in variants:
            rankings: dict[str, list[str]] = {}
            for case in primary_cases:
                case_id = case["id"]
                primary = case["matched_chunk_ids"]
                secondary = by_variant[args.secondary][case_id]["matched_chunk_ids"]
                if mode == "rrf":
                    primary_weight, secondary_weight = setting
                    rankings[case_id] = reciprocal_rank_fuse(
                        primary,
                        secondary,
                        primary_weight=primary_weight,
                        secondary_weight=secondary_weight,
                        top_k=args.top_k,
                    )
                else:
                    rankings[case_id] = reserve_fuse(
                        primary, secondary, reserve=int(setting), top_k=args.top_k
                    )
            dataset_output[name] = metrics(primary_cases, rankings)
        output["datasets"][dataset_name] = dataset_output

    if args.chunks:
        from traffic_rag.runtime.retriever import RuntimeRetriever, RuntimeRetrieverConfig

        retriever = RuntimeRetriever(
            RuntimeRetrieverConfig(
                variant=args.live_variant,
                chunks_path=args.chunks,
                top_k=args.top_k,
                candidate_k=50,
            )
        )
        live_output: dict[str, Any] = {}
        for dataset_name, dataset in report["datasets"].items():
            cases = [
                row for row in dataset["results"] if row["variant"] == args.primary
            ]
            rankings: dict[str, list[str]] = {}
            latencies: list[float] = []
            for case in cases:
                started = time.perf_counter()
                result = retriever.retrieve(case["query"])
                latencies.append((time.perf_counter() - started) * 1000)
                rankings[case["id"]] = [
                    row["chunk_id"] for row in result["ranked_chunks"]
                ]
            summary = metrics(cases, rankings)
            sorted_latencies = sorted(latencies)
            summary["latency_ms_avg"] = sum(latencies) / len(latencies)
            summary["latency_ms_p95"] = sorted_latencies[
                min(len(sorted_latencies) - 1, int(len(sorted_latencies) * 0.95))
            ]
            live_output[dataset_name] = summary
        output["live_runtime"] = {
            "variant": args.live_variant,
            "datasets": live_output,
        }

    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(output, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(output["datasets"], ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
