from traffic_rag.orchestration.langgraph_runtime import LANGGRAPH_SCENARIO_CANDIDATE, experimental_config, run_langgraph_case


def test_rf8_langgraph_runtime_smoke_scenario(tmp_path):
    result = run_langgraph_case(
        request_id="rf8-runtime-1",
        query="Toi di xe may re phai khi den do thi bi phat the nao?",
        config=experimental_config(tmp_path),
    )
    assert result["state"]["served_route"] == LANGGRAPH_SCENARIO_CANDIDATE
    assert result["state"]["safety_counters"]["unsupported_issue_answer_count"] == 0
    assert result["trace"]


def test_rf8_existing_baseline_default_unchanged():
    from traffic_rag.runtime.retriever import RETRIEVER_FRAMEWORK_SCENARIO_CANDIDATE

    assert RETRIEVER_FRAMEWORK_SCENARIO_CANDIDATE == "framework_scenario_candidate"
