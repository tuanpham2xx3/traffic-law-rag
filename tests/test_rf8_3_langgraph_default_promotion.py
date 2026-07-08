from traffic_rag.runtime import langgraph_rollout_bundle as bundle


def _stage_a():
    return {"decision": bundle.STAGE_A_READY}


def test_rf8_3_stage_b_promotes_only_allowed_default_change():
    before = bundle.config_snapshot("framework_scenario_candidate", snapshot_type="pre_promotion")
    after = bundle.config_snapshot(bundle.LANGGRAPH_SCENARIO_CANDIDATE, snapshot_type="post_promotion")
    diff = bundle.promotion_diff(before, after)
    smoke = bundle.post_promotion_smoke(after)
    rollback = bundle.promotion_rollback_report()

    report = bundle.evaluate_stage_b(_stage_a(), bundle.promotion_owner_approval(), before, diff, bundle.promotion_action(), after, smoke, rollback)

    assert report["decision"] == bundle.STAGE_B_PROMOTED
    assert report["checks"]["exact_validity_route_after_preserved"] is True
    assert diff["forbidden_config_change_count"] == 0


def test_rf8_3_stage_b_blocks_forbidden_exact_validity_change():
    before = bundle.config_snapshot("framework_scenario_candidate", snapshot_type="pre_promotion")
    after = {**bundle.config_snapshot(bundle.LANGGRAPH_SCENARIO_CANDIDATE, snapshot_type="post_promotion"), "exact_validity_route": bundle.LANGGRAPH_SCENARIO_CANDIDATE}
    diff = bundle.promotion_diff(before, after)

    assert diff["promotion_diff_valid"] is False
    assert diff["forbidden_config_change_count"] == 1
