import hashlib

from traffic_eval.gates.rf13_1_live_redaction_gate import DECISION_BLOCKED, DECISION_PASS, decide, validate_live_rows


def _hash(value):
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def _row(**overrides):
    payload = {
        "request_id_hash": _hash("request"),
        "conversation_id_hash": _hash("conversation"),
        "user_id_hash": _hash("user"),
        "served_variant": "candidate",
        "route": "legal_answer",
        "intent": "legal-location",
        "rf11_enabled": True,
        "source_verdict": "verified",
        "citation_count": 3,
        "context_fingerprint_present": True,
        "latency_ms": 1000,
        "config_fingerprint": _hash("config"),
    }
    payload.update(overrides)
    return payload


def test_rf13_1_live_redaction_schema_accepts_allowed_fields():
    assert validate_live_rows([_row()])["valid"] is True


def test_rf13_1_live_redaction_schema_rejects_raw_query():
    assert validate_live_rows([_row(raw_query="plaintext")])["valid"] is False


def test_rf13_1_live_redaction_decision_requires_both_passes():
    assert decide(True, True) == DECISION_PASS
    assert decide(True, False) == DECISION_BLOCKED
