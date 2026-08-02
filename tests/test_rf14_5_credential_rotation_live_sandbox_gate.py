import hashlib

from traffic_eval.gates.rf14_5_credential_rotation_live_sandbox_gate import (
    DECISION_PASS,
    DECISION_REGRESSION,
    DECISION_ROTATION,
    DECISION_SANDBOX,
    ROTATION_FAMILIES,
    decide,
)


def _hash(value: str) -> str:
    return hashlib.sha256(value.encode()).hexdigest()


def _records():
    return [
        {
            "credential_family": family,
            "old_credential_fingerprint_hash": _hash(f"old:{family}"),
            "new_credential_fingerprint_hash": _hash(f"new:{family}"),
            "rotated_at": "2026-07-10T00:00:00Z",
            "revoked_old": True,
            "verified_new_works": True,
            "verified_old_rejected": True,
            "evidence_source": "sandbox_check",
        }
        for family in ROTATION_FAMILIES
    ]


def _clean():
    return {"decision": "pass", "hard_failures": []}


def test_blocks_missing_rotation_evidence():
    decision, _ = decide(rotation_records=[], post_rotation=_clean(), live_sandbox=_clean(), cost_queue=_clean(), artifact_payloads=[])
    assert decision == DECISION_ROTATION


def test_blocks_missing_live_sandbox_evidence():
    decision, _ = decide(rotation_records=_records(), post_rotation=_clean(), live_sandbox={"decision": "incomplete", "hard_failures": []}, cost_queue=_clean(), artifact_payloads=[])
    assert decision == DECISION_SANDBOX


def test_blocks_sensitive_artifact_fields():
    decision, reasons = decide(rotation_records=_records(), post_rotation=_clean(), live_sandbox=_clean(), cost_queue=_clean(), artifact_payloads=[{"raw_secret": "never allowed"}])
    assert decision == DECISION_REGRESSION
    assert any(reason.startswith("sensitive_artifact_field") for reason in reasons)


def test_unblocks_only_complete_clean_evidence():
    decision, _ = decide(rotation_records=_records(), post_rotation=_clean(), live_sandbox=_clean(), cost_queue=_clean(), artifact_payloads=[])
    assert decision == DECISION_PASS
