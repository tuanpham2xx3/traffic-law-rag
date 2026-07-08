from traffic_rag.runtime import langgraph_rollout_bundle as bundle


def test_rf8_3_stage_d_freezes_stable_langgraph_baseline():
    stage_a = {"decision": bundle.STAGE_A_READY}
    stage_b = {"decision": bundle.STAGE_B_PROMOTED}
    stage_c = {"decision": bundle.STAGE_C_STABLE, "metrics": {"observation_rows": 100, "safety_counter_total": 0}}
    freeze = bundle.freeze_artifacts(stage_a, stage_b, stage_c)

    report = bundle.evaluate_stage_d(stage_c, freeze)

    assert report["decision"] == bundle.STAGE_D_COMPLETE
    assert report["checks"]["eligible_default_is_langgraph_scenario_candidate"] is True
    assert report["checks"]["full_suite_status_honest"] is True


def test_rf8_3_stage_d_blocks_if_stage_c_not_stable():
    stage_a = {"decision": bundle.STAGE_A_READY}
    stage_b = {"decision": bundle.STAGE_B_PROMOTED}
    stage_c = {"decision": bundle.STAGE_C_KEEP, "metrics": {"observation_rows": 20}}
    freeze = bundle.freeze_artifacts(stage_a, stage_b, stage_c)

    report = bundle.evaluate_stage_d(stage_c, freeze)

    assert report["decision"] == bundle.STAGE_D_BLOCKED
    assert report["checks"]["stage_c_decision_is_langgraph_post_promotion_stable"] is False
