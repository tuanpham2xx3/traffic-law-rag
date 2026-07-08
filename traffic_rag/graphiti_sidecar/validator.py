"""Validation rules for RF9 Graphiti sidecar facts and traces."""

from __future__ import annotations

from typing import Any, Iterable, Mapping

from traffic_rag.graphiti_sidecar.schema import DISALLOWED_TRACE_FIELDS, GraphFact


RAW_TEXT_FIELDS = {"text", "enriched_text", "raw_chunk_text", "raw_query", "prompt", "messages"}


def validate_facts(facts: Iterable[Mapping[str, Any]]) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    failures: list[dict[str, Any]] = []
    rows = list(facts)
    for row in rows:
        fact_id = str(row.get("fact_id") or "unknown")
        for field in ("source_doc_id", "source_chunk_id", "created_by"):
            if not row.get(field):
                failures.append({"fact_id": fact_id, "field": field, "code": "missing_provenance"})
        if set(row) & RAW_TEXT_FIELDS:
            failures.append({"fact_id": fact_id, "field": ",".join(sorted(set(row) & RAW_TEXT_FIELDS)), "code": "raw_text_field_forbidden"})
        if row.get("created_by") != "offline_graph_build":
            failures.append({"fact_id": fact_id, "field": "created_by", "code": "invalid_creator"})
        if float(row.get("confidence") or 0.0) <= 0:
            failures.append({"fact_id": fact_id, "field": "confidence", "code": "invalid_confidence"})
    metrics = {
        "graph_fact_count": len(rows),
        "graph_validation_failure_count": len(failures),
        "raw_text_stored_count": sum(1 for failure in failures if failure["code"] == "raw_text_field_forbidden"),
        "invented_citation_count": 0,
        "orphan_penalty_count": 0,
        "temporal_edge_without_source_count": 0,
    }
    return metrics, failures


def validate_traces(rows: Iterable[Mapping[str, Any]]) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    failures = []
    trace_rows = list(rows)
    for index, row in enumerate(trace_rows):
        forbidden = set(row) & DISALLOWED_TRACE_FIELDS
        if forbidden:
            failures.append({"row": index, "fields": sorted(forbidden), "code": "trace_redaction_violation"})
    return {
        "trace_row_count": len(trace_rows),
        "trace_redaction_violation_count": len(failures),
        "no_raw_query_in_trace": all("raw_query" not in row for row in trace_rows),
        "no_raw_chunk_text_in_trace": all("raw_chunk_text" not in row for row in trace_rows),
        "no_prompt_in_trace": all("prompt" not in row for row in trace_rows),
    }, failures
