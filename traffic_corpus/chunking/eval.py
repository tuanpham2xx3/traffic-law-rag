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

from traffic_corpus.chunking.bm25 import BM25_QUERY_STRATEGIES, BM25_TEXT_MODES, build_bm25_index, search
from traffic_corpus.chunking.lookup import lookup_query


VALID_MODES = {"location", "bm25"}
VALID_CASE_TYPES = {"exact_citation_lookup", "amendment_mapping_lookup", "validity_lookup", "natural_scenario_lookup"}
VALID_STATUSES = {"ok", "ambiguous", "not_found", "parse_failed"}
DEFAULT_QUERY_DATE = "2026-07-06"


@dataclass(frozen=True)
class EvalThresholds:
    location_accuracy: float | None = None
    recall_at_10: float | None = None
    exact_recall_at_1: float | None = None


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
        case_type = case.get("type")
        if case_type:
            if case_type not in VALID_CASE_TYPES:
                raise ValueError(f"case {case_id} has invalid type: {case_type}")
            case["query_date"] = str(case.get("query_date") or DEFAULT_QUERY_DATE)
            mode = "location" if case_type == "exact_citation_lookup" else "bm25"
            case["mode"] = case.get("mode") or mode
            expected_ids = [case["expected_chunk_id"]] if case.get("expected_chunk_id") else []
            expected_ids.extend(case.get("accepted_chunk_ids") or [])
            if case.get("expected_status", "ok") == "ok" and not expected_ids and not case.get("expected_location"):
                raise ValueError(f"case {case_id} requires expected_chunk_id, accepted_chunk_ids, or expected_location")
            continue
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


def _canonical_location(chunk: dict[str, Any]) -> dict[str, str | None]:
    path = chunk.get("article_path") or {}
    point = path.get("point")
    point_text = str(point).lower() if point is not None else None
    return {
        "doc_id": chunk.get("doc_id"),
        "article": _num(path.get("article")),
        "clause": str(path.get("clause")) if path.get("clause") is not None else None,
        "point": point_text.replace("đ", "d") if point_text else None,
    }


def _expected_location(case: dict[str, Any]) -> dict[str, str | None]:
    expected = case.get("expected_location") or {}
    point = expected.get("point")
    point_text = str(point).lower() if point is not None else None
    return {
        "doc_id": expected.get("doc_id"),
        "article": _num(expected.get("article")),
        "clause": str(expected.get("clause")) if expected.get("clause") is not None else None,
        "point": point_text.replace("đ", "d") if point_text else None,
    }


def _location_confusion(expected: dict[str, Any], actual: dict[str, Any] | None) -> str:
    if not actual:
        return "missing"
    for key, label in (("doc_id", "wrong_doc"), ("article", "wrong_article"), ("clause", "wrong_clause"), ("point", "wrong_point")):
        if expected.get(key) and expected.get(key) != actual.get(key):
            return label
    return "missing"


def _location_matches(expected: dict[str, Any], actual: dict[str, Any] | None) -> bool:
    if not actual:
        return False
    return all(not expected.get(key) or expected.get(key) == actual.get(key) for key in ("doc_id", "article", "clause", "point"))


def _accepted_chunk_ids(case: dict[str, Any]) -> set[str]:
    accepted = set(case.get("accepted_chunk_ids") or [])
    if case.get("expected_chunk_id"):
        accepted.add(str(case["expected_chunk_id"]))
    accepted.update(case.get("relevant_chunk_ids") or [])
    return accepted


def _validity_matches(chunk: dict[str, Any] | None, expected: dict[str, Any] | None) -> tuple[bool, list[str]]:
    if not expected:
        return True, []
    if not chunk:
        return False, ["missing"]
    failures: list[str] = []
    validity = chunk.get("validity") or {}
    status_hint = chunk.get("status_hint") or validity.get("status_hint")
    if expected.get("status_hint") and expected["status_hint"] != status_hint:
        failures.append("validity_wrong")
    if "effective_date" in expected and expected.get("effective_date") != chunk.get("effective_date"):
        failures.append("validity_wrong")
    if expected.get("effective_date_verified") is not None and bool(expected["effective_date_verified"]) != bool(chunk.get("effective_date_verified")):
        failures.append("validity_wrong")
    conditional = chunk.get("conditional_validity") or validity.get("conditional_validity") or {}
    if expected.get("conditional_special_case") is not None and bool(expected["conditional_special_case"]) != bool(conditional.get("special_case")):
        failures.append("validity_wrong")
    return not failures, failures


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
        query_strategy=str(case.get("query_strategy") or "base"),
        query_date=case.get("query_date") or DEFAULT_QUERY_DATE,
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


def evaluate_typed_location_case(case: dict[str, Any], lookup_index: dict[str, Any], chunks_by_id: dict[str, dict[str, Any]]) -> dict[str, Any]:
    result = lookup_query(lookup_index, str(case["query"]))
    expected_status = case.get("expected_status", "ok")
    matches = result.get("matches") or []
    top_match = matches[0] if matches else None
    top_chunk = chunks_by_id.get(top_match.get("chunk_id")) if top_match else None
    accepted = _accepted_chunk_ids(case)
    expected_location = _expected_location(case)
    top_location = _canonical_location(top_chunk or top_match) if top_match else None
    status_ok = result.get("status") == expected_status
    chunk_ok = not accepted or bool(top_match and top_match.get("chunk_id") in accepted)
    location_ok = not case.get("expected_location") or _location_matches(expected_location, top_location)
    passed = bool(status_ok and expected_status == "ok" and (chunk_ok or location_ok))
    if expected_status != "ok":
        passed = status_ok
    if passed:
        failure_types: list[str] = []
    elif result.get("status") == "ambiguous":
        failure_types = ["ambiguous"]
    elif result.get("status") != expected_status:
        failure_types = [str(result.get("status") or "missing")]
    else:
        failure_types = [_location_confusion(expected_location, top_location)]
    return {
        "id": case["id"],
        "mode": "location",
        "type": case.get("type"),
        "query": case["query"],
        "query_date": case.get("query_date") or DEFAULT_QUERY_DATE,
        "tags": case.get("tags") or [case.get("type")],
        "passed": passed,
        "expected_status": expected_status,
        "actual_status": result.get("status"),
        "expected_location": expected_location,
        "top_location": top_location,
        "expected_doc_ids": [expected_location["doc_id"]] if expected_location.get("doc_id") else [],
        "matched_doc_ids": [m.get("doc_id") for m in matches[:10]],
        "matched_chunk_ids": [m.get("chunk_id") for m in matches[:10]],
        "rank": 1 if passed else None,
        "failure_types": failure_types,
    }


def evaluate_typed_bm25_case(
    case: dict[str, Any],
    bm25_index: dict[str, Any],
    chunks_by_id: dict[str, dict[str, Any]],
    *,
    top_k: int = 10,
    query_strategy: str = "base",
) -> dict[str, Any]:
    query = str(case.get("query") or case.get("question"))
    results = search(bm25_index, query, top_k=top_k, query_strategy=query_strategy, query_date=case.get("query_date") or DEFAULT_QUERY_DATE)
    accepted = _accepted_chunk_ids(case)
    expected_location = _expected_location(case)
    rank = None
    matched_chunk = None
    matched_by_location = False
    for idx, row in enumerate(results, start=1):
        chunk = chunks_by_id.get(row.get("chunk_id"))
        location_ok = bool(case.get("expected_location") and chunk and _location_matches(expected_location, _canonical_location(chunk)))
        chunk_ok = row.get("chunk_id") in accepted
        if chunk_ok or location_ok:
            rank = idx
            matched_chunk = chunk
            matched_by_location = location_ok
            break
    expected_validity = case.get("expected_validity") if matched_by_location or not case.get("expected_location") else None
    validity_ok, validity_failures = _validity_matches(matched_chunk, expected_validity)
    relation_ok = True
    if case.get("expected_relation_type") and matched_chunk:
        validity = matched_chunk.get("validity") or {}
        relation_ok = bool(validity.get(case["expected_relation_type"]))
    passed = rank is not None and rank <= top_k and validity_ok and relation_ok
    if passed:
        failure_types: list[str] = []
    elif validity_failures:
        failure_types = validity_failures
    elif not relation_ok:
        failure_types = ["relation_wrong"]
    elif not results:
        failure_types = ["no_match"]
    else:
        top_chunk = chunks_by_id.get(results[0].get("chunk_id"))
        failure_types = [_location_confusion(expected_location, _canonical_location(top_chunk) if top_chunk else None)]
    return {
        "id": case["id"],
        "mode": "bm25",
        "type": case.get("type"),
        "bm25_text_mode": bm25_index.get("text_mode"),
        "bm25_query_strategy": query_strategy,
        "query": query,
        "query_date": case.get("query_date") or DEFAULT_QUERY_DATE,
        "tags": case.get("tags") or [case.get("type")],
        "passed": passed,
        "expected_location": expected_location,
        "expected_doc_ids": [expected_location["doc_id"]] if expected_location.get("doc_id") else case.get("expected_doc_ids") or [],
        "relevant_chunk_ids": sorted(accepted),
        "matched_doc_ids": [r.get("doc_id") for r in results[:top_k]],
        "matched_chunk_ids": [r.get("chunk_id") for r in results[:top_k]],
        "rank": rank,
        "top_k": top_k,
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
    by_type: dict[str, dict[str, Any]] = {}
    for result in results:
        family = str(result.get("type") or result.get("mode") or "unknown")
        row = by_type.setdefault(
            family,
            {
                "cases": 0,
                "passed": 0,
                "recall_at_1": 0,
                "recall_at_5": 0,
                "recall_at_10": 0,
                "mrr_at_10_total": 0.0,
                "confusion": {},
            },
        )
        row["cases"] += 1
        row["passed"] += int(bool(result["passed"]))
        rank = result.get("rank")
        if rank:
            row["recall_at_1"] += int(rank <= 1)
            row["recall_at_5"] += int(rank <= 5)
            row["recall_at_10"] += int(rank <= 10)
            if rank <= 10:
                row["mrr_at_10_total"] += 1 / rank
        for failure_type in result.get("failure_types") or []:
            row["confusion"][failure_type] = row["confusion"].get(failure_type, 0) + 1
    for row in by_type.values():
        cases = row["cases"]
        row["accuracy"] = _rate(row["passed"], cases)
        row["recall_at_1"] = _rate(row["recall_at_1"], cases)
        row["recall_at_5"] = _rate(row["recall_at_5"], cases)
        row["recall_at_10"] = _rate(row["recall_at_10"], cases)
        row["mrr_at_10"] = row.pop("mrr_at_10_total") / cases if cases else 1.0
    by_bm25_text_mode: dict[str, dict[str, Any]] = {}
    for result in bm25:
        mode = str(result.get("bm25_text_mode") or "existing_index")
        row = by_bm25_text_mode.setdefault(mode, {"cases": 0, "passed": 0, "recall_at_1": 0, "recall_at_5": 0, "recall_at_10": 0})
        row["cases"] += 1
        row["passed"] += int(bool(result["passed"]))
        rank = result.get("rank")
        if rank:
            row["recall_at_1"] += int(rank <= 1)
            row["recall_at_5"] += int(rank <= 5)
            row["recall_at_10"] += int(rank <= 10)
    for row in by_bm25_text_mode.values():
        cases = row["cases"]
        row["accuracy"] = _rate(row["passed"], cases)
        row["recall_at_1"] = _rate(row["recall_at_1"], cases)
        row["recall_at_5"] = _rate(row["recall_at_5"], cases)
        row["recall_at_10"] = _rate(row["recall_at_10"], cases)
    by_bm25_query_strategy: dict[str, dict[str, Any]] = {}
    for result in bm25:
        strategy = str(result.get("bm25_query_strategy") or "base")
        row = by_bm25_query_strategy.setdefault(strategy, {"cases": 0, "passed": 0, "recall_at_1": 0, "recall_at_5": 0, "recall_at_10": 0})
        row["cases"] += 1
        row["passed"] += int(bool(result["passed"]))
        rank = result.get("rank")
        if rank:
            row["recall_at_1"] += int(rank <= 1)
            row["recall_at_5"] += int(rank <= 5)
            row["recall_at_10"] += int(rank <= 10)
    for row in by_bm25_query_strategy.values():
        cases = row["cases"]
        row["accuracy"] = _rate(row["passed"], cases)
        row["recall_at_1"] = _rate(row["recall_at_1"], cases)
        row["recall_at_5"] = _rate(row["recall_at_5"], cases)
        row["recall_at_10"] = _rate(row["recall_at_10"], cases)
    by_bm25_combo: dict[str, dict[str, Any]] = {}
    for result in bm25:
        combo = f"{result.get('bm25_text_mode') or 'existing_index'}::{result.get('bm25_query_strategy') or 'base'}"
        row = by_bm25_combo.setdefault(combo, {"cases": 0, "passed": 0, "recall_at_10": 0})
        row["cases"] += 1
        row["passed"] += int(bool(result["passed"]))
        rank = result.get("rank")
        if rank:
            row["recall_at_10"] += int(rank <= 10)
    for row in by_bm25_combo.values():
        cases = row["cases"]
        row["accuracy"] = _rate(row["passed"], cases)
        row["recall_at_10"] = _rate(row["recall_at_10"], cases)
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
        "by_type": by_type,
        "by_bm25_text_mode": by_bm25_text_mode,
        "by_bm25_query_strategy": by_bm25_query_strategy,
        "by_bm25_combo": by_bm25_combo,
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
    if metrics.get("by_type"):
        lines.extend(["", "## Metrics by family", "", "| Family | Cases | Passed | R@1 | R@5 | R@10 | MRR@10 |", "|---|---:|---:|---:|---:|---:|---:|"])
        for family, row in sorted(metrics["by_type"].items()):
            lines.append(
                f"| `{family}` | {row['cases']} | {row['passed']} | {row['recall_at_1']:.3f} | {row['recall_at_5']:.3f} | {row['recall_at_10']:.3f} | {row['mrr_at_10']:.3f} |"
            )
    if metrics.get("by_bm25_text_mode"):
        lines.extend(["", "## BM25 text modes", "", "| Mode | Cases | Passed | R@1 | R@5 | R@10 |", "|---|---:|---:|---:|---:|---:|"])
        for mode, row in sorted(metrics["by_bm25_text_mode"].items()):
            lines.append(f"| `{mode}` | {row['cases']} | {row['passed']} | {row['recall_at_1']:.3f} | {row['recall_at_5']:.3f} | {row['recall_at_10']:.3f} |")
    if metrics.get("by_bm25_query_strategy"):
        lines.extend(["", "## BM25 query strategies", "", "| Strategy | Cases | Passed | R@1 | R@5 | R@10 |", "|---|---:|---:|---:|---:|---:|"])
        for strategy, row in sorted(metrics["by_bm25_query_strategy"].items()):
            lines.append(f"| `{strategy}` | {row['cases']} | {row['passed']} | {row['recall_at_1']:.3f} | {row['recall_at_5']:.3f} | {row['recall_at_10']:.3f} |")
    if metrics.get("by_bm25_combo"):
        lines.extend(["", "## BM25 mode x strategy", "", "| Combo | Cases | Passed | R@10 |", "|---|---:|---:|---:|"])
        for combo, row in sorted(metrics["by_bm25_combo"].items()):
            lines.append(f"| `{combo}` | {row['cases']} | {row['passed']} | {row['recall_at_10']:.3f} |")
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def _write_failures(path: Path, results: list[dict[str, Any]]) -> None:
    failures = [r for r in results if not r["passed"]]
    lines = ["# Corpus v1 retrieval failures", ""]
    if not failures:
        lines.append("No failures.")
    for failure in failures:
        if len(lines) > 2:
            lines.append("")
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
    bm25_text_modes: list[str] | None = None,
    bm25_query_strategies: list[str] | None = None,
) -> dict[str, Any]:
    cases = load_gold(gold_path)
    lookup_index = _load_json(lookup_path)
    bm25_index = _load_json(bm25_path)
    chunks = _load_jsonl(chunks_path)
    chunks_by_id = {chunk["chunk_id"]: chunk for chunk in chunks}
    typed_cases = [case for case in cases if case.get("type")]
    indexes_by_mode = {}
    for mode in bm25_text_modes or []:
        if mode not in BM25_TEXT_MODES:
            raise ValueError(f"invalid BM25 text mode: {mode}")
        indexes_by_mode[mode] = build_bm25_index(chunks, text_mode=mode)
    query_strategies = bm25_query_strategies or ["base"]
    for strategy in query_strategies:
        if strategy not in BM25_QUERY_STRATEGIES:
            raise ValueError(f"invalid BM25 query strategy: {strategy}")
    effective_modes = bm25_text_modes or [bm25_index.get("text_mode", "existing_index")]
    if thresholds.recall_at_10 is not None and (len(effective_modes) > 1 or len(query_strategies) > 1):
        raise ValueError("recall_at_10 threshold requires exactly one BM25 text mode and one query strategy; matrix runs are diagnostic")
    results = []
    for case in cases:
        if case.get("type") == "exact_citation_lookup":
            results.append(evaluate_typed_location_case(case, lookup_index, chunks_by_id))
        elif case.get("type"):
            if indexes_by_mode:
                for mode, index in indexes_by_mode.items():
                    for strategy in query_strategies:
                        row = evaluate_typed_bm25_case(case, index, chunks_by_id, query_strategy=strategy)
                        row["id"] = f"{row['id']}::{mode}::{strategy}"
                        results.append(row)
            else:
                for strategy in query_strategies:
                    results.append(evaluate_typed_bm25_case(case, bm25_index, chunks_by_id, query_strategy=strategy))
        elif case["mode"] == "location":
            results.append(evaluate_location_case(case, lookup_index))
        else:
            results.append(evaluate_bm25_case(case, bm25_index))
    report = {
        "gold_path": str(gold_path),
        "lookup_path": str(lookup_path),
        "bm25_path": str(bm25_path),
        "chunks_path": str(chunks_path),
        "chunk_count": len(chunks),
        "typed_case_count": len(typed_cases),
        "bm25_text_modes": effective_modes,
        "bm25_query_strategies": query_strategies,
        "metrics": _metrics(results),
        "results": results,
    }
    failed_thresholds = []
    metrics = report["metrics"]
    if thresholds.location_accuracy is not None and metrics["location_accuracy"] < thresholds.location_accuracy:
        failed_thresholds.append("location_accuracy")
    if thresholds.recall_at_10 is not None and metrics["recall_at_10"] < thresholds.recall_at_10:
        failed_thresholds.append("recall_at_10")
    exact = metrics.get("by_type", {}).get("exact_citation_lookup")
    if thresholds.exact_recall_at_1 is not None and exact and exact["recall_at_1"] < thresholds.exact_recall_at_1:
        failed_thresholds.append("exact_citation_lookup.recall_at_1")
    report["failed_thresholds"] = failed_thresholds
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "corpus_v1_retrieval_report.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2, sort_keys=True),
        encoding="utf-8",
    )
    _write_summary(out_dir / "corpus_v1_retrieval_summary.md", report)
    _write_failures(out_dir / "corpus_v1_retrieval_failures.md", results)
    if typed_cases:
        (out_dir / "report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2, sort_keys=True), encoding="utf-8")
        _write_summary(out_dir / "report.md", report)
        _write_failures(out_dir / "failures.md", results)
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
    parser.add_argument("--fail-under-exact-recall-at-1", type=float, default=None)
    parser.add_argument(
        "--bm25-text-modes",
        default="",
        help="Comma-separated modes to rebuild from --chunks for typed BM25 cases: text_only,enriched_text_lite,enriched_text_full",
    )
    parser.add_argument(
        "--bm25-query-strategies",
        default="base",
        help="Comma-separated query strategies for typed BM25 cases: base,normalized,normalized_rerank",
    )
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
            exact_recall_at_1=args.fail_under_exact_recall_at_1,
        ),
        bm25_text_modes=[mode.strip() for mode in args.bm25_text_modes.split(",") if mode.strip()],
        bm25_query_strategies=[strategy.strip() for strategy in args.bm25_query_strategies.split(",") if strategy.strip()],
    )
    print(json.dumps({"metrics": report["metrics"], "failed_thresholds": report["failed_thresholds"]}, ensure_ascii=False, indent=2))
    return 1 if report["failed_thresholds"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
