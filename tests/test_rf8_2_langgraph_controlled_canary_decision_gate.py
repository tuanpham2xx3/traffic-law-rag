from traffic_eval.gates import rf8_2_langgraph_controlled_canary_decision_gate as gate
from traffic_eval.gates import rf8_2_langgraph_observation_gate
from traffic_eval.gates import rf8_2_preflight_gate
from traffic_rag.runtime import langgraph_controlled_canary as canary


def _preflight(config):
    return {
        "decision": rf8_2_preflight_gate.DECISION_PASS,
        "checks": {"owner_approval_valid": True, "baseline_default_unchanged": True, "graphiti_not_enabled": True},
        "scope": {
            "control_route": "framework_scenario_candidate",
            "rollback_route": "bm25_safe_router",
            "exact_validity_route": "bm25_validity_location_locked_candidate",
            "langgraph_promoted": False,
        },
        "config": config,
    }


def _observation():
    return {
        "decision": rf8_2_langgraph_observation_gate.DECISION_PASS,
        "checks": {
            "live_canary_started": True,
            "live_canary_window_closed": True,
            "candidate_observation_count_min_pass": True,
            "control_observation_count_min_pass": True,
            "router_access_join_pass": True,
            "node_trace_join_pass": True,
            "latency_budget_pass": True,
        },
        "metrics": {
            "candidate_observation_count": 10,
            "control_observation_count": 10,
            "route_mismatch_count": 0,
            "served_retriever_mismatch_count": 0,
            "trace_redaction_violation_count": 0,
            "unsupported_issue_answer_count": 0,
            "cross_issue_citation_count": 0,
            "answer_hygiene_leak_count": 0,
            "hard_reject_violation_count": 0,
            "validity_case_failure_count": 0,
            "exact_citation_set_mismatch_count": 0,
            "node_error_count": 0,
            "latency_p95_ms": 84.0,
            "latency_p99_ms": 84.0,
        },
    }


def test_rf8_2_decision_observed_pass():
    report = gate.evaluate_decision(
        manifest={"valid": True},
        owner_approval=canary.owner_approval(),
        preflight=_preflight(canary.execution_config()),
        observation=_observation(),
        rollback=canary.rollback_rehearsal_report(canary.execution_config()),
    )

    assert report["decision"] == gate.DECISION_PASS
    assert report["scope"]["current_natural_scenario_default"] == "framework_scenario_candidate"
    assert report["scope"]["langgraph_promoted"] is False


def test_rf8_2_decision_blocks_graphiti_drift():
    preflight = _preflight(canary.execution_config())
    preflight["checks"]["graphiti_not_enabled"] = False
    report = gate.evaluate_decision(
        manifest={"valid": True},
        owner_approval=canary.owner_approval(),
        preflight=preflight,
        observation=_observation(),
        rollback=canary.rollback_rehearsal_report(canary.execution_config()),
    )

    assert report["decision"] == gate.DECISION_BLOCKED
    assert report["checks"]["graphiti_not_enabled"] is False
