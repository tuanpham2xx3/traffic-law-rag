from traffic_rag.runtime.framework_canary import (
    FrameworkScenarioCanaryConfig,
    rollback_rehearsal,
    validate_rollback_log,
)


def _config() -> FrameworkScenarioCanaryConfig:
    return FrameworkScenarioCanaryConfig(canary_enabled=True, percent=5.0, log_dir="data/laws/eval/rf3/canary_capture")


def test_rf3_rollback_rehearsal_records_required_event_chain():
    config = _config()
    rehearsal = rollback_rehearsal(config)
    validation = validate_rollback_log(rehearsal["log"], config_fingerprint=config.fingerprint)

    assert rehearsal["passed"] is True
    assert rehearsal["before"]["served_route"] == "framework_scenario_candidate"
    assert rehearsal["after_kill_switch"]["served_route"] == "bm25_safe_router"
    assert rehearsal["after_candidate_disabled"]["served_route"] == "bm25_safe_router"
    assert validation["valid"] is True
    assert validation["checks"]["event_sequence"] is True


def test_rf3_rollback_rejects_boolean_only_evidence():
    config = _config()
    payload = {
        "kill_switch_verified": True,
        "rollback_route": "bm25_safe_router",
        "candidate_route": "framework_scenario_candidate",
    }

    validation = validate_rollback_log(payload, config_fingerprint=config.fingerprint)

    assert validation["valid"] is False
    assert validation["checks"]["required_events"] is False


def test_rf3_rollback_rejects_wrong_event_order():
    config = _config()
    log = rollback_rehearsal(config)["log"]
    log["events"] = list(reversed(log["events"]))

    validation = validate_rollback_log(log, config_fingerprint=config.fingerprint)

    assert validation["valid"] is False
    assert validation["checks"]["event_sequence"] is False


def test_rf3_rollback_rejects_unknown_extra_event():
    config = _config()
    log = rollback_rehearsal(config)["log"]
    log["events"].append(
        {
            "event": "candidate_reenabled_after_rollback",
            "timestamp": "2026-07-08T09:03:00+07:00",
            "served_route": "framework_scenario_candidate",
            "pass": True,
        }
    )

    validation = validate_rollback_log(log, config_fingerprint=config.fingerprint)

    assert validation["valid"] is False
    assert validation["checks"]["known_events_only"] is False
