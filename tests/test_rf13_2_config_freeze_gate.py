from traffic_eval.gates.rf13_2_config_freeze_gate import (
    BLOCKED_INTENTS,
    DECISION_BLOCKED,
    DECISION_PASS,
    execution_config,
    validate_config,
)
from traffic_rag.runtime.rf13_flags import RF13Flags
from traffic_rag.runtime.rf13_rollout import assign_request


def test_config_freeze_accepts_locked_limited_scope_matrix():
    checks = validate_config(execution_config())
    assert all(checks.values())
    assert DECISION_PASS == "rf13_2_config_freeze_pass"


def test_config_freeze_blocks_rf11_all_traffic():
    config = execution_config()
    config["TRAFFIC_RAG_RF11_LEGAL_LOCATION_ONLY"] = False
    assert validate_config(config)["rf11_legal_location_only"] is False
    assert DECISION_BLOCKED == "rf13_2_config_freeze_blocked"


def test_100_percent_canary_still_blocks_non_allowlisted_intents():
    flags = RF13Flags(rf13_enabled=True, rf11_guard_enabled=True, context_resolution_enabled=True, canary_percent=100)
    for intent in BLOCKED_INTENTS:
        assignment = assign_request(request_id=intent, conversation_id=intent, intent=intent, flags=flags)
        assert assignment.candidate_assigned is False
