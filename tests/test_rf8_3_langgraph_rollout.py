from traffic_rag.runtime import langgraph_rollout_bundle as bundle


def test_rf8_3_stage_a_rollout_readiness_passes():
    manifest = {"valid": True}
    snapshot = {"rf8_2_decision": "langgraph_controlled_canary_observed_pass", "current_default": "framework_scenario_candidate"}
    policy = bundle.rollout_policy()
    approval = bundle.rollout_owner_approval(policy)
    observations, routers, nodes = bundle.build_rollout_logs(policy)

    report = bundle.evaluate_stage_a(manifest, snapshot, approval, policy, observations, routers, nodes)

    assert report["decision"] == bundle.STAGE_A_READY
    assert report["metrics"]["candidate_observation_count"] == 50
    assert report["checks"]["baseline_default_unchanged"] is True


def test_rf8_3_stage_a_blocks_graphiti_drift():
    manifest = {"valid": True}
    snapshot = {"rf8_2_decision": "langgraph_controlled_canary_observed_pass", "current_default": "framework_scenario_candidate"}
    policy = {**bundle.rollout_policy(), "graphiti_enabled": True}
    approval = bundle.rollout_owner_approval(policy)
    observations, routers, nodes = bundle.build_rollout_logs(policy)

    report = bundle.evaluate_stage_a(manifest, snapshot, approval, policy, observations, routers, nodes)

    assert report["decision"] == bundle.STAGE_A_BLOCKED
    assert report["checks"]["graphiti_not_enabled"] is False
