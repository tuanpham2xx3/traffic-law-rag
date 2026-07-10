import hashlib

from traffic_eval.gates.rf13_live_observation_gate import DECISION_BLOCKED, DECISION_READY, decide
from traffic_rag.runtime.rf13_observation import build_live_row, validate_live_rows


def _hash(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def test_rf13_live_observation_schema_accepts_sanitized_row():
    row = build_live_row(
        request_id="req-1",
        conversation_id_hash=_hash("conversation"),
        user_id_hash=_hash("user"),
        served_variant="rf13_candidate",
        config_fingerprint="fp",
    )

    report = validate_live_rows([row], config_fingerprint="fp")

    assert report["valid"] is True


def test_rf13_live_observation_decision_blocks_redaction_failure():
    assert decide(schema_valid=True, redaction_passed=False) == DECISION_BLOCKED
    assert decide(schema_valid=True, redaction_passed=True) == DECISION_READY
