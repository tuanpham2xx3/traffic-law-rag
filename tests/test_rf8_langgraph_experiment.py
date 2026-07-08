import copy

from traffic_rag.runtime import langgraph_experiment as rf8


def test_rf8_config_defaults_off_and_kill_switch_blocks():
    assert rf8.config_from_env({}).usable is False

    enabled = rf8.config_from_env(
        {
            "RF8_LANGGRAPH_ENABLED": "true",
            "RF8_LANGGRAPH_ROUTE": rf8.RETRIEVER_LANGGRAPH_SCENARIO_CANDIDATE,
            "RF8_LANGGRAPH_MODE": "experimental",
            "RF8_LANGGRAPH_CONFIG_FINGERPRINT": "fingerprint",
        }
    )
    assert enabled.usable is True

    killed = rf8.config_from_env(
        {
            "RF8_LANGGRAPH_ENABLED": "true",
            "RF8_LANGGRAPH_ROUTE": rf8.RETRIEVER_LANGGRAPH_SCENARIO_CANDIDATE,
            "RF8_LANGGRAPH_MODE": "experimental",
            "RF8_LANGGRAPH_CONFIG_FINGERPRINT": "fingerprint",
            "RF8_LANGGRAPH_KILL_SWITCH": "true",
        }
    )
    assert killed.usable is False


def test_rf8_route_policy_keeps_exact_validity_and_fallback_out_of_graph():
    cfg = rf8.LangGraphExperimentConfig(enabled=True, config_fingerprint="fingerprint")

    assert rf8.route_query_type(rf8.QUERY_TYPE_SCENARIO, config=cfg)["served_route"] == rf8.RETRIEVER_LANGGRAPH_SCENARIO_CANDIDATE
    assert rf8.route_query_type(rf8.QUERY_TYPE_EXACT, config=cfg)["served_route"] == rf8.RETRIEVER_BM25_VALIDITY_LOCATION_LOCKED_CANDIDATE
    assert rf8.route_query_type(rf8.QUERY_TYPE_VALIDITY, config=cfg)["served_route"] == rf8.RETRIEVER_BM25_VALIDITY_LOCATION_LOCKED_CANDIDATE
    assert rf8.route_query_type(rf8.QUERY_TYPE_LOW_CONFIDENCE, config=cfg)["served_route"] == rf8.RETRIEVER_BM25_SAFE_ROUTER


def test_rf8_trace_redaction_blocks_disallowed_fields():
    rows = rf8.default_trace_rows()
    report = rf8.evaluate_trace_redaction(rows)

    assert report["decision"] == "trace_redaction_pass"
    assert report["metrics"]["trace_redaction_violation_count"] == 0

    bad_rows = copy.deepcopy(rows)
    bad_rows[0]["raw_query"] = "secret"
    bad = rf8.evaluate_trace_redaction(bad_rows)

    assert bad["decision"] == "trace_redaction_blocked"
    assert bad["checks"]["no_raw_query_in_trace"] is False


def test_rf8_smoke_and_parity_pass_for_safe_fixture():
    smoke = rf8.evaluate_smoke(rf8.default_smoke_rows())
    parity = rf8.evaluate_parity(rf8.default_parity_rows())

    assert smoke["decision"] == "langgraph_smoke_pass"
    assert smoke["metrics"]["route_mismatch_count"] == 0
    assert smoke["metrics"]["exact_validity_regression_count"] == 0
    assert parity["decision"] == "langgraph_parity_pass"
    assert parity["metrics"]["case_count"] >= 50
    assert parity["metrics"]["safety_counter_total"] == 0


def test_rf8_decision_pass_does_not_change_baseline_default():
    snapshot = {
        "rf7_1_decision": "baseline_freeze_complete",
        "current_scenario_default": rf8.RETRIEVER_FRAMEWORK_SCENARIO_CANDIDATE,
        "rollback_route": rf8.RETRIEVER_BM25_SAFE_ROUTER,
        "exact_validity_route": rf8.RETRIEVER_BM25_VALIDITY_LOCATION_LOCKED_CANDIDATE,
        "langgraph_enabled": False,
        "graphiti_enabled": False,
    }
    trace_report = rf8.evaluate_trace_redaction(rf8.default_trace_rows())
    report = rf8.evaluate_decision(
        snapshot=snapshot,
        node_contracts_payload=rf8.node_contracts(),
        route_policy_payload=rf8.route_policy(),
        smoke_report=rf8.evaluate_smoke(rf8.default_smoke_rows()),
        trace_report=trace_report,
        parity_report=rf8.evaluate_parity(rf8.default_parity_rows()),
        regression_report=rf8.evaluate_regression(snapshot),
        redaction_scan={"passed": True, "failures": []},
    )

    assert report["decision"] == rf8.DECISION_PASS
    assert report["scope"]["default_changed"] is False
    assert report["scope"]["current_default_for_eligible_natural_scenario"] == rf8.RETRIEVER_FRAMEWORK_SCENARIO_CANDIDATE

