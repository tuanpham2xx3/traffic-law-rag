import copy
import pytest
from tools.eval.recover_temporal_relation_review import adjudicate_trailing_space


def fixture():
    relation = {'quote': 'Exact clause;','target_doc':'TT-79','conditions':['exception']}
    row = {'id':'a','approved':False,'issues':['relation_target_or_conditions_mismatch'],
        'source_chunk_id':'a','review':{'verdict':'pass','reasons':['PDF matched'],
        'relations':[dict(relation,quote='Exact clause; ')]}}
    return {'rows':[row]},[{'id':'a','expected_relation':relation}]


def test_representation_adjudication_keeps_raw_and_exact_source():
    report,selection=fixture()
    original=copy.deepcopy(report)
    result=adjudicate_trailing_space(report,selection)
    assert report==original
    assert result['rows'][0]['review']['relations']==[selection[0]['expected_relation']]
    assert result['rows'][0]['raw_review_before_codex_adjudication']['relations'][0]['quote'].endswith(' ')
    assert result['codex_adjudication']['current_law_certified'] is False


@pytest.mark.parametrize('field,value',[('quote','Wrong clause; '),('target_doc','TT-24'),('conditions',[])])
def test_substantive_difference_cannot_be_normalized(field,value):
    report,selection=fixture()
    report['rows'][0]['review']['relations'][0][field]=value
    with pytest.raises(ValueError,match='not_trailing_whitespace_only'):
        adjudicate_trailing_space(report,selection)
