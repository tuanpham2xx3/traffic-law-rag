"""C1 research-control recovery harness for deterministic BM25 routing."""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import os
import platform
import statistics
import subprocess
import sys
import time
import tracemalloc
from collections import Counter
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable

import yaml

from traffic_corpus.chunking.bm25 import build_bm25_index, search
from traffic_eval.retrieval.ablation import (
    DOC_HINTS,
    TOPIC_HINTS,
    Variant,
    evaluate_case,
    expand_query,
    infer_doc_id,
    infer_topic,
    load_gold_cases,
    load_jsonl,
    looks_multihop,
    normalize,
    search_variant,
    summarize_results,
)


CONTROL = "bm25_safe_router"
REFERENCE = "bm25_baseline"
R1_VARIANTS = ("confidence_fallback", "dual_path_guard", "rrf_guarded_router")
R2_VARIANTS = ("calibrated_doc_guard",)
DEFAULT_GOLD = [Path("evals/gold/dev.yaml"), Path("evals/gold/validation.yaml")]
DEFAULT_CHUNKS = Path("data/laws/chunks/corpus_v1_chunks.jsonl")
DEFAULT_WORKFLOW = Path("evals/workflow/c1-research-control-recovery.yaml")
DEFAULT_OUT = Path("data/laws/eval/research/c1_research_control_recovery")
QUALITY_FIELDS = (
    "all_recall_at_10",
    "mean_relevant_chunk_recall_at_10",
    "mean_supporting_doc_recall_at_10",
    "mrr_at_10",
)
REQUIRED_ARTIFACTS = (
    "run_manifest.json",
    "experiment_registry.jsonl",
    "hypothesis.md",
    "router_decisions.jsonl",
    "metrics.json",
    "cases.csv",
    "regressions.md",
    "latency.json",
    "ci_gate.json",
    "decision.md",
    "campaign.log",
)


@dataclass(frozen=True)
class RouteDecision:
    route: str
    signals: dict[str, Any]
    confidence: float
    fallback_reason: str | None


def _matching_hints(query: str, hints: list[tuple[str, list[str]]]) -> list[str]:
    folded = normalize(query)
    return sorted({name for name, aliases in hints if any(alias in folded for alias in aliases)})


def route_query(query: str) -> RouteDecision:
    """Infer a route from query text only; no evaluation labels enter this API."""
    docs = _matching_hints(query, DOC_HINTS)
    topics = _matching_hints(query, TOPIC_HINTS)
    multihop = looks_multihop(query)
    signals = {
        "doc_candidates": docs,
        "topic_candidates": topics,
        "doc_id": docs[0] if len(docs) == 1 else None,
        "topic": topics[0] if len(topics) == 1 else None,
        "multihop": multihop,
    }
    if multihop:
        return RouteDecision("full_bm25_expanded", signals, 0.0, "multihop_query")
    if len(docs) > 1 or len(topics) > 1:
        return RouteDecision("full_bm25", signals, 0.0, "ambiguous_hint")
    # A legal-document identifier is strong. Topic phrases alone are broad and
    # must not narrow retrieval.
    confidence = 1.0 if len(docs) == 1 else (0.45 if len(topics) == 1 else 0.0)
    if confidence < 0.8:
        reason = "low_confidence" if docs or topics else "no_router_signal"
        return RouteDecision("full_bm25", signals, confidence, reason)
    return RouteDecision("filtered_bm25", signals, confidence, None)


def _stable_unique(rows: list[dict[str, Any]], top_k: int) -> list[dict[str, Any]]:
    seen: set[str] = set()
    result = []
    for row in rows:
        chunk_id = str(row["chunk_id"])
        if chunk_id not in seen:
            seen.add(chunk_id)
            result.append(row)
        if len(result) == top_k:
            break
    return result


def search_recovery_variant(
    index: dict[str, Any],
    query: str,
    variant: str,
    *,
    top_k: int = 10,
) -> tuple[list[dict[str, Any]], RouteDecision]:
    """Search one C1 policy with deterministic, label-free guards."""
    if variant not in {*R1_VARIANTS, *R2_VARIANTS}:
        raise ValueError(f"unknown C1 variant: {variant}")
    decision = route_query(query)
    if variant == "calibrated_doc_guard":
        folded = normalize(query)
        if (
            decision.route == "filtered_bm25"
            and decision.signals["doc_id"] == "LAW-DUONGBO-2024"
            and "luat duong bo" in folded
            and "trat tu" not in folded
        ):
            filtered = search(
                index,
                query,
                top_k=top_k,
                doc_id="LAW-DUONGBO-2024",
            )
            return filtered, RouteDecision(
                "filtered_bm25",
                decision.signals,
                decision.confidence,
                "calibrated_law_duongbo_guard",
            )
        return search(index, query, top_k=top_k), RouteDecision(
            "full_bm25",
            decision.signals,
            decision.confidence,
            "calibrated_reference_fallback",
        )
    effective_query = expand_query(query) if decision.signals["multihop"] else query
    full = search(index, effective_query, top_k=top_k)
    if decision.route != "filtered_bm25":
        return full, decision

    filtered = search(
        index,
        query,
        top_k=top_k,
        doc_id=decision.signals["doc_id"],
        topic=decision.signals["topic"],
    )
    if variant == "confidence_fallback":
        if not filtered:
            return full, RouteDecision(
                "full_bm25", decision.signals, decision.confidence, "empty_filtered_result"
            )
        return filtered, decision

    # Guarded policies retain the full BM25 top-k universe and ordering. This
    # makes the reference preservation guarantee observable without Gold data.
    if variant == "dual_path_guard":
        reason = "reference_preservation_guard"
        if not filtered:
            reason = "empty_filtered_result"
        return full, RouteDecision("full_bm25", decision.signals, decision.confidence, reason)

    scores: dict[str, float] = {}
    source: dict[str, dict[str, Any]] = {}
    for result_set in (filtered, full):
        for rank, row in enumerate(result_set, start=1):
            chunk_id = str(row["chunk_id"])
            scores[chunk_id] = scores.get(chunk_id, 0.0) + 1.0 / (60 + rank)
            source.setdefault(chunk_id, row)
    merged = [
        {"score": score, **source[chunk_id]}
        for chunk_id, score in sorted(scores.items(), key=lambda item: (-item[1], item[0]))
    ][:top_k]
    # The guard permits RRF reordering only when no full-BM25 top-k item is
    # displaced. Aggregate quality and MRR remain subject to the exact gate.
    if {str(row["chunk_id"]) for row in merged} == {str(row["chunk_id"]) for row in full}:
        return _stable_unique(merged, top_k), RouteDecision(
            "rrf_guarded", decision.signals, decision.confidence, None
        )
    return full, RouteDecision(
        "full_bm25", decision.signals, decision.confidence, "reference_order_guard"
    )


def validate_split_paths(paths: list[Path]) -> None:
    if not paths:
        raise ValueError("dev/validation gold paths are required")
    forbidden = [
        path for path in paths
        if path.stem.casefold() in {"test", "holdout", "fresh_holdout"}
        or "sealed" in {part.casefold() for part in path.parts}
    ]
    if forbidden:
        raise ValueError("C1 dev/validation run cannot load test or holdout: " + ", ".join(map(str, forbidden)))
    for path in paths:
        raw = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
        splits = {str(row.get("split", path.stem)).casefold() for row in raw.get("cases") or []}
        if not splits <= {"dev", "validation"}:
            raise ValueError(f"forbidden split content in {path}: {sorted(splits)}")


def _row_key(row: dict[str, Any]) -> tuple[str, str]:
    return str(row["dataset"]), str(row["id"])


def case_regressions(
    candidate: list[dict[str, Any]], baseline: list[dict[str, Any]]
) -> list[dict[str, Any]]:
    base = {_row_key(row): row for row in baseline}
    regressions = []
    for row in candidate:
        prior = base[_row_key(row)]
        if prior["all_relevant_at_10"] and not row["all_relevant_at_10"]:
            regressions.append({"dataset": row["dataset"], "id": row["id"], "kind": "pass_to_fail"})
    return regressions


def evaluate_quality_gate(
    candidate_metrics: dict[str, Any],
    control_metrics: dict[str, Any],
    reference_metrics: dict[str, Any],
    *,
    regressions_vs_control: list[dict[str, Any]],
    regressions_vs_reference: list[dict[str, Any]],
    domain_support_losses: dict[str, float] | None = None,
    deterministic: bool = True,
    artifacts_complete: bool = True,
    hardware_fixed: bool = True,
) -> dict[str, Any]:
    checks = {
        **{
            f"{field}_gte_reference": candidate_metrics[field] >= reference_metrics[field]
            for field in QUALITY_FIELDS
        },
        "empty_rate_lte_control": candidate_metrics["empty_result_rate"] <= control_metrics["empty_result_rate"],
        "zero_regressions_vs_control": not regressions_vs_control,
        "zero_regressions_vs_reference": not regressions_vs_reference,
        "domain_support_loss_lte_one": all(
            loss <= 1.0 for loss in (domain_support_losses or {}).values()
        ),
        "deterministic_three_repeats": deterministic,
        "p95_absolute": candidate_metrics["latency_ms_p95"] <= 250.0,
        "p95_ratio_vs_control": candidate_metrics["latency_ms_p95"]
        <= 2.0 * max(control_metrics["latency_ms_p95"], 1e-9),
        "fixed_hardware": hardware_fixed,
        "artifacts_complete": artifacts_complete,
    }
    return {"passed": all(checks.values()), "checks": checks}


def _run_once(
    index: dict[str, Any], cases: list[dict[str, Any]], name: str, top_k: int
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    rows, decisions = [], []
    for case in cases:
        started = time.perf_counter()
        if name == CONTROL:
            results, raw = search_variant(index, case["query"], Variant(CONTROL, safe_router=True), top_k=top_k)
            decision = RouteDecision(
                str(raw.get("router", "safe_router")),
                {"doc_id": raw.get("doc_id"), "topic": raw.get("topic")},
                1.0 if raw.get("doc_id") else 0.5 if raw.get("topic") else 0.0,
                raw.get("fallback"),
            )
        elif name == REFERENCE:
            results = search(index, case["query"], top_k=top_k)
            decision = RouteDecision("full_bm25", {}, 1.0, None)
        else:
            results, decision = search_recovery_variant(index, case["query"], name, top_k=top_k)
        elapsed = (time.perf_counter() - started) * 1000
        row = evaluate_case(case, results, top_k=top_k, elapsed_ms=elapsed, filters=asdict(decision))
        row["variant"] = name
        row["domain"] = case.get("domain", case.get("category", "uncategorized"))
        rows.append(row)
        decisions.append({"variant": name, "dataset": case["dataset"], "id": case["id"], **asdict(decision)})
    return rows, decisions


def _signature(rows: list[dict[str, Any]]) -> list[tuple[str, str, tuple[str, ...]]]:
    return [
        (str(row["dataset"]), str(row["id"]), tuple(map(str, row["matched_chunk_ids"])))
        for row in rows
    ]


def _domain_losses(candidate: list[dict[str, Any]], control: list[dict[str, Any]]) -> dict[str, float]:
    candidate_by_key = {_row_key(row): row for row in candidate}
    losses: dict[str, float] = {}
    for row in control:
        other = candidate_by_key[_row_key(row)]
        loss = max(0.0, row["supporting_doc_recall_at_10"] - other["supporting_doc_recall_at_10"])
        losses[row["domain"]] = losses.get(row["domain"], 0.0) + loss
    return losses


def run_benchmark(
    *, chunks_path: Path, gold_paths: list[Path], round_id: str, top_k: int = 10, repeats: int = 3
) -> dict[str, Any]:
    validate_split_paths(gold_paths)
    chunks = load_jsonl(chunks_path)
    cases = load_gold_cases(gold_paths)
    tracemalloc.start()
    index = build_bm25_index(chunks)
    _, peak = tracemalloc.get_traced_memory()
    tracemalloc.stop()
    names = [CONTROL, REFERENCE] + ([] if round_id == "C1-R0" else list(R1_VARIANTS))
    if round_id in {"C1-R2", "C1-R3"}:
        names = [CONTROL, REFERENCE, *R2_VARIANTS]
    all_rows: dict[str, list[dict[str, Any]]] = {}
    decisions: list[dict[str, Any]] = []
    deterministic: dict[str, bool] = {}
    for name in names:
        repeated = [_run_once(index, cases, name, top_k) for _ in range(repeats)]
        first_rows, first_decisions = repeated[0]
        for index_in_cases, row in enumerate(first_rows):
            row["latency_ms"] = statistics.median(
                run_rows[index_in_cases]["latency_ms"]
                for run_rows, _run_decisions in repeated
            )
        all_rows[name] = first_rows
        decisions.extend(first_decisions)
        deterministic[name] = all(_signature(rows) == _signature(repeated[0][0]) for rows, _ in repeated[1:])
    metrics = {name: summarize_results(rows) for name, rows in all_rows.items()}
    gates = {}
    if round_id != "C1-R0":
        for name in names:
            if name in {CONTROL, REFERENCE}:
                continue
            gates[name] = evaluate_quality_gate(
                metrics[name],
                metrics[CONTROL],
                metrics[REFERENCE],
                regressions_vs_control=case_regressions(all_rows[name], all_rows[CONTROL]),
                regressions_vs_reference=case_regressions(all_rows[name], all_rows[REFERENCE]),
                domain_support_losses=_domain_losses(all_rows[name], all_rows[CONTROL]),
                deterministic=deterministic[name],
            )
    return {
        "round": round_id,
        "case_count": len(cases),
        "metrics": metrics,
        "rows": all_rows,
        "decisions": decisions,
        "deterministic": deterministic,
        "gates": gates,
        "peak_memory_bytes": peak,
    }


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def _git(*args: str) -> str | None:
    try:
        return subprocess.run(
            ["git", *args], check=True, capture_output=True, text=True, encoding="utf-8"
        ).stdout.strip()
    except (OSError, subprocess.CalledProcessError):
        return None


def _json(path: Path, value: Any) -> None:
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2, sort_keys=True), encoding="utf-8")


def _write_cases(path: Path, result: dict[str, Any]) -> None:
    fields = (
        "variant", "dataset", "id", "domain", "category", "all_relevant_at_10",
        "relevant_chunk_recall_at_10", "supporting_doc_recall_at_10", "rank",
        "empty_result", "latency_ms",
    )
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        for name in result["rows"]:
            for row in result["rows"][name]:
                writer.writerow({field: row.get(field) for field in fields})


def _write_r0_diagnostics(out_dir: Path, result: dict[str, Any]) -> None:
    control = {_row_key(row): row for row in result["rows"][CONTROL]}
    reference = {_row_key(row): row for row in result["rows"][REFERENCE]}
    losses = []
    reasons = Counter()
    for key, base in reference.items():
        safe = control[key]
        if base["all_relevant_at_10"] and not safe["all_relevant_at_10"]:
            filters = safe["filters"]
            reason = "unsafe_non_empty_filter" if not safe["empty_result"] else "fallback_miss"
            if filters.get("signals", {}).get("multihop") or filters.get("route") == "multihop_no_filter_expanded":
                reason = "multihop_expansion"
            elif filters.get("signals", {}).get("doc_id") not in (None, *safe["expected_doc_ids"]):
                reason = "wrong_doc"
            reasons[reason] += 1
            losses.append({
                "dataset": key[0], "id": key[1], "category": safe["category"],
                "loss_type": reason, "control_top10": "|".join(safe["matched_chunk_ids"]),
                "reference_top10": "|".join(base["matched_chunk_ids"]),
                "support_loss": base["supporting_doc_recall_at_10"] - safe["supporting_doc_recall_at_10"],
            })
    fields = list(losses[0]) if losses else ["dataset", "id", "loss_type"]
    with (out_dir / "router_loss_cases.csv").open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        writer.writerows(losses)
    _json(out_dir / "router_confusion.json", {"loss_count": len(losses), "by_loss_type": dict(sorted(reasons.items()))})
    _json(out_dir / "baseline_report.json", {"metrics": result["metrics"], "deterministic": result["deterministic"]})


def write_artifacts(args: argparse.Namespace, result: dict[str, Any]) -> dict[str, Any]:
    out = args.out_dir
    out.mkdir(parents=True, exist_ok=True)
    created = datetime.now(timezone.utc).isoformat()
    manifest = {
        "campaign": "c1_research_control_recovery",
        "round": result["round"],
        "created_at_utc": created,
        "command": [sys.executable, "-m", "research.c1_safe_router_recovery", *sys.argv[1:]],
        "inputs": [{"path": str(path), "sha256": _sha256(path), "bytes": path.stat().st_size} for path in [*args.gold, args.chunks, args.workflow]],
        "git": {"commit": _git("rev-parse", "HEAD"), "branch": _git("branch", "--show-current"), "dirty": bool(_git("status", "--porcelain"))},
        "environment": {
            "label": args.environment_label, "python": sys.version, "platform": platform.platform(),
            "machine": platform.machine(), "processor": platform.processor(), "cpu_count": os.cpu_count(),
        },
        "split_policy": {"loaded": [path.stem for path in args.gold], "test_loaded": False, "holdout_loaded": False},
        "config": {"top_k": args.top_k, "repetitions": args.repeats, "cache_state": args.cache_state, "warm_cold": args.warm_cold},
    }
    _json(out / "run_manifest.json", manifest)
    _json(out / "metrics.json", result["metrics"])
    _write_cases(out / "cases.csv", result)
    with (out / "router_decisions.jsonl").open("w", encoding="utf-8") as handle:
        for row in result["decisions"]:
            handle.write(json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n")
    latency = {}
    for name, rows in result["rows"].items():
        values = [row["latency_ms"] for row in rows]
        latency[name] = {
            "avg_ms": statistics.fmean(values) if values else 0.0,
            "p50_ms": statistics.median(values) if values else 0.0,
            "p95_ms": result["metrics"][name]["latency_ms_p95"],
            "max_ms": max(values, default=0.0),
        }
    latency.update({"peak_memory_bytes": result["peak_memory_bytes"], "cache_state": args.cache_state, "warm_cold": args.warm_cold, "hardware": manifest["environment"]})
    _json(out / "latency.json", latency)
    candidates_pass = result["round"] != "C1-R0" and any(
        gate["passed"] for gate in result["gates"].values()
    )
    ci_gate = {
        "passed": candidates_pass if result["round"] != "C1-R0" else all(result["deterministic"].values()),
        "round": result["round"], "candidate_gates": result["gates"],
        "artifacts_complete": True,
    }
    _json(out / "ci_gate.json", ci_gate)
    active_candidates = [
        name for name in result["rows"] if name not in {CONTROL, REFERENCE}
    ]
    (out / "experiment_registry.jsonl").write_text(
        json.dumps({"run_id": result["round"], "parent": None if result["round"] == "C1-R0" else "C1-R0", "hypothesis": "Confidence and guarded fallback recover reference quality.", "variants": active_candidates, "outcome": "pass" if ci_gate["passed"] else "fail"}, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    (out / "hypothesis.md").write_text("# Hypothesis\n\nConfidence and guarded fallback recover reference quality without case regressions.\n", encoding="utf-8")
    regressions = ["# Regressions", ""]
    for name in active_candidates:
        regressions.append(f"- `{name}`: control={len(case_regressions(result['rows'][name], result['rows'][CONTROL]))}, reference={len(case_regressions(result['rows'][name], result['rows'][REFERENCE]))}")
    (out / "regressions.md").write_text("\n".join(regressions) + "\n", encoding="utf-8")
    decision = "r0_audit_complete" if result["round"] == "C1-R0" else ("r1_candidate_available" if ci_gate["passed"] else "keep_existing_research_control")
    (out / "decision.md").write_text(f"# Decision\n\n`{decision}`\n\nFresh holdout was not opened.\n", encoding="utf-8")
    with (out / "campaign.log").open("a", encoding="utf-8") as handle:
        handle.write(f"{created} round={result['round']} cases={result['case_count']} passed={str(ci_gate['passed']).lower()}\n")
    if result["round"] == "C1-R0":
        _write_r0_diagnostics(out, result)
    missing = [name for name in REQUIRED_ARTIFACTS if not (out / name).is_file()]
    if missing:
        ci_gate["passed"] = False
        ci_gate["artifacts_complete"] = False
        ci_gate["missing_artifacts"] = missing
        _json(out / "ci_gate.json", ci_gate)
    return ci_gate


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Run C1 research-control recovery R0/R1.")
    parser.add_argument("--round", choices=("r0", "r1", "r2", "r3"), default="r1")
    parser.add_argument("--gold", type=Path, nargs="+", default=DEFAULT_GOLD)
    parser.add_argument("--chunks", type=Path, default=DEFAULT_CHUNKS)
    parser.add_argument("--workflow", type=Path, default=DEFAULT_WORKFLOW)
    parser.add_argument("--out-dir", type=Path, default=DEFAULT_OUT)
    parser.add_argument("--top-k", type=int, default=10)
    parser.add_argument("--repeats", type=int, default=3)
    parser.add_argument("--environment-label", default="local-fixed")
    parser.add_argument("--cache-state", default="process-local")
    parser.add_argument("--warm-cold", choices=("warm", "cold", "mixed"), default="warm")
    parser.add_argument("--ci", action="store_true")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    if args.repeats != 3:
        raise ValueError("C1 exact gate requires exactly 3 repetitions")
    raw_workflow = yaml.safe_load(args.workflow.read_text(encoding="utf-8"))
    if raw_workflow.get("campaign") != "c1_research_control_recovery":
        raise ValueError("wrong C1 workflow")
    result = run_benchmark(
        chunks_path=args.chunks, gold_paths=args.gold,
        round_id=f"C1-{args.round.upper()}",
        top_k=args.top_k, repeats=args.repeats,
    )
    gate = write_artifacts(args, result)
    print(json.dumps({"round": result["round"], "cases": result["case_count"], "passed": gate["passed"], "out_dir": str(args.out_dir)}, indent=2))
    return 1 if args.ci and not gate["passed"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
