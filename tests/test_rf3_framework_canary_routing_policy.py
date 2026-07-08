from traffic_rag.runtime.framework_canary import (
    FrameworkScenarioCanaryConfig,
    assign_framework_canary_request,
)
from traffic_rag.runtime.retriever import (
    RETRIEVER_BM25_SAFE_ROUTER,
    RETRIEVER_BM25_VALIDITY_LOCATION_LOCKED_CANDIDATE,
    RETRIEVER_FRAMEWORK_SCENARIO_CANDIDATE,
)


SCENARIO_QUERY = "Tôi đi xe máy rẽ phải khi đèn đỏ nhưng không bật xi nhan thì bị phạt thế nào?"


def _config() -> FrameworkScenarioCanaryConfig:
    return FrameworkScenarioCanaryConfig(canary_enabled=True, percent=5.0, log_dir="data/laws/eval/rf3/canary_capture")


def _candidate_subject(config: FrameworkScenarioCanaryConfig) -> str:
    for index in range(20_000):
        subject = f"subject-{index}"
        assignment = assign_framework_canary_request(
            query=SCENARIO_QUERY,
            request_id=f"scenario-{index}",
            subject_id=subject,
            config=config,
        )
        if assignment.candidate_assigned:
            return subject
    raise AssertionError("no candidate bucket found")


def test_rf3_exact_citation_bypasses_framework_assignment():
    assignment = assign_framework_canary_request(
        query="diem b khoan 1 Dieu 32 Nghi dinh 168 quy dinh gi",
        request_id="exact",
        subject_id="subject-exact",
        config=_config(),
    )

    assert assignment.route_decision == "bypass_legal_location"
    assert assignment.query_type == "exact_citation_lookup"
    assert assignment.candidate_assigned is False
    assert assignment.served_route == RETRIEVER_BM25_VALIDITY_LOCATION_LOCKED_CANDIDATE


def test_rf3_validity_query_preserves_location_locked_route():
    assignment = assign_framework_canary_request(
        query="Dieu 99 Nghi dinh 168 con hieu luc khong?",
        request_id="validity",
        subject_id="subject-validity",
        config=_config(),
    )

    assert assignment.route_decision == "bypass_legal_location"
    assert assignment.query_type == "validity_lookup"
    assert assignment.candidate_assigned is False
    assert assignment.served_route == RETRIEVER_BM25_VALIDITY_LOCATION_LOCKED_CANDIDATE


def test_rf3_scenario_query_can_assign_framework_candidate():
    config = _config()
    assignment = assign_framework_canary_request(
        query=SCENARIO_QUERY,
        request_id="scenario",
        subject_id=_candidate_subject(config),
        config=config,
    )

    assert assignment.route_decision == "scenario_decomposed"
    assert assignment.query_type == "natural_scenario_lookup"
    assert assignment.candidate_assigned is True
    assert assignment.served_route == RETRIEVER_FRAMEWORK_SCENARIO_CANDIDATE


def test_rf3_low_confidence_falls_back_to_safe_router():
    assignment = assign_framework_canary_request(
        query="Phạt sao?",
        request_id="low",
        subject_id="subject-low",
        config=_config(),
    )

    assert assignment.route_decision == "fallback_safe_router"
    assert assignment.query_type == "ambiguous"
    assert assignment.candidate_assigned is False
    assert assignment.served_route == RETRIEVER_BM25_SAFE_ROUTER


def test_rf3_kill_switch_overrides_candidate_assignment():
    config = _config()
    killed = assign_framework_canary_request(
        query=SCENARIO_QUERY,
        request_id="killed",
        subject_id=_candidate_subject(config),
        config=FrameworkScenarioCanaryConfig(canary_enabled=True, percent=5.0, log_dir="x", kill_switch=True),
    )

    assert killed.candidate_assigned is False
    assert killed.served_route == RETRIEVER_BM25_SAFE_ROUTER
    assert killed.assignment_reason == "kill_switch"
