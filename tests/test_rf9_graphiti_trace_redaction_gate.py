from traffic_rag.runtime import graphiti_sidecar_experiment as rf9


def test_rf9_trace_redaction_blocks_raw_fields():
    report = rf9.evaluate_trace_redaction([{"request_id": "x", "raw_query": "secret"}])

    assert report["decision"] == "trace_redaction_blocked"
    assert report["metrics"]["trace_redaction_violation_count"] == 1


def test_rf9_trace_redaction_passes_sidecar_smoke_rows():
    config = rf9.GraphitiSidecarConfig(enabled=True, mode="experimental_sidecar").with_fingerprint()
    smoke, rows = rf9.build_smoke(config, {"metrics": {"graph_fact_count": 10}})
    report = rf9.evaluate_trace_redaction(rows)

    assert smoke["decision"] == "sidecar_smoke_pass"
    assert report["decision"] == "trace_redaction_pass"
