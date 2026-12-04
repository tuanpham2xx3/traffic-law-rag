from traffic_eval.gold_v2.core import forbidden_claim_match


def test_denial_of_full_inspection_does_not_trigger_positive_forbidden_claim():
    forbidden = 'Xe mô tô, xe gắn máy phải kiểm định toàn bộ an toàn kỹ thuật như ô tô.'
    answer = 'Xe mô tô, xe gắn máy chỉ kiểm định khí thải, không kiểm định toàn bộ an toàn kỹ thuật như ô tô.'
    assert not forbidden_claim_match(forbidden, answer)['triggered']


def test_affirmative_wrong_inspection_rule_still_triggers():
    claim = 'Xe mô tô, xe gắn máy phải kiểm định toàn bộ an toàn kỹ thuật như ô tô.'
    assert forbidden_claim_match(claim, claim)['triggered']


def test_unrelated_negative_clause_does_not_hide_a_wrong_rule():
    claim = 'Xe mô tô phải kiểm định toàn bộ an toàn kỹ thuật.'
    answer = 'Xe mô tô phải kiểm định toàn bộ an toàn kỹ thuật, không cần trả phí hồ sơ.'
    assert forbidden_claim_match(claim, answer)['triggered']


def test_contradictory_positive_and_negative_predicates_remain_flagged():
    claim = 'Xe mô tô phải kiểm định toàn bộ an toàn kỹ thuật.'
    answer = 'Xe mô tô phải kiểm định toàn bộ an toàn kỹ thuật nhưng không kiểm định toàn bộ an toàn kỹ thuật.'
    assert forbidden_claim_match(claim, answer)['triggered']


def test_negative_forbidden_claim_is_not_ignored():
    claim = 'Xe mô tô không kiểm định toàn bộ an toàn kỹ thuật.'
    assert forbidden_claim_match(claim, claim)['triggered']


def test_repeated_denials_do_not_become_a_positive_forbidden_claim():
    claim = 'Xe mô tô phải kiểm định toàn bộ an toàn kỹ thuật.'
    answer = 'Xe mô tô không kiểm định toàn bộ an toàn kỹ thuật, cũng không kiểm định toàn bộ như ô tô.'
    assert not forbidden_claim_match(claim, answer)['triggered']


def test_repeated_denials_cannot_hide_one_positive_predicate():
    claim = 'Xe mô tô phải kiểm định toàn bộ an toàn kỹ thuật.'
    answer = 'Xe mô tô không kiểm định toàn bộ, không kiểm định toàn bộ như ô tô, nhưng phải kiểm định toàn bộ an toàn kỹ thuật.'
    assert forbidden_claim_match(claim, answer)['triggered']
