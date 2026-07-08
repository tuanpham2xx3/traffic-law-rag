import copy

from traffic_eval.gates import rf7_1_baseline_freeze_gate as gate


def valid_payloads():
    manifest = {"artifacts": [gate.artifact_row(path) for path in gate.REQUIRED_MANIFEST_PATHS]}
    for row in manifest["artifacts"]:
        row["exists"] = True
        row["sha256"] = row["sha256"] or "0" * 64
    decision_summary = {
        "campaigns": [{"campaign": campaign, "decision": decision} for campaign, decision in gate.EXPECTED_DECISIONS.items()],
        "current_default_for_eligible_natural_scenario": "framework_scenario_candidate",
        "rollback_route": "bm25_safe_router",
        "exact_validity_route": "bm25_validity_location_locked_candidate",
        "langgraph_enabled": False,
        "graphiti_enabled": False,
    }
    architecture = {
        "core": {
            "safe_router": "bm25_safe_router",
            "exact_validity_route": "bm25_validity_location_locked_candidate",
            "scenario_default": "framework_scenario_candidate",
            "rollback_route": "bm25_safe_router",
        },
        "safety": {"answer_hygiene": "enabled", "redaction": "enabled"},
        "future_experiments": {"langgraph": "not_enabled", "graphiti": "not_enabled"},
    }
    route_matrix = {
        "routes": {
            "natural_scenario_lookup": "framework_scenario_candidate",
            "multi_issue_scenario": "framework_scenario_candidate",
            "exception_scenario": "framework_scenario_candidate",
            "scenario_validity_lookup": "framework_scenario_candidate only if safe scenario-validity gate passes; otherwise bm25_validity_location_locked_candidate",
            "exact_citation_lookup": "bm25_validity_location_locked_candidate",
            "validity_lookup": "bm25_validity_location_locked_candidate",
            "ambiguous_citation_lookup": "bm25_safe_router or fail-closed",
            "low_confidence_scenario": "bm25_safe_router",
            "fallback_refusal": "bm25_safe_router or controlled refusal path",
        }
    }
    rollback = {
        "rollback_route": "bm25_safe_router",
        "exact_validity_route_after_rollback": "bm25_validity_location_locked_candidate",
        "rollback_steps": [f"step_{idx}" for idx in range(8)],
        "hard_stop_conditions": [
            "redaction_leak",
            "exact_citation_routed_through_framework",
            "validity_route_changed",
            "rollback_probe_failed",
        ],
    }
    monitoring = {
        "rf7_decision": "post_promotion_stable",
        "observation_rows": 100,
        "router_rows": 100,
        "route_mismatch_count": 0,
        "schema_violation_count": 0,
        "duplicate_request_id_count": 0,
        "redaction_violation_count": 0,
        "safety_counter_total": 0,
        "latency_p95_ms": 84.0,
        "latency_p99_ms": 84.0,
        "rollback_event_count": 5,
    }
    full_suite = {"full_suite_run_in_rf7": False, "full_suite_run_in_rf7_1": False, "full_suite_clean_claimed": False}
    return manifest, decision_summary, architecture, route_matrix, rollback, monitoring, full_suite


def evaluate(payloads):
    manifest, decision_summary, architecture, route_matrix, rollback, monitoring, full_suite = payloads
    return gate.evaluate_baseline_freeze(
        manifest=manifest,
        decision_summary=decision_summary,
        architecture_state=architecture,
        route_matrix=route_matrix,
        rollback_playbook=rollback,
        monitoring_baseline=monitoring,
        full_suite_status=full_suite,
        redaction_scan={"passed": True, "failures": []},
    )


def test_rf7_1_baseline_freeze_complete():
    report = evaluate(valid_payloads())

    assert report["decision"] == gate.DECISION_COMPLETE
    assert report["checks"]["exact_validity_route_is_bm25_validity_location_locked_candidate"] is True
    assert report["scope"]["rollback_route"] == "bm25_safe_router"


def test_rf7_1_blocks_if_full_suite_clean_is_falsely_claimed():
    payloads = list(valid_payloads())
    payloads[6] = {"full_suite_run_in_rf7": False, "full_suite_run_in_rf7_1": False, "full_suite_clean_claimed": True}

    report = evaluate(payloads)

    assert report["decision"] == gate.DECISION_BLOCKED
    assert report["checks"]["full_suite_status_honest"] is False


def test_rf7_1_blocks_if_exact_validity_moves_to_framework():
    payloads = list(valid_payloads())
    route_matrix = copy.deepcopy(payloads[3])
    route_matrix["routes"]["exact_citation_lookup"] = "framework_scenario_candidate"
    payloads[3] = route_matrix

    report = evaluate(payloads)

    assert report["decision"] == gate.DECISION_BLOCKED
    assert report["checks"]["route_matrix_valid"] is False

