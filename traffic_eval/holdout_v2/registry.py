"""Deterministic contamination registry for sealed holdout v2."""

from __future__ import annotations

import json
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from traffic_eval.gold_v2.core import normalize_text


REGISTRY_SCHEMA_VERSION = "holdout-v2-contamination-registry-v1"
REGISTRY_LIST_FIELDS = (
    "normalized_questions",
    "citation_ids",
    "source_groups",
    "profile_targets",
    "observed_case_ids",
)

@dataclass(frozen=True)
class ContaminationRegistry:
    normalized_questions: frozenset[str]
    citation_ids: frozenset[str]
    source_groups: frozenset[str]
    profile_targets: frozenset[str]
    observed_case_ids: frozenset[str]


def _string_set(value: Any) -> set[str]:
    """Convert a scalar or iterable field to non-empty string IDs."""
    if value is None:
        return set()
    if isinstance(value, str):
        values = (value,)
    else:
        try:
            values = iter(value)
        except TypeError:
            values = (value,)
    return {str(item) for item in values if item is not None and str(item)}


def _case_citations(case: Mapping[str, Any]) -> set[str]:
    citations = set()
    for field in ("expected_citations", "relevant_chunk_ids"):
        citations.update(_string_set(case.get(field)))
    for field in ("required_facts", "answer_units"):
        items = case.get(field) or ()
        if isinstance(items, Mapping):
            items = (items,)
        elif isinstance(items, (str, bytes)):
            items = ()
        for item in items:
            if isinstance(item, Mapping):
                citations.update(_string_set(item.get("supported_by")))
    return citations


def _iter_cases(datasets: Sequence[Mapping[str, Any]]):
    for dataset in datasets:
        cases = dataset.get("cases")
        if isinstance(cases, Sequence) and not isinstance(cases, (str, bytes)):
            for case in cases:
                if isinstance(case, Mapping):
                    yield case
        else:
            yield dataset


def _primary_chunk_ids(value: Any):
    """Yield primary IDs from generated cases and nested run artifacts."""
    if isinstance(value, Mapping):
        if value.get("primary_chunk_id") is not None:
            yield from _string_set(value.get("primary_chunk_id"))
        provenance = value.get("source_provenance")
        if isinstance(provenance, Mapping):
            yield from _string_set(provenance.get("primary_chunk_id"))
        for child in value.values():
            yield from _primary_chunk_ids(child)
    elif isinstance(value, Sequence) and not isinstance(value, (str, bytes)):
        for child in value:
            yield from _primary_chunk_ids(child)


def _chunk_lookup(chunks_by_id: Mapping[str, Mapping[str, Any]]) -> dict[str, Mapping[str, Any]]:
    return {str(chunk_id): chunk for chunk_id, chunk in chunks_by_id.items()}


def source_group(chunk: Mapping[str, Any]) -> str:
    """Return the document/article/clause source group for a corpus chunk."""
    article_path = chunk.get("article_path")
    if not isinstance(article_path, Mapping):
        article_path = {}

    def value(name: str) -> str:
        raw = article_path.get(name, chunk.get(name, ""))
        return "" if raw is None else str(raw)

    doc_id = chunk.get("doc_id", "")
    doc_id = "" if doc_id is None else str(doc_id)
    return "|".join((doc_id, value("article"), value("clause")))


def token_jaccard(left: str, right: str) -> float:
    left_tokens = set(normalize_text(str(left)).split())
    right_tokens = set(normalize_text(str(right)).split())
    union = left_tokens | right_tokens
    return len(left_tokens & right_tokens) / len(union) if left_tokens and right_tokens else 0.0


def build_registry(
    *,
    datasets: Sequence[Mapping[str, Any]],
    chunks_by_id: Mapping[str, Mapping[str, Any]],
    profile_targets: set[str],
) -> ContaminationRegistry:
    """Collect all contamination signals observed in the supplied datasets."""
    normalized_questions: set[str] = set()
    citation_ids: set[str] = set()
    observed_case_ids: set[str] = set()
    for case in _iter_cases(datasets):
        case_id = str(case.get("id") or "")
        if case_id:
            observed_case_ids.add(case_id)
        question = normalize_text(str(case.get("question") or ""))
        if question:
            normalized_questions.add(question)
        citation_ids.update(_case_citations(case))
    citation_ids.update(_primary_chunk_ids(datasets))

    chunks = _chunk_lookup(chunks_by_id)
    source_groups = {
        source_group(chunks[citation_id])
        for citation_id in citation_ids
        if citation_id in chunks
    }
    return ContaminationRegistry(
        normalized_questions=frozenset(normalized_questions),
        citation_ids=frozenset(citation_ids),
        source_groups=frozenset(source_groups),
        profile_targets=frozenset(_string_set(profile_targets)),
        observed_case_ids=frozenset(observed_case_ids),
    )


def case_overlap_reasons(
    case: Mapping[str, Any],
    registry: ContaminationRegistry,
    chunks_by_id: Mapping[str, Mapping[str, Any]],
    threshold: float = 0.82,
) -> list[str]:
    """Return stable reason codes for candidate overlap with the registry."""
    reasons: set[str] = set()
    case_id = str(case.get("id") or "")
    question = normalize_text(str(case.get("question") or ""))
    if case_id and case_id in registry.observed_case_ids:
        reasons.add("observed_case_id")
    if question and question in registry.normalized_questions:
        reasons.add("exact_question")
    if question and "exact_question" not in reasons:
        if any(token_jaccard(question, observed) >= threshold for observed in registry.normalized_questions):
            reasons.add("near_duplicate_question")

    citations = _case_citations(case)
    if citations & registry.citation_ids:
        reasons.add("citation_chunk_overlap")
    corpus_chunks = _chunk_lookup(chunks_by_id)
    missing = citations - corpus_chunks.keys()
    if missing:
        reasons.add("citation_missing_from_corpus")
    if citations & registry.profile_targets:
        reasons.add("evidence_profile_target_overlap")
    candidate_groups = {
        source_group(corpus_chunks[citation_id])
        for citation_id in citations
        if citation_id in corpus_chunks
    }
    if candidate_groups & registry.source_groups:
        reasons.add("source_group_overlap")
    return sorted(reasons)


def write_registry(path: Path, registry: ContaminationRegistry) -> None:
    """Write a stable UTF-8 JSON representation suitable for hashing."""
    payload = {
        "schema_version": REGISTRY_SCHEMA_VERSION,
        "normalized_questions": sorted(registry.normalized_questions),
        "citation_ids": sorted(registry.citation_ids),
        "source_groups": sorted(registry.source_groups),
        "profile_targets": sorted(registry.profile_targets),
        "observed_case_ids": sorted(registry.observed_case_ids),
    }
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
        newline="\n",
    )


def load_registry_exclusions(path: Path) -> tuple[set[str], set[str]]:
    """Read a complete versioned registry and return its exclusion boundary."""
    payload = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(payload, Mapping):
        raise ValueError("exclusions JSON must be an object")
    if payload.get("schema_version") != REGISTRY_SCHEMA_VERSION:
        raise ValueError(f"exclusions JSON has incompatible schema_version: {payload.get('schema_version')!r}")
    missing = [field for field in REGISTRY_LIST_FIELDS if field not in payload]
    if missing:
        raise ValueError(f"exclusions JSON missing required fields: {missing}")
    invalid = [field for field in REGISTRY_LIST_FIELDS if not isinstance(payload[field], list)]
    if invalid:
        raise ValueError(f"exclusions JSON fields must be lists: {invalid}")
    excluded_ids = {str(value) for field in ("citation_ids", "profile_targets") for value in payload[field]}
    excluded_groups = {str(value) for value in payload["source_groups"]}
    return excluded_ids, excluded_groups
