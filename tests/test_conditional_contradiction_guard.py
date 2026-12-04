import copy
from traffic_rag.runtime.conditional_contradiction_guard import contradictions, apply_contradiction_guard

SOURCE = 'Người có kết quả kiểm tra lý thuyết không đạt yêu cầu thì không được kiểm tra mô phỏng.'
CHUNK = {'chunk_id': 'source', 'text': SOURCE}


def test_exact_permission_inversion_detected():
    assert contradictions(SOURCE.replace('thì không được', 'thì được'), [CHUNK])
    assert not contradictions(SOURCE, [CHUNK])


def test_source_positive_answer_negative_detected():
    source = SOURCE.replace('thì không được', 'thì được')
    assert contradictions(SOURCE, [{'chunk_id': 'source', 'text': source}])


def test_different_condition_is_not_falsely_contradicted():
    answer = SOURCE.replace('không đạt yêu cầu thì không được', 'đạt yêu cầu thì được')
    assert not contradictions(answer, [CHUNK])


def test_dead_letter_exception_reversed():
    source = 'Trường hợp kết quả từ 21/25 điểm trở lên nhưng trả lời sai câu điểm liệt thì không đạt yêu cầu;'
    for new in ('thì đạt yêu cầu', 'thì vẫn đạt yêu cầu'):
        assert contradictions(source.replace('thì không đạt yêu cầu', new), [{'chunk_id': 'x', 'text': source}])


def test_guard_never_upgrades_and_ignores_uncited_sources():
    report = {'verdict': 'rejected', 'issues': [{'code': 'other'}]}
    before = copy.deepcopy(report)
    assert apply_contradiction_guard(report, answer=SOURCE, citations=['source'], admitted_chunks=[CHUNK])['verdict'] == 'rejected'
    assert report == before
    result = apply_contradiction_guard({'verdict': 'passed', 'issues': []},
                                       answer=SOURCE.replace('thì không được', 'thì được'),
                                       citations=[], admitted_chunks=[CHUNK])
    assert result['verdict'] == 'passed' and not result['conditional_contradiction_guard']['can_grant_pass']
