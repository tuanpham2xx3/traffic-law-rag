import pytest

from traffic_eval.gates.rf15_claim_selector_rollout_gate import (
    SelectorRolloutConfig,
    evaluate_release_gate,
    rollback_rehearsal,
)


def test_rollback_rehearsal_forces_safe_states() -> None:
    rehearsal = rollback_rehearsal(SelectorRolloutConfig(mode="canary", canary_percent=5.0))

    assert rehearsal["passed"] is True
    assert rehearsal["states"]["kill_switch"] == {"selector_served": False, "variant": "rollback"}
    assert rehearsal["states"]["candidate_disabled"] == {"selector_served": False, "variant": "control"}


def test_release_gate_blocks_without_provider_or_holdout() -> None:
    report = evaluate_release_gate(
        config=SelectorRolloutConfig(mode="canary", canary_percent=1.0),
        full_gold_safety_pass=True,
        holdout_pass=True,
        provider_contract_pass=False,
        control_legacy_pass=True,
        telemetry_pass=True,
        canary_observation_pass=True,
        canary_sample_count=500,
    )

    assert report["decision"] == "blocked_preflight"
    assert report["checks"]["provider_contract"] is False


def test_release_gate_requires_observation_sample_before_canary() -> None:
    report = evaluate_release_gate(
        config=SelectorRolloutConfig(mode="canary", canary_percent=1.0),
        full_gold_safety_pass=True,
        holdout_pass=True,
        provider_contract_pass=True,
        control_legacy_pass=True,
        telemetry_pass=True,
        canary_observation_pass=True,
        canary_sample_count=99,
    )

    assert report["decision"] == "blocked_preflight"


def test_rollout_config_keeps_canary_at_or_below_five_percent() -> None:
    with pytest.raises(ValueError):
        SelectorRolloutConfig(mode="canary", canary_percent=5.1)
