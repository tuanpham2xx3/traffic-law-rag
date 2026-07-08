from traffic_rag.graphiti_sidecar.schema import GraphitiSidecarConfig
from traffic_rag.runtime.graphiti_sidecar_runtime import route_graphiti_sidecar


def test_rf9_sidecar_runtime_routes_and_fallbacks():
    config = GraphitiSidecarConfig(enabled=True, mode="experimental_sidecar").with_fingerprint()
    graph = {"metrics": {"graph_fact_count": 10}}

    scenario = route_graphiti_sidecar("Xe may vuot den do bi phat the nao?", config=config, graph=graph)
    exact = route_graphiti_sidecar("diem b khoan 1 Dieu 32 Nghi dinh 168 quy dinh gi", config=config, graph=graph)
    unavailable = route_graphiti_sidecar("Xe may vuot den do bi phat the nao?", config=config, graph=graph, graphiti_unavailable=True)
    severe = route_graphiti_sidecar("Xe may vuot den do bi phat the nao?", config=config, graph=graph, severe_failure=True)

    assert scenario.selected_route == "langgraph_graphiti_sidecar_candidate"
    assert scenario.graphiti_enabled is True
    assert scenario.graphiti_source_of_truth is False
    assert exact.selected_route == "bm25_validity_location_locked_candidate"
    assert unavailable.selected_route == "langgraph_scenario_candidate"
    assert severe.selected_route == "bm25_safe_router"
