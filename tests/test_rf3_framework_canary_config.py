import pytest

from traffic_rag.config import ConfigError, ProductionConfig
from traffic_rag.runtime.framework_canary import (
    FrameworkScenarioCanaryConfig,
    assign_framework_canary_request,
    config_from_env,
    default_canary_config,
)
from traffic_rag.runtime.retriever import (
    RETRIEVER_BM25_SAFE_ROUTER,
    RETRIEVER_FRAMEWORK_SCENARIO_CANDIDATE,
)


SCENARIO_QUERY = "Tôi đi xe máy rẽ phải khi đèn đỏ nhưng không bật xi nhan thì bị phạt thế nào?"


def _enabled_config() -> FrameworkScenarioCanaryConfig:
    return FrameworkScenarioCanaryConfig(
        canary_enabled=True,
        percent=5.0,
        log_dir="data/laws/eval/rf3/canary_capture",
    )


def _candidate_subject(config: FrameworkScenarioCanaryConfig) -> str:
    for index in range(20_000):
        subject = f"subject-{index}"
        assignment = assign_framework_canary_request(
            query=SCENARIO_QUERY,
            request_id=f"request-{index}",
            subject_id=subject,
            config=config,
        )
        if assignment.candidate_assigned:
            return subject
    raise AssertionError("no candidate bucket found")


def test_rf3_framework_canary_defaults_off():
    config = default_canary_config()

    assert config.canary_enabled is False
    assert config.percent == 0.0
    assert config.candidate_route == RETRIEVER_FRAMEWORK_SCENARIO_CANDIDATE


def test_rf3_framework_canary_env_requires_explicit_fingerprint():
    expected = _enabled_config()
    config = config_from_env(
        {
            "TRAFFIC_RAG_FRAMEWORK_SCENARIO_CANARY_ENABLED": "true",
            "TRAFFIC_RAG_FRAMEWORK_SCENARIO_CANARY_PERCENT": "5",
            "TRAFFIC_RAG_FRAMEWORK_SCENARIO_CANARY_LOG_DIR": "data/laws/eval/rf3/canary_capture",
            "TRAFFIC_RAG_FRAMEWORK_SCENARIO_CANARY_CONFIG_FINGERPRINT": expected.fingerprint,
        }
    )

    assert config.canary_enabled is True
    assert config.config_error is None
    assert config.fingerprint == expected.fingerprint


@pytest.mark.parametrize(
    "env",
    [
        {"TRAFFIC_RAG_FRAMEWORK_SCENARIO_CANARY_ENABLED": "true"},
        {
            "TRAFFIC_RAG_FRAMEWORK_SCENARIO_CANARY_ENABLED": "true",
            "TRAFFIC_RAG_FRAMEWORK_SCENARIO_CANARY_PERCENT": "10",
            "TRAFFIC_RAG_FRAMEWORK_SCENARIO_CANARY_LOG_DIR": "data/laws/eval/rf3/canary_capture",
            "TRAFFIC_RAG_FRAMEWORK_SCENARIO_CANARY_CONFIG_FINGERPRINT": "bad",
        },
        {
            "TRAFFIC_RAG_FRAMEWORK_SCENARIO_CANARY_ENABLED": "true",
            "TRAFFIC_RAG_FRAMEWORK_SCENARIO_CANARY_PERCENT": "nan",
            "TRAFFIC_RAG_FRAMEWORK_SCENARIO_CANARY_LOG_DIR": "data/laws/eval/rf3/canary_capture",
            "TRAFFIC_RAG_FRAMEWORK_SCENARIO_CANARY_CONFIG_FINGERPRINT": "bad",
        },
    ],
)
def test_rf3_framework_canary_invalid_env_fails_closed(env):
    config = config_from_env(env)
    assignment = assign_framework_canary_request(
        query=SCENARIO_QUERY,
        request_id="request",
        subject_id="subject",
        config=config,
    )

    assert config.canary_enabled is False
    assert config.config_error
    assert assignment.served_route == RETRIEVER_BM25_SAFE_ROUTER
    assert assignment.assignment_reason == "config_error_sanitized"


def test_rf3_kill_switch_and_candidate_disabled_force_safe_router():
    config = _enabled_config()
    subject = _candidate_subject(config)

    killed = assign_framework_canary_request(
        query=SCENARIO_QUERY,
        request_id="killed",
        subject_id=subject,
        config=FrameworkScenarioCanaryConfig(canary_enabled=True, percent=5.0, log_dir="x", kill_switch=True),
    )
    disabled = assign_framework_canary_request(
        query=SCENARIO_QUERY,
        request_id="disabled",
        subject_id=subject,
        config=FrameworkScenarioCanaryConfig(canary_enabled=True, percent=5.0, log_dir="x", candidate_disabled=True),
    )

    assert killed.served_route == RETRIEVER_BM25_SAFE_ROUTER
    assert killed.assignment_reason == "kill_switch"
    assert disabled.served_route == RETRIEVER_BM25_SAFE_ROUTER
    assert disabled.assignment_reason == "candidate_disabled"


def test_rf3_does_not_relax_existing_live_canary_candidate_guard():
    with pytest.raises(ConfigError):
        ProductionConfig(live_canary_candidate_retriever=RETRIEVER_FRAMEWORK_SCENARIO_CANDIDATE).validate()
