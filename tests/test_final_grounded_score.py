import pytest

from tools.eval.final_grounded_score import score_rows


def case(id='q', answerable=True):
    return {'id':id, 'answerable':answerable, 'required_facts':[], 'expected_citations':['D::dieu_1::0001']}


def test_missing_answer_remains_denominator_and_not_refusal_success():
    rows = [{'id':'q', 'generated':False, 'support_evaluated':False}]
    result = score_rows(rows, [case()])
    assert result['planned_cases'] == result['answerable_denominator'] == 1
    assert result['required_fact_recall_heuristic'] == result['stable_citation_recall'] == 0
    assert result['release_decision'] != 'PASS'
    assert result['full90_completeness_measured'] is False


def test_stable_and_exact_identity_retained_separately():
    rows = [{'id':'q','generated':True,'support_evaluated':True,
             'support':{'supported_advisory':True}, 'hard_verifier':{'verdict':'rejected'},
             'draft':{'answer':'Một khẳng định.', 'citations':['D::dieu_1::9999'], 'generation_disposition_advisory':'answer'}}]
    result = score_rows(rows, [case()])
    assert result['stable_citation_recall'] == 1 and result['exact_citation_recall'] == 0
    assert result['supported_advisory_count'] == 1 and result['hard_verifier_passed_count'] == 0


def test_denominator_drift_rejected():
    with pytest.raises(ValueError, match='planned_denominator_mismatch'):
        score_rows([], [case()])
