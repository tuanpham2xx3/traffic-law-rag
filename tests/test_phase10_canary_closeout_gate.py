from copy import deepcopy

from traffic_eval.gates.phase10_canary_closeout_gate import CloseoutPolicy, validate_canary_closeout


FINGERPRINT = "a" * 64


def _evidence():
    ladder = (1, 5, 10, 25, 50, 100)
    checkpoints = []
    previous = 0
    for percentage in ladder:
        checkpoints.append(
            {
                "percentage": percentage,
                "previous_percentage": previous,
                "actual_percentage": percentage,
                "observation_minutes": 30,
                "eligible_requests": 100,
                "hard_gates_passed": True,
                "soft_gates_reviewed": True,
                "alerts_reviewed": True,
                "safe_traces_reviewed": True,
                "quota_cost_recorded": True,
                "decision_recorded": True,
            }
        )
        previous = percentage
    return {
        "checkpoints": checkpoints,
        "promotion": {
            "checkpoint_50_passed": True,
            "owner_approved_100": True,
            "deployment_applied": True,
            "runtime_default_candidate": True,
            "bm25_rollback_active": True,
            "post_promotion_smoke_passed": True,
            "stabilization_passed": True,
            "dashboards_verified": True,
            "alerts_verified": True,
            "quota_cost_verified": True,
            "safety_gates_passed": True,
            "deployed_version": "release-2026-06-28",
            "config_fingerprint": FINGERPRINT,
        },
        "closeout": {
            "final_report_attached": True,
            "deployment_evidence_attached": True,
            "rollback_evidence_attached": True,
            "threshold_exceptions": [],
            "campaign_status_updated": True,
            "phase11_owner": "runtime-operations",
            "recurring_checks": ["daily SLO review", "weekly rollback rehearsal"],
        },
    }


def test_complete_canary_promotion_and_closeout_evidence_passes_without_mutation():
    result = validate_canary_closeout(_evidence(), expected_config_fingerprint=FINGERPRINT)
    assert result["passed"] is True
    assert result["mutates_deployment"] is False
    assert len(result["evidence_sha256"]) == 64


def test_canary_gate_fails_closed_on_skipped_increment_or_incomplete_window():
    evidence = _evidence()
    evidence["checkpoints"][2]["previous_percentage"] = 1
    evidence["checkpoints"][4]["eligible_requests"] = 99
    result = validate_canary_closeout(evidence, expected_config_fingerprint=FINGERPRINT)
    assert result["passed"] is False
    assert "checkpoint_10_previous_checkpoint_invalid" in result["failures"]
    assert "checkpoint_50_volume_incomplete" in result["failures"]


def test_canary_gate_returns_rejection_for_malformed_numeric_evidence():
    evidence = _evidence()
    evidence["checkpoints"][0]["observation_minutes"] = "thirty"
    evidence["checkpoints"][1]["eligible_requests"] = True
    result = validate_canary_closeout(evidence, expected_config_fingerprint=FINGERPRINT)
    assert result["passed"] is False
    assert "checkpoint_1_observation_incomplete" in result["failures"]
    assert "checkpoint_5_volume_incomplete" in result["failures"]


def test_promotion_requires_owner_approval_rollback_and_matching_fingerprint():
    evidence = _evidence()
    evidence["promotion"]["owner_approved_100"] = False
    evidence["promotion"]["bm25_rollback_active"] = False
    evidence["promotion"]["config_fingerprint"] = "b" * 64
    result = validate_canary_closeout(evidence, expected_config_fingerprint=FINGERPRINT)
    assert {
        "promotion_owner_approval_missing",
        "bm25_rollback_not_active",
        "config_fingerprint_mismatch",
    }.issubset(result["failures"])


def test_closeout_rejects_raw_fields_and_secret_patterns():
    evidence = deepcopy(_evidence())
    evidence["closeout"]["raw_query"] = "private user input"
    evidence["closeout"]["note"] = "api_key=super-secret-value"
    result = validate_canary_closeout(
        evidence,
        expected_config_fingerprint=FINGERPRINT,
        policy=CloseoutPolicy(),
    )
    assert "raw_field_detected" in result["failures"]
    assert "secret_pattern_detected" in result["failures"]
