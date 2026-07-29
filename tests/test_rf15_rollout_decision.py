from __future__ import annotations

import hashlib
import json
from dataclasses import FrozenInstanceError, replace

import pytest

from traffic_rag.runtime.rf15_rollout import (
    ELIGIBILITY_CONTRACT_BOUNDS,
    ELIGIBILITY_OUTSIDE_REVIEWED_SCOPE,
    ELIGIBILITY_PROTECTED_BYPASS,
    ELIGIBILITY_PROVIDER_BUDGET,
    REASON_CANARY_CANDIDATE,
    REASON_CANARY_CONTROL,
    REASON_INVALID_ASSIGNMENT_MATERIAL,
    REASON_INVALID_CONFIG,
    REASON_KILL_SWITCH,
    REASON_MODE_OFF,
    REASON_NOT_ELIGIBLE,
    REASON_SERVE_ELIGIBLE,
    REASON_SHADOW_ONLY,
    RESPONSE_PATH_CANDIDATE,
    RESPONSE_PATH_CONTROL,
    RF15_COHORT_BUCKETS,
    RF15CandidateEligibility,
    RF15DecisionContext,
    RF15Mode,
    RF15RolloutConfig,
    decide_rf15_rollout,
    derive_sticky_cohort,
)


ASSIGNMENT_SECRET = "rf15-assignment-secret-with-at-least-32-bytes"


def _owner(label: str) -> str:
    return hashlib.sha256(f"demo-owner:{label}".encode("utf-8")).hexdigest()


def _config(
    mode: RF15Mode | str,
    *,
    percent: float | None = None,
    kill_switch: bool = False,
    version: str = "rf15-release-a",
    step: str = "rf15:stage-a",
) -> RF15RolloutConfig:
    return RF15RolloutConfig.sealed(
        mode=mode,
        canary_percent=percent,
        kill_switch=kill_switch,
        config_version=version,
        rollout_step=step,
    )


def _eligible(**changes: bool) -> RF15CandidateEligibility:
    values = {
        "reviewed_scope": True,
        "protected_bypass": False,
        "planner_ready": True,
        "within_contract_bounds": True,
        "provider_budget_reserved": True,
    }
    values.update(changes)
    return RF15CandidateEligibility(**values)


def _decide(
    config: RF15RolloutConfig,
    *,
    eligibility: RF15CandidateEligibility | None = None,
    owner: str | None = None,
    secret: str | bytes = ASSIGNMENT_SECRET,
) -> RF15DecisionContext:
    return decide_rf15_rollout(
        config=config,
        eligibility=eligibility or _eligible(),
        owner_hmac=owner or _owner("default"),
        assignment_secret=secret,
    )


def test_off_mode_is_control_and_does_not_require_assignment_material() -> None:
    decision = decide_rf15_rollout(
        config=_config(RF15Mode.OFF),
        eligibility=_eligible(),
        owner_hmac="",
        assignment_secret=b"",
    )

    assert decision.effective_mode == RF15Mode.OFF
    assert decision.response_path == RESPONSE_PATH_CONTROL
    assert decision.control_assigned is True
    assert decision.candidate_assigned is False
    assert decision.run_rf15 is False
    assert decision.cohort_bucket is None
    assert decision.decision_reason == REASON_MODE_OFF


def test_shadow_runs_audit_work_but_keeps_control_response() -> None:
    decision = _decide(_config(RF15Mode.SHADOW))

    assert decision.effective_mode == RF15Mode.SHADOW
    assert decision.response_path == RESPONSE_PATH_CONTROL
    assert decision.run_shadow is True
    assert decision.run_rf15 is True
    assert decision.provider_calls_allowed is False
    assert decision.candidate_assigned is False
    assert decision.control_assigned is True
    assert decision.decision_reason == REASON_SHADOW_ONLY
    assert decision.cohort_bucket is not None


@pytest.mark.parametrize(
    ("percent", "candidate_assigned", "reason"),
    [
        (0.0, False, REASON_CANARY_CONTROL),
        (100.0, True, REASON_CANARY_CANDIDATE),
    ],
)
def test_canary_zero_and_100_percent_have_strict_boundaries(
    percent: float,
    candidate_assigned: bool,
    reason: str,
) -> None:
    decisions = [
        _decide(
            _config(RF15Mode.CANARY, percent=percent),
            owner=_owner(f"boundary-{index}"),
        )
        for index in range(64)
    ]

    assert {decision.candidate_assigned for decision in decisions} == {
        candidate_assigned
    }
    assert {decision.decision_reason for decision in decisions} == {reason}


def test_sticky_hmac_bucket_is_stable_across_percentage_ramp() -> None:
    owner = _owner("sticky")
    one_percent = _decide(
        _config(RF15Mode.CANARY, percent=1.0),
        owner=owner,
    )
    ten_percent = _decide(
        _config(RF15Mode.CANARY, percent=10.0),
        owner=owner,
    )
    repeated = _decide(
        _config(RF15Mode.CANARY, percent=10.0),
        owner=owner,
    )

    assert one_percent.cohort_bucket == ten_percent.cohort_bucket
    assert ten_percent.cohort_bucket == repeated.cohort_bucket
    assert one_percent.cohort_subject_hmac == ten_percent.cohort_subject_hmac
    assert one_percent.cohort_subject_hmac != owner
    assert not one_percent.candidate_assigned or ten_percent.candidate_assigned


def test_rollout_step_and_secret_domain_separate_the_cohort() -> None:
    owner = _owner("domain-separation")
    first = derive_sticky_cohort(
        owner_hmac=owner,
        assignment_secret=ASSIGNMENT_SECRET,
        config_version="rf15-release-a",
        rollout_step="rf15:stage-a",
    )
    next_step = derive_sticky_cohort(
        owner_hmac=owner,
        assignment_secret=ASSIGNMENT_SECRET,
        config_version="rf15-release-a",
        rollout_step="rf15:stage-b",
    )
    next_secret = derive_sticky_cohort(
        owner_hmac=owner,
        assignment_secret=f"{ASSIGNMENT_SECRET}-rotated",
        config_version="rf15-release-a",
        rollout_step="rf15:stage-a",
    )

    assert 0 <= first.bucket < RF15_COHORT_BUCKETS
    assert first.subject_hmac != next_step.subject_hmac
    assert first.subject_hmac != next_secret.subject_hmac


def test_serve_selects_candidate_only_for_reviewed_eligible_scope() -> None:
    served = _decide(_config(RF15Mode.SERVE))
    outside_scope = _decide(
        _config(RF15Mode.SERVE),
        eligibility=_eligible(reviewed_scope=False),
    )
    protected = _decide(
        _config(RF15Mode.SERVE),
        eligibility=_eligible(protected_bypass=True),
    )

    assert served.response_path == RESPONSE_PATH_CANDIDATE
    assert served.candidate_assigned is True
    assert served.provider_calls_allowed is True
    assert served.decision_reason == REASON_SERVE_ELIGIBLE

    assert outside_scope.response_path == RESPONSE_PATH_CONTROL
    assert outside_scope.decision_reason == REASON_NOT_ELIGIBLE
    assert outside_scope.eligibility_reasons == (
        ELIGIBILITY_OUTSIDE_REVIEWED_SCOPE,
    )

    assert protected.response_path == RESPONSE_PATH_CONTROL
    assert protected.decision_reason == REASON_NOT_ELIGIBLE
    assert protected.eligibility_reasons == (ELIGIBILITY_PROTECTED_BYPASS,)


def test_contract_and_budget_guards_fail_to_control_before_candidate_work() -> None:
    decision = _decide(
        _config(RF15Mode.SERVE),
        eligibility=_eligible(
            within_contract_bounds=False,
            provider_budget_reserved=False,
        ),
    )

    assert decision.response_path == RESPONSE_PATH_CONTROL
    assert decision.run_rf15 is False
    assert decision.candidate_eligible is False
    assert decision.eligibility_reasons == (
        ELIGIBILITY_CONTRACT_BOUNDS,
        ELIGIBILITY_PROVIDER_BUDGET,
    )


def test_kill_switch_wins_even_when_remaining_config_is_invalid() -> None:
    config = RF15RolloutConfig(
        mode="broken",
        canary_percent=999.0,
        kill_switch=True,
        config_version="bad version",
        rollout_step="",
        config_fingerprint="not-a-fingerprint",
    )
    decision = decide_rf15_rollout(
        config=config,
        eligibility=_eligible(),
        owner_hmac="raw owner is never evaluated",
        assignment_secret=b"",
    )

    assert decision.effective_mode == RF15Mode.OFF
    assert decision.response_path == RESPONSE_PATH_CONTROL
    assert decision.kill_switch_active is True
    assert decision.decision_reason == REASON_KILL_SWITCH
    assert decision.config_errors
    assert decision.assignment_error is None


def test_fingerprint_mismatch_fails_closed_without_assignment() -> None:
    sealed = _config(RF15Mode.CANARY, percent=5.0)
    torn = replace(sealed, canary_percent=10.0)

    decision = _decide(torn)

    assert "config_fingerprint_mismatch" in torn.validation_errors
    assert decision.effective_mode == RF15Mode.OFF
    assert decision.response_path == RESPONSE_PATH_CONTROL
    assert decision.decision_reason == REASON_INVALID_CONFIG
    assert decision.cohort_bucket is None


@pytest.mark.parametrize(
    "config",
    [
        RF15RolloutConfig.sealed(
            mode=RF15Mode.SHADOW,
            canary_percent=1.0,
            config_version="rf15-release-a",
            rollout_step="rf15:shadow",
        ),
        RF15RolloutConfig.sealed(
            mode=RF15Mode.SERVE,
            canary_percent=10.0,
            config_version="rf15-release-a",
            rollout_step="rf15:serve",
        ),
        RF15RolloutConfig.sealed(
            mode=RF15Mode.CANARY,
            canary_percent=101.0,
            config_version="rf15-release-a",
            rollout_step="rf15:canary",
        ),
    ],
)
def test_mode_percent_contract_errors_fail_closed(
    config: RF15RolloutConfig,
) -> None:
    decision = _decide(config)

    assert config.validation_errors
    assert decision.effective_mode == RF15Mode.OFF
    assert decision.decision_reason == REASON_INVALID_CONFIG
    assert decision.candidate_assigned is False


@pytest.mark.parametrize(
    ("owner", "secret", "error"),
    [
        ("203.0.113.9", ASSIGNMENT_SECRET, "owner_hmac_invalid"),
        (_owner("short-secret"), "short", "assignment_secret_too_short"),
        (_owner("bad-secret-type"), 123, "assignment_secret_invalid"),
    ],
)
def test_invalid_assignment_material_fails_closed_with_safe_error_code(
    owner: str,
    secret: object,
    error: str,
) -> None:
    decision = decide_rf15_rollout(
        config=_config(RF15Mode.CANARY, percent=100.0),
        eligibility=_eligible(),
        owner_hmac=owner,
        assignment_secret=secret,  # type: ignore[arg-type]
    )

    assert decision.effective_mode == RF15Mode.OFF
    assert decision.response_path == RESPONSE_PATH_CONTROL
    assert decision.decision_reason == REASON_INVALID_ASSIGNMENT_MATERIAL
    assert decision.assignment_error == error
    assert owner not in repr(decision)


def test_context_is_frozen_and_safe_serialization_has_no_raw_inputs() -> None:
    owner = _owner("privacy")
    decision = _decide(
        _config(RF15Mode.CANARY, percent=100.0),
        owner=owner,
    )
    rendered = json.dumps(decision.to_safe_dict(), sort_keys=True)

    assert owner not in repr(decision)
    assert owner not in rendered
    assert ASSIGNMENT_SECRET not in repr(decision)
    assert ASSIGNMENT_SECRET not in rendered
    assert decision.cohort_subject_hmac in rendered
    assert "owner_hmac" not in decision.to_safe_dict()
    assert "assignment_secret" not in decision.to_safe_dict()

    with pytest.raises(FrozenInstanceError):
        decision.candidate_assigned = False  # type: ignore[misc]


def test_invalid_unicode_secret_returns_only_an_allowlisted_error_code() -> None:
    secret = f"{ASSIGNMENT_SECRET}\ud800"
    decision = _decide(
        _config(RF15Mode.CANARY, percent=100.0),
        secret=secret,
    )

    assert decision.assignment_error == "assignment_secret_invalid"
    assert ASSIGNMENT_SECRET not in repr(decision)
    assert ASSIGNMENT_SECRET not in json.dumps(decision.to_safe_dict())


def test_eligibility_contract_rejects_truthy_non_booleans() -> None:
    with pytest.raises(ValueError, match="must be booleans"):
        RF15CandidateEligibility(reviewed_scope=1)  # type: ignore[arg-type]
