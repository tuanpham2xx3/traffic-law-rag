from traffic_rag.runtime.conditional_contradiction_guard_v2 import apply_contradiction_guard
from test_conditional_contradiction_guard import SOURCE, CHUNK


def check(answer):
    return apply_contradiction_guard({'verdict':'passed','issues':[]},answer=answer,
                                     citations=['source'],admitted_chunks=[CHUNK])


def test_plain_inversion_still_rejected():
    assert check(SOURCE.replace('thì không được','thì được'))['verdict']=='rejected'


def test_quoted_or_disclaimed_inversion_is_not_unqualified_assertion():
    wrong=SOURCE.replace('thì không được','thì được')
    for answer in ('Không đúng khi nói: '+wrong, 'Nhận định sai: '+wrong,
                   'Bạn hỏi: “'+wrong+'” Tôi chưa kết luận.',
                   'Bạn hỏi: "'+wrong+'" Tôi chưa kết luận.'):
        report=check(answer)
        assert report['verdict']=='passed' and not report['conditional_contradiction_guard']['clashes']
        assert not report['conditional_contradiction_guard']['can_grant_pass']


def test_quoted_text_cannot_hide_a_separate_plain_inversion():
    wrong=SOURCE.replace('thì không được','thì được')
    assert check('Bạn hỏi: “có được không?”. '+wrong)['verdict']=='rejected'
