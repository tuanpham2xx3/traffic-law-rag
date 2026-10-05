import pytest


CONFIG = dict(schema_version='semantic-shadow-worker-v1', provider='FAKE', model='gemini-3.7-flash-medium', max_output_tokens=3072, timeout_seconds=60)


def test_character_estimate_cannot_authorize_dispatch():
    from tools.eval.calibrated_evidence_budget_v2 import dispatch_gate
    assert dispatch_gate({'character_estimate': 100, 'config': CONFIG})['dispatch_eligible'] is False


def test_usage_proof_requires_real_finite_nonnegative_usage():
    from tools.eval.calibrated_evidence_budget_v2 import measure_budget, BudgetError
    with pytest.raises(BudgetError):
        measure_budget([{'attempt_id': 'a', 'usage': None, 'elapsed_ms': 2}], config=CONFIG)
    with pytest.raises(BudgetError):
        measure_budget([{'attempt_id': 'a', 'usage': {'total_tokens': -1}, 'elapsed_ms': 2}], config=CONFIG)


def test_measure_budget_reports_worst_case_and_digest():
    from tools.eval.calibrated_evidence_budget_v2 import measure_budget, validate_budget_proof, dispatch_gate
    proof = measure_budget([
        {'attempt_id': 'a', 'usage': {'prompt_tokens': 10, 'completion_tokens': 20, 'total_tokens': 30}, 'elapsed_ms': 100},
        {'attempt_id': 'b', 'usage': {'prompt_tokens': 30, 'completion_tokens': 40, 'total_tokens': 70}, 'elapsed_ms': 200},
    ], config=CONFIG)
    validate_budget_proof(proof, expected_config=CONFIG, cap=500)
    assert proof['samples'] == 2 and proof['worst_case']['total_tokens'] == 70
    assert dispatch_gate(proof)['dispatch_eligible'] is False


def test_measure_budget_rejects_missing_and_inconsistent_totals_and_bool_usage():
    from tools.eval.calibrated_evidence_budget_v2 import measure_budget, BudgetError
    for usage in ({'prompt_tokens': 1}, {'prompt_tokens': 1, 'completion_tokens': 2, 'total_tokens': 99},
                  {'total_tokens': True}):
        with pytest.raises(BudgetError):
            measure_budget([{'attempt_id': 'a', 'usage': usage, 'elapsed_ms': 1}], config=CONFIG)


def test_completion_over_configured_cap_is_rejected():
    from tools.eval.calibrated_evidence_budget_v2 import measure_budget, validate_budget_proof, BudgetError
    proof = measure_budget([{'attempt_id': 'a', 'usage': {'prompt_tokens': 1, 'completion_tokens': 3073, 'total_tokens': 3074}, 'elapsed_ms': 1}], config=CONFIG)
    with pytest.raises(BudgetError, match='budget_output_cap'):
        validate_budget_proof(proof, expected_config=CONFIG, cap=500)


def test_self_hashed_tiny_ping_cannot_authorize_dispatch():
    from tools.eval.calibrated_evidence_budget_v2 import measure_budget, dispatch_gate
    proof = measure_budget([{'attempt_id': 'ping', 'usage': {'total_tokens': 1}, 'elapsed_ms': 1}], config=CONFIG)
    assert dispatch_gate(proof) == {'dispatch_eligible': False, 'reason': 'trusted_budget_contract_unavailable'}


def test_wrong_config_or_over_cap_proof_is_rejected():
    from tools.eval.calibrated_evidence_budget_v2 import measure_budget, validate_budget_proof, BudgetError
    proof = measure_budget([{'attempt_id': 'a', 'usage': {'total_tokens': 30}, 'elapsed_ms': 100}], config=CONFIG)
    with pytest.raises(BudgetError):
        validate_budget_proof(proof, expected_config=dict(CONFIG, model='other'), cap=500)
    with pytest.raises(BudgetError):
        validate_budget_proof(proof, expected_config=CONFIG, cap=0)
