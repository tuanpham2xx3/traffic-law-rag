"""Deterministic rule-based Situation Parser."""

from __future__ import annotations

from traffic_corpus.chunking.bm25 import parse_legal_location, strip_vietnamese_accents

from traffic_rag.query_understanding.query_decomposer import (
    decompose_query,
    detect_actions,
    detect_conditions,
    detect_exceptions,
    legal_question_for_issue,
)
from traffic_rag.query_understanding.scenario_schema import (
    CONFIDENCE_HIGH,
    CONFIDENCE_LOW,
    CONFIDENCE_MEDIUM,
    QUERY_EXACT_CITATION,
    QUERY_NATURAL_SCENARIO,
    QUERY_VALIDITY,
    ScenarioParseResult,
)
from traffic_rag.query_understanding.traffic_ontology import legal_terms_for_query, lookup_ontology, vehicle_types_for_query


VALIDITY_TERMS = (
    "hieu luc",
    "het hieu luc",
    "ap dung tu",
    "bai bo",
    "thay the",
    "con hieu luc",
    "truoc 2025",
    "sau 2025",
)


def _validity_intent(query: str) -> bool:
    folded = strip_vietnamese_accents(query)
    return any(term in folded for term in VALIDITY_TERMS)


def _time_context(query: str) -> tuple[str, ...]:
    folded = strip_vietnamese_accents(query)
    contexts: list[str] = []
    if "truoc 2025" in folded:
        contexts.append("trước năm 2025")
    if "sau 2025" in folded:
        contexts.append("sau năm 2025")
    if "hien nay" in folded or "bay gio" in folded:
        contexts.append("hiện nay")
    return tuple(contexts)


def _issue_requires_vehicle(issue: object) -> bool:
    action = strip_vietnamese_accents(str(getattr(issue, "action", "") or ""))
    if "nguoi di bo" in action or "trach nhiem thi hanh" in action:
        return False
    return True


def parse_situation(query: str, *, query_date: str | None = None, decompose: bool = True) -> ScenarioParseResult:
    original_query = str(query or "")
    location = parse_legal_location(original_query)
    ontology_matches = lookup_ontology(original_query)
    vehicle_type = vehicle_types_for_query(original_query)
    # Keep RF15 intake tolerant of common natural-language vehicle aliases.
    # Older ontology bundles may not contain the bare ``xe máy`` surface form;
    # do not turn an explicit vehicle mention into a missing-slot clarification.
    if not vehicle_type:
        folded_vehicle = strip_vietnamese_accents(original_query)
        if any(term in folded_vehicle for term in ("xe may", "mo to", "moto")):
            vehicle_type = ("xe mô tô", "xe gắn máy")
        elif any(term in folded_vehicle for term in ("o to", "oto", "xe hoi", "xe con")):
            vehicle_type = ("xe ô tô",)
    normalized_terms = legal_terms_for_query(original_query)
    conditions = detect_conditions(original_query)
    exceptions = detect_exceptions(original_query)
    actions = detect_actions(original_query)

    if location.get("detected") and (
        bool(location.get("ambiguous")) or bool(location.get("validity_query")) or int(location.get("level") or 0) >= 2
    ):
        return ScenarioParseResult(
            query_type=QUERY_EXACT_CITATION,
            query_date=query_date,
            vehicle_type=vehicle_type,
            actions=actions,
            conditions=conditions,
            exceptions=exceptions,
            normalized_terms=ontology_matches,
            confidence=CONFIDENCE_LOW if location.get("ambiguous") else CONFIDENCE_HIGH,
            needs_clarification=bool(location.get("ambiguous")),
            parser_warnings=("legal_citation_detected_bypass", str(location.get("reason") or "")),
        )

    # RF15 calls this parse-only phase before any decomposition/retrieval work.
    # Keep the existing full parser as the backwards-compatible default.
    if not decompose:
        return ScenarioParseResult(
            query_type=QUERY_VALIDITY if _validity_intent(original_query) else QUERY_NATURAL_SCENARIO,
            query_date=query_date,
            vehicle_type=vehicle_type,
            actions=actions,
            conditions=conditions,
            exceptions=exceptions,
            time_context=_time_context(original_query),
            normalized_terms=ontology_matches,
            confidence=CONFIDENCE_HIGH if actions else CONFIDENCE_LOW,
            needs_clarification=False,
        )

    issues = decompose_query(original_query, vehicle_type=vehicle_type, normalized_terms=normalized_terms)
    legal_issues = tuple(legal_question_for_issue(issue) for issue in issues)
    retrieval_queries = tuple(issue.retrieval_query for issue in issues)
    missing_fields: list[str] = []
    warnings: list[str] = []

    priority_definition = "uu tien" in strip_vietnamese_accents(original_query) and any(
        term in strip_vietnamese_accents(original_query) for term in ("gom", "loai nao", "bao gom")
    )
    if not vehicle_type and not priority_definition and issues and any(_issue_requires_vehicle(issue) and not issue.vehicle_type for issue in issues):
        missing_fields.append("vehicle_type")
    if not issues:
        missing_fields.append("actions")

    for match in ontology_matches:
        resolved_wrong_way = (
            match.ambiguous
            and match.surface in {"đi ngược chiều", "di nguoc chieu"}
            and bool(vehicle_type)
            and any("đi ngược chiều" in issue.action for issue in issues)
        )
        if match.ambiguous and not resolved_wrong_way:
            warnings.append(f"ambiguous_ontology:{match.surface}")

    query_type = QUERY_VALIDITY if _validity_intent(original_query) and not issues else QUERY_NATURAL_SCENARIO
    needs_clarification = bool(missing_fields or warnings)
    if warnings:
        confidence = CONFIDENCE_LOW
    elif missing_fields:
        confidence = CONFIDENCE_LOW
    elif len(issues) > 1:
        confidence = CONFIDENCE_MEDIUM
    else:
        confidence = CONFIDENCE_HIGH

    return ScenarioParseResult(
        query_type=query_type,
        query_date=query_date,
        vehicle_type=vehicle_type,
        actor=tuple(dict.fromkeys(actor for issue in issues for actor in issue.actor)),
        actions=tuple(dict.fromkeys(actions)),
        conditions=conditions,
        exceptions=exceptions,
        time_context=_time_context(original_query),
        legal_issues=legal_issues,
        issues=issues,
        normalized_terms=ontology_matches,
        retrieval_queries=retrieval_queries,
        confidence=confidence,
        needs_clarification=needs_clarification,
        missing_fields=tuple(dict.fromkeys(missing_fields)),
        parser_warnings=tuple(dict.fromkeys(warnings)),
    )
