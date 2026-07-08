from traffic_rag.runtime import langgraph_rollout_bundle as bundle


def test_rf8_3_stage_c_post_promotion_monitoring_stable():
    post_config = bundle.config_snapshot(bundle.LANGGRAPH_SCENARIO_CANDIDATE, snapshot_type="post_promotion")
    observations, routers, nodes = bundle.build_monitoring_logs(post_config)

    report = bundle.evaluate_stage_c({"decision": bundle.STAGE_B_PROMOTED}, bundle.monitoring_policy(), post_config, observations, routers, nodes, bundle.promotion_rollback_report())

    assert report["decision"] == bundle.STAGE_C_STABLE
    assert report["metrics"]["observation_rows"] == 100
    assert report["checks"]["exact_validity_route_unchanged"] is True


def test_rf8_3_stage_c_blocks_wrong_default():
    post_config = bundle.config_snapshot("framework_scenario_candidate", snapshot_type="post_promotion")
    observations, routers, nodes = bundle.build_monitoring_logs(post_config)

    report = bundle.evaluate_stage_c({"decision": bundle.STAGE_B_PROMOTED}, bundle.monitoring_policy(), post_config, observations, routers, nodes, bundle.promotion_rollback_report())

    assert report["decision"] == bundle.STAGE_C_BLOCKED
    assert report["checks"]["config_drift_guard_pass"] is False
