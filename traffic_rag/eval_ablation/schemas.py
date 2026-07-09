"""Schemas and normalization helpers for RF10 eval-set setup."""

from __future__ import annotations

import hashlib
import json
import re
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any, Iterable, Mapping

import yaml


CAMPAIGN = "RF10"
MODEL_LOCK = "gemini-3.1-flash-lite"
RETRIEVAL_ONLY_MODE = "retrieval-only"

DEFAULT_CORPUS_DIR = Path("data/laws/runtime/corpus/current")
DEFAULT_CORPUS_CHUNKS = DEFAULT_CORPUS_DIR / "corpus_v1_chunks.jsonl"
DEFAULT_BM25_INDEX = DEFAULT_CORPUS_DIR / "corpus_v1_bm25.json"
DEFAULT_LOOKUP = DEFAULT_CORPUS_DIR / "corpus_v1_lookup.json"
DEFAULT_CORPUS_MANIFEST = DEFAULT_CORPUS_DIR / "corpus-manifest.json"
DEFAULT_VALIDITY_METADATA = Path("data/laws/metadata/validity_overrides.yaml")
DEFAULT_LOCATION_METADATA = Path("data/laws/metadata/documents.yaml")
DEFAULT_CLEAN_CHECKPOINT = "rf9.3-release-freeze-clean"

DEFAULT_GRAPHITI_EVIDENCE = (
    Path("data/laws/eval/rf9/graph_build/graph_build_report.json"),
    Path("data/laws/eval/rf9/graph_build/graph_provenance_report.json"),
    Path("data/laws/eval/rf9/design/graphiti_schema_contract.json"),
    Path("data/laws/eval/rf9/design/graphiti_route_policy.json"),
    Path("data/laws/eval/rf9/decision/report.json"),
)

DEFAULT_EVAL_SOURCES = (
    Path("tests/fixtures/situation-parser-gold-v1.yaml"),
    Path("tests/fixtures/framework-scenario-answer-real-corpus-gold-v1.yaml"),
    Path("tests/fixtures/framework-scenario-gold-v1.yaml"),
    Path("tests/fixtures/framework-scenario-answer-gold-v1.yaml"),
    Path("tests/fixtures/validity-gold-set.yaml"),
    Path("tests/fixtures/retrieval-gold-set.yaml"),
    Path("tests/fixtures/multihop-gold-set.yaml"),
    Path("tests/fixtures/rag-answer-gold-set.yaml"),
    Path("tests/fixtures/retrieval-bm25-hardening-gold-v2-dev-validation.yaml"),
)

FINAL_REQUIRED_GROUPS = {
    "natural_scenario",
    "multi_issue",
    "exception",
    "scenario_validity",
    "ambiguous",
    "low_confidence",
    "exact_guard",
    "validity_guard",
}


@dataclass(frozen=True)
class RF10GoldCase:
    case_id: str
    query: str
    query_group: str
    expected_route_family: str
    expected_required_facts: list[str] = field(default_factory=list)
    expected_citations: list[str] = field(default_factory=list)
    expected_articles: list[str] = field(default_factory=list)
    expected_clauses: list[str] = field(default_factory=list)
    expected_points: list[str] = field(default_factory=list)
    expected_validity_behavior: str = "not_applicable"
    expected_refusal: bool = False
    expected_issues: list[dict[str, Any]] = field(default_factory=list)
    source_gold_path: str = ""
    source_case_id: str = ""
    missing_gold_fields: list[str] = field(default_factory=list)
    notes: str = ""

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def sha256_file(path: Path) -> str | None:
    if not path.is_file():
        return None
    return hashlib.sha256(path.read_bytes()).hexdigest()


def source_slug(path: Path) -> str:
    stem = path.stem.lower()
    return re.sub(r"[^a-z0-9]+", "_", stem).strip("_") or "source"


def load_yaml_cases(path: Path) -> list[dict[str, Any]]:
    raw = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    cases = raw.get("cases") if isinstance(raw, Mapping) else raw
    if not isinstance(cases, list):
        raise ValueError(f"{path} must contain a list of cases or top-level cases")
    return [case for case in cases if isinstance(case, Mapping)]


def _strings(value: Any) -> list[str]:
    if value is None:
        return []
    if isinstance(value, str):
        return [value]
    if isinstance(value, Mapping):
        if isinstance(value.get("text"), str):
            return [value["text"]]
        if isinstance(value.get("chunk_id"), str):
            return [value["chunk_id"]]
        return [json.dumps(value, ensure_ascii=False, sort_keys=True)]
    if isinstance(value, Iterable):
        result: list[str] = []
        for item in value:
            result.extend(_strings(item))
        return result
    return [str(value)]


def _unique(values: Iterable[str]) -> list[str]:
    seen: set[str] = set()
    result: list[str] = []
    for value in values:
        text = str(value).strip()
        if text and text not in seen:
            result.append(text)
            seen.add(text)
    return result


def _extract_citations(case: Mapping[str, Any]) -> list[str]:
    citations: list[str] = []
    for key in ("expected_citations", "relevant_chunk_ids", "expected_chunk_ids"):
        citations.extend(_strings(case.get(key)))
    if case.get("expected_chunk_id"):
        citations.extend(_strings(case.get("expected_chunk_id")))
    expected = case.get("expected")
    if isinstance(expected, Mapping):
        citations.extend(_strings(expected.get("relevant_chunk_ids")))
        citations.extend(_strings(expected.get("expected_citations")))
    for fact in case.get("required_facts") or []:
        if isinstance(fact, Mapping):
            citations.extend(_strings(fact.get("supported_by")))
    return _unique(citations)


def _extract_required_facts(case: Mapping[str, Any]) -> list[str]:
    facts: list[str] = []
    facts.extend(_strings(case.get("required_facts")))
    facts.extend(_strings(case.get("supporting_text")))
    facts.extend(_strings(case.get("expected_hops")))
    facts.extend(_strings(case.get("expected_relationships")))
    facts.extend(_strings(case.get("expected_validity")))
    if case.get("expected_answer"):
        facts.extend(_strings(case.get("expected_answer")))
    if case.get("expected_valid_until"):
        facts.append(f"expected_valid_until={case['expected_valid_until']}")
    if case.get("expected_effective_date"):
        facts.append(f"expected_effective_date={case['expected_effective_date']}")
    expected = case.get("expected")
    if isinstance(expected, Mapping):
        facts.extend(_strings(expected.get("required_facts")))
        facts.extend(_strings(expected.get("supporting_text")))
    return _unique(facts)


def _extract_location_parts(citations: Iterable[str]) -> tuple[list[str], list[str], list[str]]:
    articles: list[str] = []
    clauses: list[str] = []
    points: list[str] = []
    for citation in citations:
        parts = str(citation).split("::")
        for part in parts:
            if part.startswith("dieu_"):
                articles.append(part)
            elif part.startswith("khoan_"):
                clauses.append(part)
            elif part.startswith("diem_"):
                points.append(part)
    return _unique(articles), _unique(clauses), _unique(points)


def _raw_group(case: Mapping[str, Any]) -> str:
    expected = case.get("expected")
    values = [
        case.get("group"),
        case.get("category"),
        case.get("type"),
        case.get("domain"),
        case.get("reasoning_type"),
        expected.get("query_type") if isinstance(expected, Mapping) else None,
        expected.get("scenario_decision") if isinstance(expected, Mapping) else None,
        case.get("id"),
    ]
    return " ".join(str(value) for value in values if value).casefold()


def normalize_query_group(case: Mapping[str, Any]) -> str:
    text = _raw_group(case)
    query = str(case.get("query") or case.get("question") or "").casefold()
    combined = f"{text} {query}"
    if "exact" in combined or "citation" in combined or "bypass_legal_location" in combined:
        return "exact_guard"
    scenario_validity_markers = {
        "validity_transition",
        "validity_license",
        "validity_action_required",
    }
    status = str(case.get("expected_status_at_query_time") or "").casefold()
    if (
        any(marker in combined for marker in scenario_validity_markers)
        or status in {"invalid", "action_required", "transitional", "expired"}
        or case.get("expected_valid_until") is not None
    ):
        return "scenario_validity"
    if "validity" in combined or "effective" in combined or "repeal" in combined or "hieu luc" in combined:
        return "validity_guard"
    if "low_confidence" in combined or "fallback_safe_router" in combined:
        return "low_confidence"
    if "ambiguous" in combined:
        return "ambiguous"
    if "exception" in combined:
        return "exception"
    if "multi" in combined:
        return "multi_issue"
    if "scenario" in combined or "single_action" in combined or "penalty" in combined:
        return "natural_scenario"
    return "natural_scenario"


def expected_route_family(query_group: str) -> str:
    if query_group in {"exact_guard", "validity_guard"}:
        return "exact_validity"
    if query_group in {"ambiguous", "low_confidence"}:
        return "fallback"
    return "scenario"


def normalize_validity_behavior(case: Mapping[str, Any], query_group: str) -> str:
    raw = str(case.get("expected_validity_behavior") or case.get("expected_status_at_query_time") or "").casefold()
    if raw in {"active", "current", "action_required", "transitional"}:
        return "current"
    if raw in {"expired", "invalid", "inactive", "repealed"}:
        return "expired"
    if raw in {"future", "not_yet_effective"}:
        return "future"
    if query_group == "validity_guard":
        return "current"
    return "not_applicable"


def _issue_level_gold(case: Mapping[str, Any], facts: list[str], citations: list[str], validity_behavior: str) -> list[dict[str, Any]]:
    expected = case.get("expected")
    issue_count = 0
    issue_actions: list[str] = []
    if isinstance(expected, Mapping):
        try:
            issue_count = int(expected.get("issue_count") or expected.get("legal_issues_count") or 0)
        except (TypeError, ValueError):
            issue_count = 0
        issue_actions = _strings(expected.get("issue_actions"))
    if issue_count <= 0 and (facts or citations):
        issue_count = 1
    issues = []
    for index in range(issue_count):
        issues.append(
            {
                "issue_id": f"issue_{index + 1}",
                "required_facts": facts if issue_count == 1 else [],
                "expected_citations": citations if issue_count == 1 else [],
                "validity_behavior": validity_behavior,
                "notes": issue_actions[index] if index < len(issue_actions) else "",
            }
        )
    return issues


def normalize_case(case: Mapping[str, Any], source_path: Path) -> RF10GoldCase:
    raw_id = str(case.get("id") or case.get("case_id") or sha256_file(source_path) or "case").strip()
    query = str(case.get("query") or case.get("question") or "").strip()
    group = normalize_query_group(case)
    facts = _extract_required_facts(case)
    citations = _extract_citations(case)
    articles, clauses, points = _extract_location_parts(citations)
    validity_behavior = normalize_validity_behavior(case, group)
    missing = []
    if not query:
        missing.append("query")
    if not facts:
        missing.append("expected_required_facts")
    if not citations:
        missing.append("expected_citations")
    if not articles:
        missing.append("expected_articles")
    if group in {"multi_issue", "exception", "scenario_validity"} and not facts:
        missing.append("issue_level_required_facts")
    expected_refusal = case.get("answerable") is False or group in {"ambiguous", "low_confidence"}
    case_id = f"{source_slug(source_path)}::{raw_id}"
    return RF10GoldCase(
        case_id=case_id,
        query=query,
        query_group=group,
        expected_route_family=expected_route_family(group),
        expected_required_facts=facts,
        expected_citations=citations,
        expected_articles=articles,
        expected_clauses=clauses,
        expected_points=points,
        expected_validity_behavior=validity_behavior,
        expected_refusal=bool(expected_refusal),
        expected_issues=_issue_level_gold(case, facts, citations, validity_behavior),
        source_gold_path=str(source_path),
        source_case_id=raw_id,
        missing_gold_fields=_unique(missing),
        notes=str(case.get("notes") or ""),
    )


def normalize_sources(paths: Iterable[Path]) -> tuple[list[dict[str, Any]], list[dict[str, Any]], list[dict[str, Any]]]:
    raw_rows: list[dict[str, Any]] = []
    normalized: list[dict[str, Any]] = []
    source_reports: list[dict[str, Any]] = []
    for path in paths:
        source_report = {
            "path": str(path),
            "exists": path.is_file(),
            "sha256": sha256_file(path),
            "case_count": 0,
            "error": None,
        }
        if not path.is_file():
            source_reports.append(source_report)
            continue
        try:
            cases = load_yaml_cases(path)
        except Exception as exc:  # pragma: no cover - surfaced in artifacts
            source_report["error"] = f"{type(exc).__name__}: {exc}"
            source_reports.append(source_report)
            continue
        source_report["case_count"] = len(cases)
        for case in cases:
            raw_rows.append({"source_gold_path": str(path), "case": dict(case)})
            normalized.append(normalize_case(case, path).to_dict())
        source_reports.append(source_report)
    return raw_rows, normalized, source_reports


def summarize_cases(cases: list[Mapping[str, Any]], *, min_final_cases: int = 100) -> dict[str, Any]:
    case_ids = [str(case.get("case_id")) for case in cases]
    duplicate_ids = sorted({case_id for case_id in case_ids if case_ids.count(case_id) > 1})
    group_counts: dict[str, int] = {}
    route_counts: dict[str, int] = {}
    missing_counts: dict[str, int] = {}
    for case in cases:
        group = str(case.get("query_group") or "unknown")
        route = str(case.get("expected_route_family") or "unknown")
        group_counts[group] = group_counts.get(group, 0) + 1
        route_counts[route] = route_counts.get(route, 0) + 1
        for field_name in case.get("missing_gold_fields") or []:
            missing_counts[str(field_name)] = missing_counts.get(str(field_name), 0) + 1
    covered_groups = set(group_counts)
    missing_groups = sorted(FINAL_REQUIRED_GROUPS - covered_groups)
    cases_with_citations = sum(1 for case in cases if case.get("expected_citations"))
    cases_with_required_facts = sum(1 for case in cases if case.get("expected_required_facts"))
    cases_with_issue_gold = sum(1 for case in cases if case.get("expected_issues"))
    final_ready = (
        len(cases) >= min_final_cases
        and not duplicate_ids
        and not missing_groups
        and cases_with_citations >= min_final_cases // 2
        and cases_with_required_facts >= min_final_cases // 2
    )
    return {
        "case_count": len(cases),
        "min_final_cases": min_final_cases,
        "final_benchmark_ready": final_ready,
        "smoke_usable": bool(cases),
        "query_group_counts": dict(sorted(group_counts.items())),
        "route_family_counts": dict(sorted(route_counts.items())),
        "missing_query_groups_for_final": missing_groups,
        "duplicate_case_ids": duplicate_ids,
        "cases_with_expected_citations": cases_with_citations,
        "cases_with_required_facts": cases_with_required_facts,
        "cases_with_issue_level_gold": cases_with_issue_gold,
        "missing_gold_field_counts": dict(sorted(missing_counts.items())),
    }
