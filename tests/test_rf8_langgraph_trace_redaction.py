from traffic_rag.orchestration.langgraph_trace import validate_trace_rows
from traffic_rag.orchestration.langgraph_runtime import experimental_config, run_langgraph_case


def test_rf8_trace_redaction_allows_only_redacted_fields(tmp_path):
    result = run_langgraph_case(
        request_id="rf8-trace-1",
        query="Toi di xe may re phai khi den do thi bi phat the nao?",
        config=experimental_config(tmp_path),
    )
    validation = validate_trace_rows(result["trace"])
    assert validation["trace_schema_valid"] is True
    assert validation["trace_redaction_violation_count"] == 0


def test_rf8_trace_redaction_blocks_raw_query():
    validation = validate_trace_rows([
        {
            "request_id": "x",
            "campaign": "RF8",
            "node": "classify_query",
            "timestamp": "2026-07-08T00:00:00Z",
            "query_type": "natural_scenario_lookup",
            "served_route": "langgraph_scenario_candidate",
            "fallback_used": False,
            "issue_count": 1,
            "supported_issue_count": 1,
            "unsupported_issue_count": 0,
            "latency_ms": 84.0,
            "config_fingerprint": "abc",
            "raw_query": "secret",
        }
    ])
    assert validation["trace_redaction_violation_count"] == 1
