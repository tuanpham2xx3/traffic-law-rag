import json

from traffic_rag.runtime.framework_canary import (
    FrameworkScenarioCanaryConfig,
    assign_framework_canary_request,
    build_observation_row,
    build_router_access_row,
    scan_artifacts,
    validate_observation_rows,
    validate_router_access_join,
    validate_router_access_rows,
)


SCENARIO_QUERY = "Tôi đi xe máy rẽ phải khi đèn đỏ nhưng không bật xi nhan thì bị phạt thế nào?"


def _assignment():
    config = FrameworkScenarioCanaryConfig(canary_enabled=True, percent=5.0, log_dir="data/laws/eval/rf3/canary_capture")
    for index in range(20_000):
        assignment = assign_framework_canary_request(
            query=SCENARIO_QUERY,
            request_id="request-1",
            subject_id=f"subject-{index}",
            config=config,
        )
        if assignment.candidate_assigned:
            return assignment
    raise AssertionError("no candidate bucket found")


def test_rf3_observation_and_router_access_schema_join():
    assignment = _assignment()
    observation = build_observation_row(assignment, latency_ms=42.0, issue_count=2, supported_issue_count=2)
    router = build_router_access_row(assignment)

    assert validate_observation_rows([observation], config_fingerprint=assignment.config_fingerprint)["valid"] is True
    assert validate_router_access_rows([router], config_fingerprint=assignment.config_fingerprint)["valid"] is True
    assert validate_router_access_join([observation], [router])["valid"] is True
    encoded = json.dumps({"observation": observation, "router": router}, ensure_ascii=False)
    assert SCENARIO_QUERY not in encoded


def test_rf3_router_access_join_rejects_duplicate_and_mismatch():
    assignment = _assignment()
    observation = build_observation_row(assignment, latency_ms=42.0)
    router = build_router_access_row(assignment)
    mismatched = dict(router)
    mismatched["served_route"] = "bm25_safe_router"

    duplicate = validate_router_access_join([observation, observation], [router])
    mismatch = validate_router_access_join([observation], [mismatched])

    assert duplicate["valid"] is False
    assert duplicate["failures"][0]["reason"] == "duplicate_observation_request_id"
    assert mismatch["valid"] is False
    assert mismatch["failures"][0]["reason"] == "served_route_mismatch"


def test_rf3_redaction_scan_catches_nested_camel_case_fields(tmp_path):
    path = tmp_path / "dirty.json"
    path.write_text(json.dumps({"trace": {"providerPayload": {"rawQuery": "secret"}}}), encoding="utf-8")

    result = scan_artifacts([path])

    assert result["passed"] is False
    assert {row["key"] for row in result["failures"]} >= {"providerPayload", "rawQuery"}
