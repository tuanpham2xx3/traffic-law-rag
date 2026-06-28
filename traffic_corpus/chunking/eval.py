"""Gold-set evaluator for Traffic-RAG retrieval quality gates."""

from __future__ import annotations

import argparse
import json
import re
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yaml

from traffic_corpus.chunking.bm25 import search
from traffic_corpus.chunking.lookup import lookup_query


VALID_MODES = {"location", "bm25"}
VALID_STATUSES = {"ok", "ambiguous", "not_found", "parse_failed"}


@dataclass(frozen=True)
class EvalThresholds:
    location_accuracy: float | None = None
    recall_at_10: float | None = None


def _load_json(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def _load_jsonl(path: Path) -> list[dict[str, Any]]:
    rows = []
    with path.open("r", encoding="utf-8") as f:
        for line in f:
            if line.strip():
                rows.append(json.loads(line))
    return rows


def load_gold(path: Path) -> list[dict[str, Any]]:
    raw = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    cases = raw.get("cases")
    if not isinstance(cases, list):
        raise ValueError("gold file must contain a top-level cases list")
    seen: set[str] = set()
    for idx, case in enumerate(cases, start=1):
        if not isinstance(case, dict):
            raise ValueError(f"case #{idx} must be an object")
        case_id = case.get("id")
        if not case_id:
            raise ValueError(f"case #{idx} is missing id")
        if case_id in seen:
            raise ValueError(f"duplicate case id: {case_id}")
        seen.add(str(case_id))
        if not case.get("query") and not case.get("question"):
            raise ValueError(f"case {case_id} is missing query/question")
        mode = case.get("mode") or ("bm25" if case.get("question") else None)
        case["mode"] = mode
        if mode not in VALID_MODES:
            raise ValueError(f"case {case_id} has invalid mode: {mode}")
        status = case.get("expected_status", "ok")
        if status not in VALID_STATUSES:
            raise ValueError(f"case {case_id} has invalid expected_status: {status}")
        if mode == "bm25" and status == "ok" and not case.get("relevant_chunk_ids"):
            raise ValueError(f"case {case_id} expected_status=ok requires relevant_chunk_ids")
        if mode == "location" and status == "ok" and not case.get("expected_doc_ids"):
            raise ValueError(f"case {case_id} expected_status=ok requires expected_doc_ids")
    return cases


def _num(value: Any) -> str | None:
    match = re.search(r"\d+", str(value or ""))
    return match.group(0) if match else None


def _path_matches(actual: dict[str, Any], expected: dict[str, Any]) -> bool:
    actual_path = actual.get("article_path") or {}
    checks = {
        "article": _num,
        "clause": lambda v: str(v) if v is not None else None,
        "point": lambda v: str(v).lower() if v is not None else None,
    }
    for key, normalizer in checks.items():
        if key not in expected:
            continue
        expected_value = normalizer(expected.get(key))
        actual_value = normalizer(actual_path.get(key))
        if expected_value != actual_value:
            return False
    return True


def _classify_location_failure(case: dict[str, Any], result: dict[str, Any]) -> list[str]:
    expected_status = case.get("expected_status", "ok")
    if result.get("status") != expected_status:
        if result.get("status") == "parse_failed":
            return ["parse_failed"]
        if result.get("status") == "ambiguous":
            return ["ambiguous_expected" if expected_status == "ambiguous" else "alias_missing"]
        if result.get("status") == "not_found":
            return ["no_match"]
    matches = result.get("matches") or []
    expected_docs = set(case.get("expected_doc_ids") or [])
    if expected_docs and not any(m.get("doc_id") in expected_docs for m in matches):
        return ["wrong_doc"]
    expected_paths = case.get("expected_article_paths") or []
    if expected_paths and not any(_path_matches(m, p) for m in matches for p in expected_paths):
        return ["wrong_article"]
    return ["no_match"]


def evaluate_location_case(case: dict[str, Any], lookup_index: dict[str, Any]) -> dict[str, Any]:
    result = lookup_query(lookup_index, str(case["query"]))
    expected_status = case.get("expected_status", "ok")
    matches = result.get("matches") or []
    expected_docs = set(case.get("expected_doc_ids") or [])
    expected_paths = case.get("expected_article_paths") or []
    status_ok = result.get("status") == expected_status
    doc_ok = not expected_docs or any(m.get("doc_id") in expected_docs for m in matches)
    path_ok = not expected_paths or any(_path_matches(m, p) for m in matches for p in expected_paths)
    passed = bool(status_ok and (expected_status != "ok" or (doc_ok and path_ok)))
    return {
        "id": case["id"],
        "mode": "location",
        "query": case["query"],
        "tags": case.get("tags") or ([case["category"]] if case.get("category") else []),
        "passed": passed,
        "expected_status": expected_status,
        "actual_status": result.get("status"),
        "expected_doc_ids": list(expected_docs),
        "matched_doc_ids": sorted({m.get("doc_id") for m in matches if m.get("doc_id")}),
        "matched_chunk_ids": [m.get("chunk_id") for m in matches[:10]],
        "failure_types": [] if passed else _classify_location_failure(case, result),
    }


def evaluate_bm25_case(case: dict[str, Any], bm25_index: dict[str, Any], *, top_k: int = 10) -> dict[str, Any]:
    filters = case.get("filters") or {}
    min_rank = int(case.get("min_rank") or top_k)
    query = str(case.get("question") or case.get("query"))
    results = search(
        bm25_index,
        query,
        top_k=max(top_k, min_rank),
        doc_id=filters.get("doc_id"),
        topic=filters.get("topic"),
        doc_role=filters.get("doc_role"),
    )
    expected_docs = set(case.get("expected_doc_ids") or [])
    relevant_chunks = set(case.get("relevant_chunk_ids") or [])
    rank = None
    for idx, row in enumerate(results, start=1):
        if row.get("chunk_id") in relevant_chunks:
            rank = idx
            break
    passed = rank is not None and rank <= min_rank
    if passed:
        failure_types: list[str] = []
    elif not results:
        failure_types = ["no_match"]
    elif rank is None:
        failure_types = ["wrong_doc"]
    else:
        failure_types = ["low_rank"]
    return {
        "id": case["id"],
        "mode": "bm25",
        "query": query,
        "tags": case.get("tags") or ([case["category"]] if case.get("category") else []),
        "passed": passed,
        "expected_doc_ids": sorted(expected_docs),
        "relevant_chunk_ids": sorted(relevant_chunks),
        "matched_doc_ids": [r.get("doc_id") for r in results[:top_k]],
        "matched_chunk_ids": [r.get("chunk_id") for r in results[:top_k]],
        "rank": rank,
        "top_k": top_k,
        "min_rank": min_rank,
        "filters": filters,
        "failure_types": failure_types,
    }


def _rate(numerator: int, denominator: int) -> float:
    return numerator / denominator if denominator else 1.0


def _metrics(results: list[dict[str, Any]]) -> dict[str, Any]:
    location = [r for r in results if r["mode"] == "location"]
    bm25 = [r for r in results if r["mode"] == "bm25"]
    location_ok = sum(1 for r in location if r["passed"])
    bm25_ok = sum(1 for r in bm25 if r["passed"])
    reciprocal_ranks = [1 / r["rank"] for r in bm25 if r.get("rank")]
    by_tag: dict[str, dict[str, Any]] = {}
    for result in results:
        for tag in result.get("tags") or ["untagged"]:
            row = by_tag.setdefault(tag, {"cases": 0, "passed": 0})
            row["cases"] += 1
            row["passed"] += int(bool(result["passed"]))
    for row in by_tag.values():
        row["accuracy"] = _rate(row["passed"], row["cases"])
    return {
        "cases": len(results),
        "passed": sum(1 for r in results if r["passed"]),
        "overall_accuracy": _rate(sum(1 for r in results if r["passed"]), len(results)),
        "location_cases": len(location),
        "location_passed": location_ok,
        "location_accuracy": _rate(location_ok, len(location)),
        "bm25_cases": len(bm25),
        "bm25_passed": bm25_ok,
        "recall_at_10": _rate(bm25_ok, len(bm25)),
        "mrr_at_10": sum(reciprocal_ranks) / len(bm25) if bm25 else 1.0,
        "empty_result_rate": _rate(sum(1 for r in bm25 if not r.get("matched_chunk_ids")), len(bm25)),
        "by_tag": by_tag,
    }


def _write_summary(path: Path, report: dict[str, Any]) -> None:
    metrics = report["metrics"]
    lines = [
        "# Corpus v1 retrieval evaluation summary",
        "",
        "| Metric | Value |",
        "|---|---:|",
        f"| Cases | {metrics['cases']} |",
        f"| Passed | {metrics['passed']} |",
        f"| Overall accuracy | {metrics['overall_accuracy']:.3f} |",
        f"| Location accuracy | {metrics['location_accuracy']:.3f} |",
        f"| BM25 Recall@10 | {metrics['recall_at_10']:.3f} |",
        f"| BM25 MRR@10 | {metrics['mrr_at_10']:.3f} |",
        f"| Empty result rate | {metrics['empty_result_rate']:.3f} |",
        "",
        "## Metrics by tag",
        "",
        "| Tag | Cases | Passed | Accuracy |",
        "|---|---:|---:|---:|",
    ]
    for tag, row in sorted(metrics["by_tag"].items()):
        lines.append(f"| `{tag}` | {row['cases']} | {row['passed']} | {row['accuracy']:.3f} |")
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def _write_failures(path: Path, results: list[dict[str, Any]]) -> None:
    failures = [r for r in results if not r["passed"]]
    lines = ["# Corpus v1 retrieval failures", ""]
    if not failures:
        lines.append("No failures.")
    for failure in failures:
        lines.extend(
            [
                f"## {failure['id']}",
                "",
                f"- Query: `{failure['query']}`",
                f"- Mode: `{failure['mode']}`",
                f"- Failure types: `{', '.join(failure['failure_types'])}`",
                f"- Expected docs: `{', '.join(failure.get('expected_doc_ids') or [])}`",
                f"- Matched docs: `{', '.join(failure.get('matched_doc_ids') or [])}`",
                f"- Matched chunks: `{', '.join(str(c) for c in failure.get('matched_chunk_ids') or [])}`",
                "",
            ]
        )
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def evaluate(
    *,
    gold_path: Path,
    lookup_path: Path,
    bm25_path: Path,
    chunks_path: Path,
    out_dir: Path,
    thresholds: EvalThresholds,
) -> dict[str, Any]:
    cases = load_gold(gold_path)
    lookup_index = _load_json(lookup_path)
    bm25_index = _load_json(bm25_path)
    # Loaded to validate the artifact exists and is readable for future exact chunk checks.
    chunks = _load_jsonl(chunks_path)
    results = []
    for case in cases:
        if case["mode"] == "location":
            results.append(evaluate_location_case(case, lookup_index))
        else:
            results.append(evaluate_bm25_case(case, bm25_index))
    report = {
        "gold_path": str(gold_path),
        "lookup_path": str(lookup_path),
        "bm25_path": str(bm25_path),
        "chunks_path": str(chunks_path),
        "chunk_count": len(chunks),
        "metrics": _metrics(results),
        "results": results,
    }
    failed_thresholds = []
    metrics = report["metrics"]
    if thresholds.location_accuracy is not None and metrics["location_accuracy"] < thresholds.location_accuracy:
        failed_thresholds.append("location_accuracy")
    if thresholds.recall_at_10 is not None and metrics["recall_at_10"] < thresholds.recall_at_10:
        failed_thresholds.append("recall_at_10")
    report["failed_thresholds"] = failed_thresholds
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "corpus_v1_retrieval_report.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2, sort_keys=True),
        encoding="utf-8",
    )
    _write_summary(out_dir / "corpus_v1_retrieval_summary.md", report)
    _write_failures(out_dir / "corpus_v1_retrieval_failures.md", results)
    return report


def main(argv: list[str] | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description="Evaluate corpus v1 retrieval quality against a YAML gold set.")
    parser.add_argument("--gold", type=Path, default=Path("tests/fixtures/retrieval-gold-set.yaml"))
    parser.add_argument("--lookup-index", type=Path, default=Path("data/laws/chunks/corpus_v1_lookup.json"))
    parser.add_argument("--bm25-index", type=Path, default=Path("data/laws/chunks/corpus_v1_bm25.json"))
    parser.add_argument("--chunks", type=Path, default=Path("data/laws/chunks/corpus_v1_chunks.jsonl"))
    parser.add_argument("--out-dir", type=Path, default=Path("data/laws/eval"))
    parser.add_argument("--fail-under-location-accuracy", type=float, default=None)
    parser.add_argument("--fail-under-recall-at-10", type=float, default=None)
    args = parser.parse_args(argv)
    report = evaluate(
        gold_path=args.gold,
        lookup_path=args.lookup_index,
        bm25_path=args.bm25_index,
        chunks_path=args.chunks,
        out_dir=args.out_dir,
        thresholds=EvalThresholds(
            location_accuracy=args.fail_under_location_accuracy,
            recall_at_10=args.fail_under_recall_at_10,
        ),
    )
    print(json.dumps({"metrics": report["metrics"], "failed_thresholds": report["failed_thresholds"]}, ensure_ascii=False, indent=2))
    return 1 if report["failed_thresholds"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
