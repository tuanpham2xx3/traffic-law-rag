from tools.eval.referred_location_controls import fixtures, evaluate


def test_controls_are_exact_role_tests_not_legal_accuracy():
    cases = fixtures()
    assert len(cases) == 60 and len({c['id'] for c in cases}) == 60
    rows = [evaluate(c) for c in cases]
    assert sum(c['expected_target_resolved'] for c in cases) == 15
    assert all(r['matched'] for r in rows)
    assert all(not r['result']['may_override_guard'] for r in rows)
