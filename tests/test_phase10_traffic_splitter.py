import json

import pytest

from traffic_eval.gates.phase10_rollout_config import default_rollout_config, rollout_config_from_dict
from traffic_eval.gates.phase10_traffic_splitter import (
    MODE_CANARY,
    MODE_PROMOTED,
    MODE_ROLLBACK,
    MODE_SHADOW,
    assign_traffic,
)


def _config(**overrides):
    values = default_rollout_config().to_dict(include_fingerprint=False)
    values.update({"candidate_enabled": True, **overrides})
    return rollout_config_from_dict(values)


def test_canary_assignment_is_stable_and_privacy_safe():
    raw_subject = "private-session-123"
    config = _config()

    first = assign_traffic(raw_subject, config=config, mode=MODE_CANARY, candidate_percentage=25)
    second = assign_traffic(raw_subject, config=config, mode=MODE_CANARY, candidate_percentage=25)
    encoded = json.dumps(first.to_dict(), sort_keys=True)

    assert first == second
    assert raw_subject not in encoded
    assert len(first.subject_sha256) == 64
    assert first.config_version == config.config_version
    assert first.config_fingerprint == config.fingerprint


def test_zero_and_one_hundred_percent_boundaries():
    config = _config()

    zero = assign_traffic("subject", config=config, mode=MODE_CANARY, candidate_percentage=0)
    hundred = assign_traffic("subject", config=config, mode=MODE_CANARY, candidate_percentage=100)

    assert zero.served_variant == "control"
    assert hundred.served_variant == "candidate"


def test_shadow_promoted_and_rollback_modes():
    config = _config()

    shadow = assign_traffic("s", config=config, mode=MODE_SHADOW)
    promoted = assign_traffic("s", config=config, mode=MODE_PROMOTED, candidate_percentage=100)
    rollback = assign_traffic("s", config=config, mode=MODE_ROLLBACK)

    assert shadow.served_variant == "control"
    assert shadow.evaluate_candidate is True
    assert promoted.served_retriever == "routed_intent_rerank"
    assert rollback.served_retriever == "bm25_safe_router"


def test_promoted_mode_can_serve_bm25_validity_candidate_when_configured():
    config = _config(candidate_retriever="bm25_validity_candidate")

    promoted = assign_traffic("s", config=config, mode=MODE_PROMOTED, candidate_percentage=100)
    rollback = assign_traffic("s", config=config, mode=MODE_ROLLBACK)

    assert promoted.served_retriever == "bm25_validity_candidate"
    assert rollback.served_retriever == "bm25_safe_router"


def test_kill_switch_and_disabled_flag_force_control():
    killed = assign_traffic(
        "s",
        config=_config(kill_switch=True),
        mode=MODE_PROMOTED,
        candidate_percentage=100,
    )
    disabled = assign_traffic(
        "s",
        config=_config(candidate_enabled=False),
        mode=MODE_CANARY,
        candidate_percentage=100,
    )

    assert killed.reason == "kill_switch"
    assert killed.served_variant == "control"
    assert disabled.reason == "candidate_disabled"
    assert disabled.served_variant == "control"


def test_health_checks_and_synthetic_traffic_are_excluded_from_user_metrics():
    config = _config()

    health = assign_traffic("health-1", config=config, mode=MODE_CANARY, candidate_percentage=5, is_health_check=True)
    synthetic = assign_traffic("load-1", config=config, mode=MODE_CANARY, candidate_percentage=5, is_synthetic=True)

    assert health.include_in_user_metrics is False
    assert synthetic.include_in_user_metrics is False


def test_distribution_is_approximately_the_requested_percentage():
    config = _config()
    assignments = [
        assign_traffic(f"subject-{index}", config=config, mode=MODE_CANARY, candidate_percentage=25)
        for index in range(4000)
    ]
    candidate_rate = sum(item.candidate for item in assignments) / len(assignments)

    assert 0.22 <= candidate_rate <= 0.28


@pytest.mark.parametrize("subject", ["", "   ", None, 42])
def test_malformed_subject_fails_without_echoing_raw_value(subject):
    with pytest.raises(ValueError) as error:
        assign_traffic(subject, config=_config(), mode=MODE_CANARY, candidate_percentage=5)

    if str(subject):
        assert str(subject) not in str(error.value)


@pytest.mark.parametrize(
    "mode,percentage",
    [
        (MODE_SHADOW, 1),
        (MODE_PROMOTED, 99),
        (MODE_ROLLBACK, 1),
        (MODE_CANARY, -1),
        (MODE_CANARY, 101),
    ],
)
def test_invalid_mode_percentage_combinations_fail_closed(mode, percentage):
    with pytest.raises(ValueError):
        assign_traffic("subject", config=_config(), mode=mode, candidate_percentage=percentage)
