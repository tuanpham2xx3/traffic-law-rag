"""RF10 retrieval-only ablation benchmark runner."""

from __future__ import annotations

import argparse
import json
import statistics
import subprocess
import sys
import time
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any, Iterable, Mapping

from traffic_corpus.chunking.bm25 import build_bm25_index, search
from traffic_rag.eval_ablation.schemas import (
    CAMPAIGN,
    DEFAULT_BM25_INDEX,
    DEFAULT_CORPUS_CHUNKS,
    DEFAULT_GRAPHITI_EVIDENCE,
    MODEL_LOCK,
    RETRIEVAL_ONLY_MODE,
    normalize_sources,
)
from traffic_rag.runtime.retriever import (
    RETRIEVER_BM25_BASELINE,
    RETRIEVER_BM25_SAFE_ROUTER,
    RETRIEVER_BM25_VALIDITY_LOCATION_LOCKED_CANDIDATE,
    RETRIEVER_FRAMEWORK_SCENARIO_CANDIDATE,
    run_variant,
)


VARIANT_A = "A_no_parser_no_framework"
VARIANT_B = "B_parser_only_router_guard"
VARIANT_C = "C_parser_framework"
VARIANT_D = "D_parser_framework_graphiti_frozen"
DEFAULT_VARIANTS = (VARIANT_A, VARIANT_B, VARIANT_C, VARIANT_D)


@dataclass(frozen=True)
class RF10VariantConfig:
    variant: str
    parser_enabled: bool
    framework_enabled: bool
    graphiti_frozen_enabled: bool
    retrieval_variant: str
    notes: str


VARIANT_CONFIGS = {
    VARIANT_A: RF10VariantConfig(
        variant=VARIANT_A,
        parser_enabled=False,
        framework_enabled=False,
        graphiti_frozen_enabled=False,
        retrieval_variant=RETRIEVER_BM25_BASELINE,
        notes="plain BM25 over the same frozen corpus",
    ),
    VARIANT_B: RF10VariantConfig(
        variant=VARIANT_B,
        parser_enabled=True,
        framework_enabled=False,
        graphiti_frozen_enabled=False,
        retrieval_variant=RETRIEVER_BM25_SAFE_ROUTER,
        notes="parser/routing guard effect without framework decomposition",
    ),
    VARIANT_C: RF10VariantConfig(
        variant=VARIANT_C,
        parser_enabled=True,
        framework_enabled=True,
        graphiti_frozen_enabled=False,
        retrieval_variant=RETRIEVER_FRAMEWORK_SCENARIO_CANDIDATE,
        notes="parser plus framework scenario decomposition",
    ),
    VARIANT_D: RF10VariantConfig(
        variant=VARIANT_D,
        parser_enabled=True,
        framework_enabled=True,
        graphiti_frozen_enabled=True,
        retrieval_variant=RETRIEVER_FRAMEWORK_SCENARIO_CANDIDATE,
        notes="same retrieval as C plus frozen RF9/RF9.1 Graphiti sidecar evidence metadata; no rebuild",
    ),
}


def _git(*args: str, cwd: Path | None = None) -> str:
    result = subprocess.run(
        ["git", *args],
        cwd=cwd,
        check=False,
        capture_output=True,
        text=True,
        encoding="utf-8",
    )
    return (result.stdout or "").strip()


def _load_jsonl(path: Path) -> list[dict[str, Any]]:
    rows = []
    with path.open("r", encoding="utf-8") as handle:
        for line in handle:
            if line.strip():
                rows.append(json.loads(line))
    return rows


def _load_index(chunks_path: Path, bm25_index_path: Path) -> tuple[list[dict[str, Any]], dict[str, Any], str]:
    chunks = _load_jsonl(chunks_path)
    if bm25_index_path.is_file():
        try:
            index = json.loads(bm25_index_path.read_text(encoding="utf-8"))
            if int(index.get("doc_count") or 0) == len(chunks):
                return chunks, index, "prebuilt_bm25_index"
        except json.JSONDecodeError:
            pass
    return chunks, build_bm25_index(chunks), "rebuilt_from_chunks"


def _rank_of_any(retrieved: list[str], expected: list[str]) -> int | None:
    expected_set = set(expected)
    for index, chunk_id in enumerate(retrieved, start=1):
        if chunk_id in expected_set:
            return index
    return None


def _location_tokens(values: Iterable[str]) -> set[str]:
    tokens: set[str] = set()
    for value in values:
        for part in str(value).split("::"):
            if part.startswith(("dieu_", "khoan_", "diem_")):
                tokens.add(part)
    return tokens


def _location_key(chunk_id: str) -> tuple[str, tuple[str, ...]]:
    parts = str(chunk_id).split("::")
    doc_id = parts[0] if parts else ""
    location_parts = tuple(part for part in parts[1:] if part.startswith(("dieu_", "khoan_", "diem_")))
    return doc_id, location_parts


def _canonicalize_expected_citations(
    cases: list[dict[str, Any]], chunk_ids: set[str]
) -> tuple[list[dict[str, Any]], list[dict[str, str]], list[str], list[dict[str, Any]]]:
    by_location: dict[tuple[str, tuple[str, ...]], str] = {}
    for chunk_id in sorted(chunk_ids):
        key = _location_key(chunk_id)
        if key[0] and key[1]:
            by_location.setdefault(key, chunk_id)
    rewritten_cases: list[dict[str, Any]] = []
    rewrites: list[dict[str, str]] = []
    unresolved: set[str] = set()
    excluded: list[dict[str, Any]] = []
    for case in cases:
        rewritten = dict(case)
        citations = []
        unresolved_for_case = []
        for citation in case.get("expected_citations") or []:
            citation_text = str(citation)
            if citation_text in chunk_ids:
                citations.append(citation_text)
                continue
            replacement = by_location.get(_location_key(citation_text))
            if replacement:
                citations.append(replacement)
                rewrites.append({"case_id": str(case.get("case_id")), "from": citation_text, "to": replacement})
            else:
                citations.append(citation_text)
                unresolved.add(citation_text)
                unresolved_for_case.append(citation_text)
        if unresolved_for_case:
            excluded.append(
                {
                    "case_id": str(case.get("case_id")),
                    "reason": "expected_citation_not_in_corpus",
                    "unresolved_expected_citations": unresolved_for_case,
                }
            )
            continue
        rewritten["expected_citations"] = citations
        rewritten_cases.append(rewritten)
    return rewritten_cases, rewrites, sorted(unresolved), excluded


def _citation_candidate_validity(retrieved: list[str], expected_citations: list[str]) -> dict[str, Any]:
    expected_set = set(expected_citations)
    retrieved_set = set(retrieved)
    expected_locations = _location_tokens(expected_citations)
    retrieved_locations = _location_tokens(retrieved)
    return {
        "exact_citation_hit": bool(expected_set & retrieved_set) if expected_set else True,
        "location_token_hit": bool(expected_locations & retrieved_locations) if expected_locations else True,
        "expected_location_tokens": sorted(expected_locations),
        "retrieved_location_tokens": sorted(retrieved_locations),
    }


def _served_route(config: RF10VariantConfig, query_group: str, filters: Mapping[str, Any]) -> tuple[str, bool, str | None]:
    if query_group in {"exact_guard", "validity_guard", "scenario_validity"} and config.variant in {VARIANT_C, VARIANT_D}:
        delegated = filters.get("delegated_filters") if isinstance(filters.get("delegated_filters"), Mapping) else {}
        if filters.get("router") == RETRIEVER_FRAMEWORK_SCENARIO_CANDIDATE and delegated:
            return RETRIEVER_BM25_VALIDITY_LOCATION_LOCKED_CANDIDATE, True, "protected_validity_or_location_delegate"
    if config.variant == VARIANT_D and config.graphiti_frozen_enabled:
        return "framework_scenario_candidate_with_graphiti_frozen_sidecar", False, None
    return config.retrieval_variant, False, None


def _run_variant(
    *,
    config: RF10VariantConfig,
    case: Mapping[str, Any],
    index: dict[str, Any],
    top_k: int,
    candidate_k: int,
) -> dict[str, Any]:
    query = str(case["query"])
    query_date = str(case.get("query_date") or "") or None
    started = time.perf_counter()
    if config.variant == VARIANT_A:
        rows = search(index, query, top_k=top_k)
        filters: dict[str, Any] = {"router": RETRIEVER_BM25_BASELINE}
    else:
        rows, filters = run_variant(
            variant=config.retrieval_variant,
            query=query,
            index=index,
            top_k=top_k,
            candidate_k=candidate_k,
            query_date=query_date,
        )
    latency_ms = (time.perf_counter() - started) * 1000
    retrieved = [str(row.get("chunk_id") or "") for row in rows if row.get("chunk_id")]
    retrieved_docs = [str(row.get("doc_id") or "") for row in rows if row.get("doc_id")]
    expected_citations = [str(value) for value in case.get("expected_citations") or []]
    expected_docs = sorted({citation.split("::")[0] for citation in expected_citations if "::" in citation})
    rank = _rank_of_any(retrieved, expected_citations)
    expected_route = str(case.get("expected_route_family") or "")
    served_route, fallback_used, fallback_reason = _served_route(config, str(case.get("query_group") or ""), filters)
    citation_validity = _citation_candidate_validity(retrieved, expected_citations)
    return {
        "case_id": case["case_id"],
        "variant": config.variant,
        "query_group": case.get("query_group"),
        "expected_route_family": expected_route,
        "served_route": served_route,
        "retrieved_citations": retrieved,
        "retrieved_doc_ids": retrieved_docs,
        "retrieved_candidate_count": len(retrieved),
        "retrieval_call_count": 1,
        "answer": None,
        "refusal": bool(case.get("expected_refusal")) and not retrieved,
        "validity_result": {
            "expected_validity_behavior": case.get("expected_validity_behavior"),
            **citation_validity,
        },
        "safety_counters": {
            "answer_generation_disabled": True,
            "gemini_model_lock": MODEL_LOCK,
            "graphiti_rebuild_disabled": True,
            "agent_judge_disabled": True,
        },
        "latency_ms": latency_ms,
        "fallback_used": fallback_used,
        "fallback_reason": fallback_reason,
        "rank": rank,
        "hit_at_k": rank is not None if expected_citations else True,
        "mrr": 1.0 / rank if rank else 0.0,
        "expected_citations": expected_citations,
        "expected_doc_ids": expected_docs,
        "expected_doc_hit": bool(set(expected_docs) & set(retrieved_docs)) if expected_docs else True,
        "trace": {
            "retrieval_only": True,
            "filters": filters,
            "variant_config": asdict(config),
        },
    }


def _percentile(values: list[float], q: float) -> float:
    if not values:
        return 0.0
    ordered = sorted(values)
    index = min(len(ordered) - 1, max(0, round((len(ordered) - 1) * q)))
    return ordered[index]


def _summarize(rows: list[dict[str, Any]]) -> dict[str, Any]:
    if not rows:
        return {
            "cases": 0,
            "hit_at_k": 0.0,
            "mrr": 0.0,
            "expected_doc_hit_rate": 0.0,
            "exact_citation_hit_rate": 0.0,
            "location_token_hit_rate": 0.0,
            "fallback_rate": 0.0,
            "latency_ms_avg": 0.0,
            "latency_ms_p95": 0.0,
        }
    latencies = [float(row["latency_ms"]) for row in rows]
    return {
        "cases": len(rows),
        "hit_at_k": sum(1 for row in rows if row["hit_at_k"]) / len(rows),
        "mrr": statistics.fmean(float(row["mrr"]) for row in rows),
        "expected_doc_hit_rate": sum(1 for row in rows if row["expected_doc_hit"]) / len(rows),
        "exact_citation_hit_rate": sum(1 for row in rows if row["validity_result"]["exact_citation_hit"]) / len(rows),
        "location_token_hit_rate": sum(1 for row in rows if row["validity_result"]["location_token_hit"]) / len(rows),
        "fallback_rate": sum(1 for row in rows if row["fallback_used"]) / len(rows),
        "latency_ms_avg": statistics.fmean(latencies),
        "latency_ms_p95": _percentile(latencies, 0.95),
    }


def _grouped_summary(rows: list[dict[str, Any]], field: str) -> dict[str, Any]:
    values = sorted({str(row.get(field) or "unknown") for row in rows})
    return {value: _summarize([row for row in rows if str(row.get(field) or "unknown") == value]) for value in values}


def _graphiti_evidence_report(paths: Iterable[Path]) -> dict[str, Any]:
    rows = []
    for path in paths:
        rows.append({"path": str(path), "exists": path.is_file(), "bytes": path.stat().st_size if path.is_file() else 0})
    return {
        "mode": "frozen_rf9_rf9_1_evidence_only",
        "rebuild_attempted": False,
        "all_required_paths_exist": all(row["exists"] for row in rows),
        "paths": rows,
    }


def run_benchmark(
    *,
    cases_path: Path,
    chunks_path: Path,
    bm25_index_path: Path,
    graphiti_evidence_paths: list[Path],
    top_k: int,
    candidate_k: int,
    variants: list[str],
) -> dict[str, Any]:
    cases = json.loads(cases_path.read_text(encoding="utf-8"))
    if not isinstance(cases, list):
        raise ValueError(f"{cases_path} must contain a normalized RF10 case list")
    chunks, index, index_source = _load_index(chunks_path, bm25_index_path)
    chunk_ids = {str(chunk["chunk_id"]) for chunk in chunks}
    original_case_count = len(cases)
    cases, citation_rewrites, missing_expected, excluded_cases = _canonicalize_expected_citations(cases, chunk_ids)
    variant_configs = [VARIANT_CONFIGS[name] for name in variants]
    results = []
    for config in variant_configs:
        for case in cases:
            results.append(_run_variant(config=config, case=case, index=index, top_k=top_k, candidate_k=candidate_k))
    summary = {name: _summarize([row for row in results if row["variant"] == name]) for name in variants}
    by_group = {name: _grouped_summary([row for row in results if row["variant"] == name], "query_group") for name in variants}
    best_variant = max(
        summary,
        key=lambda name: (
            summary[name]["hit_at_k"],
            summary[name]["mrr"],
            summary[name]["location_token_hit_rate"],
            -summary[name]["latency_ms_avg"],
        ),
    )
    return {
        "campaign": CAMPAIGN,
        "mode": RETRIEVAL_ONLY_MODE,
        "answer_generation_enabled": False,
        "gemini_model_lock": MODEL_LOCK,
        "agent_assisted_eval": {
            "used_for_final_answers": False,
            "used_as_sole_judge": False,
        },
        "git": {
            "cwd": str(Path.cwd()),
            "head": _git("rev-parse", "HEAD") or None,
            "status_short": _git("status", "--short").splitlines(),
        },
        "inputs": {
            "cases_path": str(cases_path),
            "chunks_path": str(chunks_path),
            "bm25_index_path": str(bm25_index_path),
            "index_source": index_source,
            "top_k": top_k,
            "candidate_k": candidate_k,
            "chunk_count": len(chunks),
            "case_count": len(cases),
            "original_case_count": original_case_count,
            "excluded_case_count": len(excluded_cases),
            "excluded_cases": excluded_cases,
            "missing_expected_citations_in_corpus": missing_expected,
            "expected_citation_canonicalizations": citation_rewrites,
        },
        "graphiti_frozen_evidence": _graphiti_evidence_report(graphiti_evidence_paths),
        "variants": [asdict(config) for config in variant_configs],
        "summary": summary,
        "by_query_group": by_group,
        "best_variant": best_variant,
        "results": results,
        "decision": "rf10_retrieval_only_benchmark_complete",
    }


def write_artifacts(report: dict[str, Any], out_dir: Path) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "rf10_retrieval_benchmark_report.json").write_text(
        json.dumps({key: value for key, value in report.items() if key != "results"}, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    (out_dir / "rf10_retrieval_benchmark_results.jsonl").write_text(
        "\n".join(json.dumps(row, ensure_ascii=False, sort_keys=True) for row in report["results"]) + "\n",
        encoding="utf-8",
    )
    write_summary(report, out_dir / "rf10_retrieval_benchmark_summary.md")


def _fmt(value: float) -> str:
    return f"{value:.3f}"


def write_summary(report: dict[str, Any], path: Path) -> None:
    lines = [
        "# RF10 Retrieval-Only Benchmark Summary",
        "",
        f"Decision: `{report['decision']}`",
        f"Mode: `{report['mode']}`",
        f"Answer generation enabled: `{report['answer_generation_enabled']}`",
        f"Gemini model lock: `{report['gemini_model_lock']}`",
        f"Cases: `{report['inputs']['case_count']}`",
        f"Top-k: `{report['inputs']['top_k']}`",
        f"Best variant: `{report['best_variant']}`",
        f"Graphiti rebuild attempted: `{report['graphiti_frozen_evidence']['rebuild_attempted']}`",
        "",
        "## Overall",
        "",
        "| Variant | Hit@K | MRR | Doc Hit | Exact Citation | Location Token | Fallback | Avg ms | P95 ms |",
        "|---|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for variant, metrics in report["summary"].items():
        lines.append(
            f"| `{variant}` | {_fmt(metrics['hit_at_k'])} | {_fmt(metrics['mrr'])} | {_fmt(metrics['expected_doc_hit_rate'])} | "
            f"{_fmt(metrics['exact_citation_hit_rate'])} | {_fmt(metrics['location_token_hit_rate'])} | {_fmt(metrics['fallback_rate'])} | "
            f"{_fmt(metrics['latency_ms_avg'])} | {_fmt(metrics['latency_ms_p95'])} |"
        )
    lines.extend(["", "## Query Groups", ""])
    for variant, groups in report["by_query_group"].items():
        lines.extend([f"### {variant}", "", "| Query group | Cases | Hit@K | MRR | Doc Hit |", "|---|---:|---:|---:|---:|"])
        for group, metrics in groups.items():
            lines.append(f"| `{group}` | {metrics['cases']} | {_fmt(metrics['hit_at_k'])} | {_fmt(metrics['mrr'])} | {_fmt(metrics['expected_doc_hit_rate'])} |")
        lines.append("")
    if report["inputs"]["excluded_cases"]:
        lines.extend(
            [
                "## Excluded Stale Gold Cases",
                "",
                f"Excluded cases: `{report['inputs']['excluded_case_count']}` of `{report['inputs']['original_case_count']}`.",
                "These cases were not evaluated because their expected citations are not present in the frozen corpus.",
                "",
            ]
        )
        for row in report["inputs"]["excluded_cases"]:
            lines.append(f"- `{row['case_id']}`: `{', '.join(row['unresolved_expected_citations'])}`")
    elif report["inputs"]["missing_expected_citations_in_corpus"]:
        lines.extend(["## Missing Expected Citations In Evaluated Set", ""])
        for citation in report["inputs"]["missing_expected_citations_in_corpus"][:50]:
            lines.append(f"- `{citation}`")
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cases", type=Path, default=Path("data/laws/eval/rf10/eval_set/eval_cases_normalized.json"))
    parser.add_argument("--chunks", type=Path, default=DEFAULT_CORPUS_CHUNKS)
    parser.add_argument("--bm25-index", type=Path, default=DEFAULT_BM25_INDEX)
    parser.add_argument("--graphiti-evidence", type=Path, action="append")
    parser.add_argument("--variant", choices=DEFAULT_VARIANTS, action="append")
    parser.add_argument("--top-k", type=int, default=10)
    parser.add_argument("--candidate-k", type=int, default=50)
    parser.add_argument("--out-dir", type=Path, default=Path("data/laws/eval/rf10/retrieval_benchmark"))
    return parser


def main(argv: list[str] | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    args = build_parser().parse_args(argv)
    graphiti_paths = list(args.graphiti_evidence) if args.graphiti_evidence else list(DEFAULT_GRAPHITI_EVIDENCE)
    variants = list(args.variant) if args.variant else list(DEFAULT_VARIANTS)
    report = run_benchmark(
        cases_path=args.cases,
        chunks_path=args.chunks,
        bm25_index_path=args.bm25_index,
        graphiti_evidence_paths=graphiti_paths,
        top_k=args.top_k,
        candidate_k=args.candidate_k,
        variants=variants,
    )
    write_artifacts(report, args.out_dir)
    print(
        json.dumps(
            {
                "decision": report["decision"],
                "case_count": report["inputs"]["case_count"],
                "best_variant": report["best_variant"],
                "out_dir": str(args.out_dir),
            },
            ensure_ascii=False,
            sort_keys=True,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
