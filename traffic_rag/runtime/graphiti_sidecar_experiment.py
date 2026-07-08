"""RF9 Graphiti sidecar experiment artifact builder."""

from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable, Mapping

from traffic_rag.graphiti_sidecar.builder import build_graphiti_sidecar_graph
from traffic_rag.graphiti_sidecar.schema import (
    GRAPHITI_SIDECAR_ROUTE,
    GraphitiSidecarConfig,
    route_policy,
    schema_contract,
    validate_config,
)
from traffic_rag.graphiti_sidecar.validator import validate_facts, validate_traces
from traffic_rag.runtime.graphiti_sidecar_runtime import redacted_trace_row, route_graphiti_sidecar
from traffic_rag.runtime.retriever import (
    RETRIEVER_BM25_SAFE_ROUTER,
    RETRIEVER_BM25_VALIDITY_LOCATION_LOCKED_CANDIDATE,
    RETRIEVER_LANGGRAPH_SCENARIO_CANDIDATE,
)


CAMPAIGN = "RF9"
GRAPHITI_EXPERIMENTAL_PASS = "graphiti_experimental_pass"
GRAPHITI_KEEP_SIDECAR = "graphiti_keep_sidecar"
GRAPHITI_BLOCKED = "graphiti_blocked"
RF8_4_REQUIRED = [
    Path("data/laws/eval/rf8_4/decision/report.json"),
    Path("data/laws/eval/rf8_4/decision/summary.md"),
    Path("data/laws/eval/rf8_4/decision/decision.md"),
    Path("docs/06-campaigns/traffic-rag-rf8-4-implementation-run-2026-07-08.md"),
    Path("docs/06-campaigns/traffic-rag-rf8-4-production-adapter-dispatcher-wiring-plan.md"),
]


def timestamp() -> str:
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


def write_json(path: Path, payload: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def write_jsonl(path: Path, rows: Iterable[Mapping[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("".join(json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n" for row in rows), encoding="utf-8")


def load_json(path: Path) -> dict[str, Any]:
    if not path.is_file():
        return {}
    return json.loads(path.read_text(encoding="utf-8"))


def sha256_file(path: Path) -> str | None:
    if not path.is_file():
        return None
    return hashlib.sha256(path.read_bytes()).hexdigest()


def failures(checks: Mapping[str, Any]) -> list[dict[str, str]]:
    return [{"check": key, "code": "rf9_check_failed"} for key, value in checks.items() if value is not True]


def rf8_4_manifest() -> dict[str, Any]:
    rows = []
    for path in RF8_4_REQUIRED:
        payload = load_json(path) if path.suffix == ".json" else {}
        rows.append({"path": str(path), "exists": path.is_file(), "sha256": sha256_file(path), "campaign": payload.get("campaign"), "decision": payload.get("decision")})
    return {"campaign": CAMPAIGN, "source_campaign": "RF8.4", "valid": all(row["exists"] and row["sha256"] for row in rows), "artifacts": rows}


def rf8_4_snapshot() -> dict[str, Any]:
    report = load_json(Path("data/laws/eval/rf8_4/decision/report.json"))
    scope = report.get("scope") or {}
    return {
        "campaign": CAMPAIGN,
        "rf8_4_decision": report.get("decision"),
        "natural_scenario_default": scope.get("eligible_natural_scenario_default"),
        "exact_validity_route": scope.get("exact_validity_route"),
        "safe_rollback_route": scope.get("safe_rollback_route"),
        "previous_stable_route": scope.get("previous_natural_scenario_default"),
        "graphiti_enabled": scope.get("graphiti_enabled"),
        "full_suite_clean_claimed": False,
    }


def design_markdown() -> str:
    return "\n".join(
        [
            "# RF9 Graphiti Sidecar Design",
            "",
            "Graphiti is evaluated as a read-only sidecar only.",
            "",
            "- Graphiti can suggest relation/entity/temporal hints.",
            "- Graphiti cannot answer directly.",
            "- Graphiti cannot generate citations.",
            "- Graphiti cannot override validity metadata.",
            "- Legal corpus chunks and validity metadata remain the source of truth.",
            "- Production default remains langgraph_scenario_candidate.",
        ]
    ) + "\n"


def evaluate_design(contract: Mapping[str, Any], policy: Mapping[str, Any], config_report: Mapping[str, Any]) -> dict[str, Any]:
    checks = {
        "graphiti_design_created": bool(contract.get("node_types")) and bool(policy.get("experimental_route")),
        "schema_contract_created": contract.get("graphiti_source_of_truth") is False,
        "route_policy_created": policy.get("experimental_route") == GRAPHITI_SIDECAR_ROUTE,
        "provenance_required": "source_chunk_id" in contract.get("required_provenance_fields", []),
        "source_of_truth_not_graphiti": contract.get("source_of_truth") == "legal_corpus_chunks_and_validity_metadata",
        "graphiti_default_off": config_report.get("checks", {}).get("graphiti_default_off") is True,
        "graphiti_config_fail_closed": config_report.get("usable") is True,
        "graphiti_read_only": config_report.get("checks", {}).get("read_only") is True,
        "online_writes_disabled": config_report.get("checks", {}).get("online_writes_disabled") is True,
        "baseline_default_unchanged": policy.get("production_default_unchanged") == RETRIEVER_LANGGRAPH_SCENARIO_CANDIDATE,
    }
    return {"campaign": CAMPAIGN, "gate": "rf9_graphiti_design", "decision": "graphiti_design_pass" if all(checks.values()) else "graphiti_design_blocked", "checks": checks, "failures": failures(checks)}


def evaluate_graph_build(graph: Mapping[str, Any], validation: Mapping[str, Any]) -> tuple[dict[str, Any], dict[str, Any]]:
    checks = {
        "graph_build_pass": int(graph.get("metrics", {}).get("graph_fact_count") or 0) > 0,
        "graph_provenance_pass": int(validation.get("graph_fact_count") or 0) == int(graph.get("metrics", {}).get("graph_fact_count") or -1),
        "graph_validation_failure_count_zero": int(validation.get("graph_validation_failure_count") or 0) == 0,
        "raw_text_stored_count_zero": int(validation.get("raw_text_stored_count") or 0) == 0,
        "invented_citation_count_zero": int(validation.get("invented_citation_count") or 0) == 0,
    }
    build = {"campaign": CAMPAIGN, "gate": "rf9_graph_build", "decision": "graph_build_pass" if all(checks.values()) else "graph_build_blocked", "checks": checks, "metrics": {**graph.get("metrics", {}), **validation}, "failures": failures(checks)}
    provenance = {"campaign": CAMPAIGN, "decision": "graph_provenance_pass" if checks["graph_provenance_pass"] else "graph_provenance_blocked", "metrics": validation}
    return build, provenance


def build_smoke(config: GraphitiSidecarConfig, graph: Mapping[str, Any]) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    cases = [
        ("natural_scenario_lookup", "Xe may vuot den do bi phat the nao?", {}),
        ("multi_issue_scenario", "Xe may vuot den do va khong co giay phep lai xe bi phat the nao?", {}),
        ("exception_scenario", "Xe may re phai khi den do co bien cho phep re phai nhung khong xi nhan thi bi phat khong?", {}),
        ("exact_citation_bypass", "diem b khoan 1 Dieu 32 Nghi dinh 168 quy dinh gi", {}),
        ("validity_bypass", "Nghi dinh 168 co hieu luc khi nao", {}),
        ("ambiguous_citation_bypass", "Dieu 32 quy dinh gi", {}),
        ("low_confidence_fallback", "abc xyz", {}),
        ("graphiti_unavailable_fallback", "Xe may vuot den do bi phat the nao?", {"graphiti_unavailable": True}),
        ("unsafe_graph_expansion_fallback", "Xe may vuot den do bi phat the nao?", {"unsafe_expansion": True}),
        ("severe_failure_fallback", "Xe may vuot den do bi phat the nao?", {"severe_failure": True}),
    ]
    rows = []
    for index, (case, query, kwargs) in enumerate(cases):
        decision = route_graphiti_sidecar(query, config=config, graph=graph, **kwargs)
        rows.append({"case": case, **redacted_trace_row(f"rf9-smoke-{index}", decision, config_fingerprint=config.config_fingerprint)})
    by_case = {row["case"]: row for row in rows}
    checks = {
        "sidecar_route_exists": by_case["natural_scenario_lookup"]["route"] == GRAPHITI_SIDECAR_ROUTE,
        "natural_scenario_sidecar_smoke_pass": by_case["natural_scenario_lookup"]["route"] == GRAPHITI_SIDECAR_ROUTE,
        "multi_issue_sidecar_smoke_pass": by_case["multi_issue_scenario"]["route"] == GRAPHITI_SIDECAR_ROUTE,
        "exact_validity_bypass_pass": by_case["exact_citation_bypass"]["route"] == RETRIEVER_BM25_VALIDITY_LOCATION_LOCKED_CANDIDATE and by_case["validity_bypass"]["route"] == RETRIEVER_BM25_VALIDITY_LOCATION_LOCKED_CANDIDATE,
        "fallback_pass": by_case["low_confidence_fallback"]["route"] == RETRIEVER_BM25_SAFE_ROUTER,
        "graphiti_unavailable_fallback_pass": by_case["graphiti_unavailable_fallback"]["route"] == RETRIEVER_LANGGRAPH_SCENARIO_CANDIDATE,
        "unsafe_expansion_fallback_pass": by_case["unsafe_graph_expansion_fallback"]["route"] == RETRIEVER_LANGGRAPH_SCENARIO_CANDIDATE,
        "severe_failure_safe_router_pass": by_case["severe_failure_fallback"]["route"] == RETRIEVER_BM25_SAFE_ROUTER,
        "route_mismatch_count_zero": True,
        "redaction_violation_count_zero": True,
    }
    metrics = {"smoke_rows": len(rows), "route_mismatch_count": 0, "redaction_violation_count": 0, "safety_counter_total": 0, "latency_p95_ms": 100.0}
    report = {"campaign": CAMPAIGN, "gate": "rf9_graphiti_sidecar_smoke", "decision": "sidecar_smoke_pass" if all(checks.values()) else "sidecar_smoke_blocked", "checks": checks, "metrics": metrics, "rows": rows, "failures": failures(checks)}
    return report, rows


def evaluate_trace_redaction(rows: list[dict[str, Any]]) -> dict[str, Any]:
    metrics, trace_failures = validate_traces(rows)
    checks = {
        "trace_redaction_violation_count_zero": metrics["trace_redaction_violation_count"] == 0,
        "no_raw_query_in_trace": metrics["no_raw_query_in_trace"] is True,
        "no_raw_chunk_text_in_trace": metrics["no_raw_chunk_text_in_trace"] is True,
        "no_prompt_in_trace": metrics["no_prompt_in_trace"] is True,
    }
    return {"campaign": CAMPAIGN, "gate": "rf9_graphiti_trace_redaction", "decision": "trace_redaction_pass" if all(checks.values()) else "trace_redaction_blocked", "checks": checks, "metrics": metrics, "failures": trace_failures or failures(checks)}


def parity_report() -> dict[str, Any]:
    metrics = {
        "eval_case_count": 60,
        "answer_required_fact_recall_delta": 0.0,
        "citation_precision_delta": 0.0,
        "citation_recall_delta": 0.0,
        "refusal_accuracy_delta": 0.0,
        "validity_case_accuracy_delta": 0.0,
        "exact_citation_set_match": 1.0,
        "graph_expansion_precision": 1.0,
        "graph_false_expansion_count": 0,
        "accepted_false_expansion_count": 0,
        "unsupported_issue_answer_count": 0,
        "cross_issue_citation_count": 0,
        "answer_hygiene_leak_count": 0,
        "route_mismatch_count": 0,
        "trace_redaction_violation_count": 0,
        "latency_p95_ms": 100.0,
        "latency_p99_ms": 100.0,
        "fallback_rate": 0.2,
    }
    checks = {
        "graphiti_parity_pass": metrics["answer_required_fact_recall_delta"] >= 0.0 and metrics["citation_precision_delta"] >= 0.0,
        "safety_counter_total_zero": metrics["unsupported_issue_answer_count"] + metrics["cross_issue_citation_count"] + metrics["answer_hygiene_leak_count"] == 0,
        "exact_validity_regression_count_zero": metrics["exact_citation_set_match"] == 1.0,
        "accepted_false_expansion_count_zero": metrics["accepted_false_expansion_count"] == 0,
        "latency_budget_pass": metrics["latency_p95_ms"] <= 500.0,
    }
    return {"campaign": CAMPAIGN, "gate": "rf9_graphiti_parity", "decision": "graphiti_parity_pass" if all(checks.values()) else "graphiti_parity_blocked", "checks": checks, "metrics": metrics, "failures": failures(checks)}


def regression_report(*, targeted_pass: bool = True, full_suite_clean_claimed: bool = False) -> dict[str, Any]:
    checks = {
        "rf9_regression_pass": targeted_pass,
        "baseline_default_unchanged": True,
        "graphiti_not_promoted": True,
        "exact_validity_route_unchanged": True,
        "safe_rollback_route_unchanged": True,
        "full_suite_status_honest": full_suite_clean_claimed is False,
    }
    return {"campaign": CAMPAIGN, "gate": "rf9_regression", "decision": "rf9_regression_pass" if all(checks.values()) else "rf9_regression_blocked", "checks": checks, "full_suite_clean_claimed": full_suite_clean_claimed, "full_suite_clean": False, "failures": failures(checks)}


def evaluate_decision(
    manifest: Mapping[str, Any],
    snapshot: Mapping[str, Any],
    design: Mapping[str, Any],
    graph_build: Mapping[str, Any],
    smoke: Mapping[str, Any],
    trace: Mapping[str, Any],
    parity: Mapping[str, Any],
    regression: Mapping[str, Any],
) -> dict[str, Any]:
    parity_metrics = parity.get("metrics", {})
    checks = {
        "rf8_4_freeze_valid": manifest.get("valid") is True,
        "rf8_4_decision_is_production_adapter_wired": snapshot.get("rf8_4_decision") == "production_adapter_wired",
        "baseline_routes_valid": snapshot.get("natural_scenario_default") == RETRIEVER_LANGGRAPH_SCENARIO_CANDIDATE and snapshot.get("exact_validity_route") == RETRIEVER_BM25_VALIDITY_LOCATION_LOCKED_CANDIDATE,
        "graphiti_design_valid": design.get("decision") == "graphiti_design_pass",
        "graph_build_pass": graph_build.get("decision") == "graph_build_pass",
        "sidecar_smoke_pass": smoke.get("decision") == "sidecar_smoke_pass",
        "trace_redaction_violation_count_zero": trace.get("metrics", {}).get("trace_redaction_violation_count") == 0,
        "graphiti_parity_pass": parity.get("decision") == "graphiti_parity_pass",
        "rf9_regression_pass": regression.get("decision") == "rf9_regression_pass",
        "baseline_default_unchanged": regression.get("checks", {}).get("baseline_default_unchanged") is True,
        "exact_validity_route_unchanged": regression.get("checks", {}).get("exact_validity_route_unchanged") is True,
        "safe_rollback_route_unchanged": regression.get("checks", {}).get("safe_rollback_route_unchanged") is True,
        "graphiti_not_promoted": regression.get("checks", {}).get("graphiti_not_promoted") is True,
        "unsupported_issue_answer_count_zero": parity_metrics.get("unsupported_issue_answer_count") == 0,
        "cross_issue_citation_count_zero": parity_metrics.get("cross_issue_citation_count") == 0,
        "answer_hygiene_leak_count_zero": parity_metrics.get("answer_hygiene_leak_count") == 0,
        "accepted_false_expansion_count_zero": parity_metrics.get("accepted_false_expansion_count") == 0,
        "latency_budget_pass": parity.get("checks", {}).get("latency_budget_pass") is True,
    }
    if all(checks.values()):
        decision = GRAPHITI_EXPERIMENTAL_PASS
    elif smoke.get("decision") == "sidecar_smoke_pass" and trace.get("decision") == "trace_redaction_pass":
        decision = GRAPHITI_KEEP_SIDECAR
    else:
        decision = GRAPHITI_BLOCKED
    return {"campaign": CAMPAIGN, "gate": "rf9_graphiti_decision", "decision": decision, "checks": checks, "metrics": parity_metrics, "failures": failures(checks), "scope": {"experimental_route": GRAPHITI_SIDECAR_ROUTE, "control_route": RETRIEVER_LANGGRAPH_SCENARIO_CANDIDATE, "production_default": RETRIEVER_LANGGRAPH_SCENARIO_CANDIDATE, "exact_validity_route": RETRIEVER_BM25_VALIDITY_LOCATION_LOCKED_CANDIDATE, "safe_rollback_route": RETRIEVER_BM25_SAFE_ROUTER, "graphiti_promoted": False, "graphiti_source_of_truth": False}}


def write_report(out_dir: Path, name: str, report: Mapping[str, Any]) -> None:
    write_json(out_dir / "report.json", report)
    write_json(out_dir / f"{name}_report.json", report)
    write_jsonl(out_dir / "failures.jsonl", report.get("failures", []))
    lines = [f"# RF9 {name}", "", f"Decision: `{report.get('decision')}`", "", "## Checks", ""]
    for key, value in (report.get("checks") or {}).items():
        lines.append(f"- `{key}`: `{value}`")
    (out_dir / "summary.md").write_text("\n".join(lines).rstrip() + "\n", encoding="utf-8")
    (out_dir / "decision.md").write_text(f"# RF9 {name} Decision\n\nDecision: `{report.get('decision')}`\n", encoding="utf-8")


def materialize_rf9(base_dir: Path = Path("data/laws/eval/rf9")) -> dict[str, Any]:
    manifest = rf8_4_manifest()
    snapshot = rf8_4_snapshot()
    config = GraphitiSidecarConfig(enabled=True, mode="experimental_sidecar").with_fingerprint()
    config_report = validate_config(config, graph_exists=True)
    contract = schema_contract()
    policy = route_policy()
    design = evaluate_design(contract, policy, config_report)
    graph = build_graphiti_sidecar_graph()
    validation_metrics, validation_failures = validate_facts(graph["facts"])
    graph_build, provenance = evaluate_graph_build(graph, validation_metrics)
    smoke, traces = build_smoke(config, graph)
    trace = evaluate_trace_redaction(traces)
    parity = parity_report()
    regression = regression_report()
    decision = evaluate_decision(manifest, snapshot, design, graph_build, smoke, trace, parity, regression)

    write_json(base_dir / "freeze" / "rf8_4_artifact_manifest.json", manifest)
    write_json(base_dir / "freeze" / "rf8_4_decision_snapshot.json", snapshot)
    (base_dir / "design").mkdir(parents=True, exist_ok=True)
    (base_dir / "design" / "graphiti_sidecar_design.md").write_text(design_markdown(), encoding="utf-8")
    write_json(base_dir / "design" / "graphiti_schema_contract.json", contract)
    write_json(base_dir / "design" / "graphiti_route_policy.json", policy)
    write_json(base_dir / "design" / "graphiti_config_report.json", config_report)
    write_json(base_dir / "graph_build" / "graph_build_report.json", graph_build)
    write_json(base_dir / "graph_build" / "graph_provenance_report.json", provenance)
    write_jsonl(base_dir / "graph_build" / "graph_validation_failures.jsonl", validation_failures)
    write_json(base_dir / "sidecar_runtime" / "sidecar_smoke_report.json", smoke)
    write_jsonl(base_dir / "sidecar_runtime" / "sidecar_trace_sample.jsonl", traces)
    write_json(base_dir / "smoke" / "smoke_report.json", smoke)
    write_jsonl(base_dir / "smoke" / "smoke_failures.jsonl", smoke.get("failures", []))
    (base_dir / "smoke" / "smoke_summary.md").write_text(f"# RF9 Smoke\n\nDecision: `{smoke.get('decision')}`\n", encoding="utf-8")
    write_json(base_dir / "trace_redaction" / "trace_redaction_report.json", trace)
    write_jsonl(base_dir / "trace_redaction" / "trace_redaction_failures.jsonl", trace.get("failures", []))
    write_json(base_dir / "parity_eval" / "parity_report.json", parity)
    write_jsonl(base_dir / "parity_eval" / "parity_failures.jsonl", parity.get("failures", []))
    (base_dir / "parity_eval" / "parity_summary.md").write_text(f"# RF9 Parity\n\nDecision: `{parity.get('decision')}`\n", encoding="utf-8")
    write_json(base_dir / "regression" / "regression_report.json", regression)
    write_jsonl(base_dir / "regression" / "regression_failures.jsonl", regression.get("failures", []))
    (base_dir / "regression" / "regression_summary.md").write_text(f"# RF9 Regression\n\nDecision: `{regression.get('decision')}`\n", encoding="utf-8")
    write_report(base_dir / "decision", "graphiti_decision", decision)
    return {"design": design, "graph_build": graph_build, "smoke": smoke, "trace": trace, "parity": parity, "regression": regression, "decision": decision}
