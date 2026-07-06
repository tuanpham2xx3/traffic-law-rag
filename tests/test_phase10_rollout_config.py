import json

import pytest

from traffic_eval.gates.phase10_rollout_config import (
    Phase10RolloutConfig,
    default_rollout_config,
    redact_config_payload,
    rollout_config_from_dict,
)


def test_default_config_is_safe_and_has_stable_fingerprint():
    config = default_rollout_config()
    payload = config.to_dict()

    assert config.rollback_retriever == "bm25_safe_router"
    assert config.router_variant == "rule_router"
    assert config.traffic_ladder == (0, 1, 5, 10, 25, 50, 100)
    assert len(config.fingerprint) == 64
    assert payload["fingerprint"] == config.fingerprint
    assert rollout_config_from_dict(json.loads(json.dumps(payload))) == config


@pytest.mark.parametrize(
    "ladder,match",
    [
        ((0, 5, 5, 100), "duplicate"),
        ((0, 10, 5, 100), "strictly increasing"),
        ((0, 101), "between 0 and 100"),
        ((0, 1.5, 100), "integers"),
    ],
)
def test_config_rejects_invalid_traffic_ladder(ladder, match):
    values = default_rollout_config().to_dict(include_fingerprint=False)
    values["traffic_ladder"] = ladder

    with pytest.raises(ValueError, match=match):
        rollout_config_from_dict(values)


@pytest.mark.parametrize("ladder", [(1, 5, 100), (0, 1, 50)])
def test_config_requires_control_and_full_promotion_boundaries(ladder):
    values = default_rollout_config().to_dict(include_fingerprint=False)
    values["traffic_ladder"] = ladder

    with pytest.raises(ValueError, match="start at 0 and end at 100"):
        rollout_config_from_dict(values)


def test_config_rejects_unknown_variants_and_missing_bm25_rollback():
    values = default_rollout_config().to_dict(include_fingerprint=False)
    values["candidate_retriever"] = "agentic_router"
    with pytest.raises(ValueError, match="unsupported candidate"):
        rollout_config_from_dict(values)

    values = default_rollout_config().to_dict(include_fingerprint=False)
    values["rollback_retriever"] = "routed_intent_rerank"
    with pytest.raises(ValueError, match="rollback_retriever"):
        rollout_config_from_dict(values)


@pytest.mark.parametrize("candidate", ["bm25_validity_candidate", "bm25_validity_location_locked_candidate"])
def test_config_accepts_bm25_validity_candidates_without_changing_default(candidate):
    default = default_rollout_config()
    assert default.candidate_retriever == "routed_intent_rerank"

    values = default.to_dict(include_fingerprint=False)
    values["candidate_retriever"] = candidate
    config = rollout_config_from_dict(values)

    assert config.candidate_retriever == candidate
    assert config.control_retriever == "bm25_safe_router"
    assert config.rollback_retriever == "bm25_safe_router"


def test_config_rejects_unknown_and_secret_fields_without_echoing_values():
    values = default_rollout_config().to_dict(include_fingerprint=False)
    values["deployment_token"] = "do-not-echo-this-token"

    with pytest.raises(ValueError) as error:
        rollout_config_from_dict(values)

    assert "do-not-echo-this-token" not in str(error.value)
    assert redact_config_payload(values)["deployment_token"] == "[REDACTED]"


def test_fingerprint_changes_for_an_approved_setting_and_detects_tampering():
    original = default_rollout_config()
    values = original.to_dict()
    values["observation_minutes"] = 60

    with pytest.raises(ValueError, match="fingerprint mismatch"):
        rollout_config_from_dict(values)

    values.pop("fingerprint")
    changed = rollout_config_from_dict(values)
    assert changed.fingerprint != original.fingerprint


def test_dataclass_requires_environment_allowlist():
    values = default_rollout_config().to_dict(include_fingerprint=False)
    values["eligible_environments"] = ["staging"]

    with pytest.raises(ValueError, match="eligible_environments"):
        rollout_config_from_dict(values)


def test_rollout_config_is_frozen():
    config = default_rollout_config()

    with pytest.raises(Exception):
        config.config_version = "changed"

    assert isinstance(config, Phase10RolloutConfig)


@pytest.mark.parametrize("value", [float("nan"), float("inf"), -0.01, True])
def test_config_rejects_invalid_cost_budget(value):
    values = default_rollout_config().to_dict(include_fingerprint=False)
    values["cost_per_request_limit"] = value

    with pytest.raises(ValueError, match="cost limit"):
        rollout_config_from_dict(values)


@pytest.mark.parametrize("field", ["observation_minutes", "minimum_eligible_requests", "rollback_timeout_seconds"])
@pytest.mark.parametrize("value", [True, 1.5])
def test_config_rejects_non_integer_window_request_and_rollback_limits(field, value):
    values = default_rollout_config().to_dict(include_fingerprint=False)
    values[field] = value

    with pytest.raises(ValueError):
        rollout_config_from_dict(values)
