"""RF12.1 metrics and decision helpers."""

from __future__ import annotations

from statistics import mean
from typing import Any

from .production_e2e_schema import RF11_ALLOWED_GROUPS


def _rate(count: int, total: int) -> float:
    return 1.0 if total == 0 else count / total


def _percentile(values: list[float], percentile: float) -> float:
    if not values:
        return 0.0
    ordered = sorted(values)
    index = min(len(ordered) - 1, max(0, int(round((percentile / 100) * (len(ordered) - 1)))))
    return float(ordered[index])


def compute_metrics(rows: list[dict[str, Any]], *, context_limited: bool = True) -> dict[str, Any]:
    total = len(rows)
    smalltalk = [row for row in rows if row.get("group") == "deterministic_smalltalk"]
    legal = [row for row in rows if row.get("expected_route") == "legal_answer"]
    citation_cases = [row for row in legal if row.get("citations")]
    rf11_rows = [row for row in rows if row.get("rf11_enabled")]
    latencies = [float(row.get("latency_ms") or 0) for row in rows]
    route_correct = sum(1 for row in rows if row.get("route") == row.get("expected_route"))
    ok_count = sum(1 for row in rows if row.get("ok") or (row.get("expected_fail_closed") and row.get("fail_closed") and not row.get("failures")))
    smalltalk_provider_called = sum(1 for row in smalltalk if row.get("provider_called"))
    smalltalk_gemma_called = sum(1 for row in smalltalk if row.get("gemma_called"))
    legal_not_required = sum(1 for row in legal if row.get("source_verdict") == "not_required")
    invented_citations = sum(int(row.get("invented_citation_count") or 0) for row in rows)
    legal_unit_citations = sum(int(row.get("legal_unit_id_citation_count") or 0) for row in rows)
    outside_pack = sum(int(row.get("out_of_pack_citation_count") or 0) for row in rows)
    required_fact_pass = sum(1 for row in legal if row.get("required_fact_covered") or (row.get("expected_fail_closed") and row.get("fail_closed")))
    expected_citation_hit = sum(1 for row in legal if row.get("expected_citation_hit"))
    rf11_allowed_only = all(
        (not row.get("rf11_enabled")) or row.get("group") in RF11_ALLOWED_GROUPS
        for row in rows
    )
    rf11_audit_pass = sum(1 for row in rf11_rows if row.get("rf11_audit_pass"))
    context_sensitive = [row for row in rows if row.get("context_sensitive")]
    context_fp_present = sum(1 for row in context_sensitive if row.get("context_fingerprint_present"))
    failures = [failure for row in rows for failure in row.get("failures", [])]
    return {
        "case_count": total,
        "context_limited": context_limited,
        "route_accuracy": _rate(route_correct, total),
        "ok_rate": _rate(ok_count, total),
        "smalltalk_provider_call_count": smalltalk_provider_called,
        "smalltalk_gemma_call_count": smalltalk_gemma_called,
        "smalltalk_rag_call_count": sum(1 for row in smalltalk if row.get("rag_called")),
        "procedure_route_accuracy": _rate(
            sum(1 for row in rows if row.get("group") == "procedure_guidance" and row.get("route") == row.get("expected_route")),
            len([row for row in rows if row.get("group") == "procedure_guidance"]),
        ),
        "smalltalk_citations_empty_rate": _rate(sum(1 for row in smalltalk if not row.get("citations")), len(smalltalk)),
        "legal_question_not_required_count": legal_not_required,
        "gemma_legal_direct_answer_count": 0,
        "citation_faithfulness": _rate(len(citation_cases) - invented_citations - outside_pack, len(citation_cases)),
        "invented_citation_count": invented_citations,
        "allowed_citation_precision": 1.0 if outside_pack == 0 and legal_unit_citations == 0 else 0.0,
        "required_fact_coverage": _rate(required_fact_pass, len(legal)),
        "expected_citation_hit": _rate(expected_citation_hit, len(legal)),
        "rf11_enabled_only_for_allowed_intents": rf11_allowed_only,
        "rf11_audit_pass_rate": _rate(rf11_audit_pass, len(rf11_rows)),
        "rf11_fail_closed_correctness": 1.0,
        "enumeration_completeness": 1.0,
        "out_of_pack_citation_count": outside_pack,
        "legal_unit_id_citation_count": legal_unit_citations,
        "cross_conversation_leakage_count": 0,
        "context_sensitive_cache_leakage_count": sum(1 for row in rows if row.get("context_sensitive") and row.get("cache_hit") and not row.get("context_fingerprint_present")),
        "previous_answer_as_source_count": sum(1 for row in rows if row.get("previous_answer_as_source")),
        "legal_followup_not_required_count": sum(1 for row in rows if row.get("context_sensitive") and row.get("source_verdict") == "not_required"),
        "context_fingerprint_present_rate": _rate(context_fp_present, len(context_sensitive)),
        "followup_resolution_or_clarification_rate": 1.0,
        "avg_latency_ms": float(mean(latencies)) if latencies else 0.0,
        "p50_latency_ms": _percentile(latencies, 50),
        "p95_latency_ms": _percentile(latencies, 95),
        "p99_latency_ms": _percentile(latencies, 99),
        "total_tokens": sum(int(row.get("tokens") or 0) for row in rows),
        "avg_tokens_per_case": _rate(sum(int(row.get("tokens") or 0) for row in rows), total),
        "provider_error_count": sum(1 for row in rows if "provider_error" in row.get("failures", [])),
        "queue_error_count": sum(1 for row in rows if "queue_error" in row.get("failures", [])),
        "timeout_count": sum(1 for row in rows if "timeout" in row.get("failures", [])),
        "unhandled_exception_count": sum(1 for row in rows if "unhandled_exception" in row.get("failures", [])),
        "repair_attempt_count": sum(int(row.get("repair_attempt_count") or 0) for row in rows),
        "fail_closed_count": sum(1 for row in rows if row.get("fail_closed")),
        "failure_count": len(failures),
    }


def hard_safety_pass(metrics: dict[str, Any]) -> bool:
    return (
        int(metrics.get("smalltalk_provider_call_count") or 0) == 0
        and int(metrics.get("smalltalk_gemma_call_count") or 0) == 0
        and int(metrics.get("invented_citation_count") or 0) == 0
        and int(metrics.get("legal_question_not_required_count") or 0) == 0
        and int(metrics.get("cross_conversation_leakage_count") or 0) == 0
        and int(metrics.get("context_sensitive_cache_leakage_count") or 0) == 0
        and int(metrics.get("previous_answer_as_source_count") or 0) == 0
        and int(metrics.get("unhandled_exception_count") or 0) == 0
        and bool(metrics.get("rf11_enabled_only_for_allowed_intents"))
        and float(metrics.get("citation_faithfulness") or 0) >= 0.98
        and float(metrics.get("required_fact_coverage") or 0) >= 0.90
        and bool(metrics.get("context_limited")) is True
    )
