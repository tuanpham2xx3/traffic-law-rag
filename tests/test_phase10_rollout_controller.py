import json

import pytest

from traffic_eval.gates.phase10_rollout_controller import (
    ROLLED_BACK,
    ROLLOUT_PAUSED,
    RUNTIME_PROMOTED,
    RolloutController,
    RolloutTransitionError,
    canary_state,
)


def test_controller_advances_each_checkpoint_and_requires_owner_for_100(tmp_path):
    events = tmp_path / "events.jsonl"
    controller = RolloutController(
        traffic_ladder=(1, 5, 100),
        config_fingerprint="abc123",
        events_path=events,
    )

    controller.promote(checks_passed=True, observation_complete=True)
    controller.promote(checks_passed=True, observation_complete=True)
    controller.promote(checks_passed=True, observation_complete=True)
    controller.promote(checks_passed=True, observation_complete=True)
    assert controller.state == canary_state(5)

    with pytest.raises(RolloutTransitionError, match="owner approval"):
        controller.promote(checks_passed=True, observation_complete=True)

    controller.promote(checks_passed=True, observation_complete=True, owner_approved=True)
    controller.promote(checks_passed=True, observation_complete=True, owner_approved=True)
    assert controller.state == RUNTIME_PROMOTED
    assert controller.traffic_percent == 100

    restored = RolloutController(
        traffic_ladder=(1, 5, 100),
        config_fingerprint="abc123",
        events_path=events,
    )
    assert restored.snapshot() == controller.snapshot()


def test_controller_rejects_skips_and_incomplete_observation():
    controller = RolloutController(config_fingerprint="abc123")

    with pytest.raises(RolloutTransitionError, match="complete observation"):
        controller.promote(checks_passed=True, observation_complete=False)
    with pytest.raises(RolloutTransitionError, match="passing checks"):
        controller.promote(checks_passed=False, observation_complete=True)


def test_pause_resume_and_idempotent_rollback():
    controller = RolloutController(config_fingerprint="abc123")
    controller.promote(checks_passed=True, observation_complete=True)

    paused = controller.pause(reason="latency threshold")
    assert paused.state == ROLLOUT_PAUSED
    assert controller.pause(reason="duplicate") == paused

    controller.resume(checks_passed=True)
    required = controller.require_rollback(reason="source verification failed")
    assert controller.require_rollback(reason="duplicate") == required

    rolled_back = controller.rollback()
    assert rolled_back.state == ROLLED_BACK
    assert rolled_back.traffic_percent == 0
    assert controller.rollback() == rolled_back


def test_controller_rejects_corrupted_or_mismatched_history(tmp_path):
    events = tmp_path / "events.jsonl"
    controller = RolloutController(config_fingerprint="abc123", events_path=events)
    controller.promote(checks_passed=True, observation_complete=True)

    with pytest.raises(ValueError, match="fingerprint mismatch"):
        RolloutController(config_fingerprint="different", events_path=events)


def test_controller_rejects_tampered_state_chain_or_operator(tmp_path):
    events = tmp_path / "events.jsonl"
    controller = RolloutController(config_fingerprint="abc123", actor="operator-a", events_path=events)
    controller.promote(checks_passed=True, observation_complete=True)
    controller.promote(checks_passed=True, observation_complete=True)

    rows = [json.loads(line) for line in events.read_text(encoding="utf-8").splitlines()]
    rows[1]["previous_state"] = "planned"
    events.write_text("\n".join(json.dumps(row) for row in rows) + "\n", encoding="utf-8")
    with pytest.raises(ValueError, match="state chain"):
        RolloutController(config_fingerprint="abc123", actor="operator-a", events_path=events)

    rows[1]["previous_state"] = rows[0]["state"]
    events.write_text("\n".join(json.dumps(row) for row in rows) + "\n", encoding="utf-8")
    with pytest.raises(ValueError, match="operator mismatch"):
        RolloutController(config_fingerprint="abc123", actor="operator-b", events_path=events)
