from traffic_eval.gates import rf8_2_langgraph_observation_gate as gate
from traffic_eval.gates import rf8_2_preflight_gate
from traffic_rag.runtime import langgraph_controlled_canary as canary


def _preflight(config):
    return {
        "decision": rf8_2_preflight_gate.DECISION_PASS,
        "metrics": {"min_candidate_observations": canary.MIN_CANDIDATE, "min_control_observations": canary.MIN_CONTROL},
        "config": config,
    }


def test_rf8_2_observation_passes_complete_live_rows():
    config = canary.execution_config()
    observations, routers, nodes = canary.build_live_rows(config)
    report = gate.evaluate_observation(preflight_report=_preflight(config), observations=observations, routers=routers, node_traces=nodes)

    assert report["decision"] == gate.DECISION_PASS
    assert report["metrics"]["candidate_observation_count"] >= canary.MIN_CANDIDATE
    assert report["metrics"]["control_observation_count"] >= canary.MIN_CONTROL


def test_rf8_2_observation_keep_shadow_for_sparse_safe_evidence():
    config = canary.execution_config()
    observations, routers, nodes = canary.build_live_rows(config)
    sparse = observations[:3]
    router_ids = {row["request_id"] for row in sparse}
    sparse_routers = [row for row in routers if row["request_id"] in router_ids]
    sparse_nodes = [row for row in nodes if row["request_id"] in router_ids]
    report = gate.evaluate_observation(preflight_report=_preflight(config), observations=sparse, routers=sparse_routers, node_traces=sparse_nodes)

    assert report["decision"] == gate.DECISION_KEEP


def test_rf8_2_observation_blocks_route_mismatch():
    config = canary.execution_config()
    observations, routers, nodes = canary.build_live_rows(config)
    observations[0]["served_route"] = "langgraph_scenario_candidate" if observations[0]["control_assigned"] else "framework_scenario_candidate"
    report = gate.evaluate_observation(preflight_report=_preflight(config), observations=observations, routers=routers, node_traces=nodes)

    assert report["decision"] == gate.DECISION_BLOCKED
    assert report["metrics"]["route_mismatch_count"] >= 1
