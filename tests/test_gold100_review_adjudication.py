import copy

import pytest

from tools.eval.report_production_gold100_review import aggregate


def fixture():
    cases=[{'id': f'c{i}', 'category':'out_of_scope', 'issues':[]} for i in range(2)]
    reviews=[{'id':c['id'],'verdict':'reject','reasons':['Original rejection'], 'missing_conditions':[]} for c in cases]
    payload={'results':[{'id':'review_1','ok':True,'response':{'reviews':reviews}}]}
    adjudications={'reviews':[{'id':c['id'],'verdict':'pass','reasons':['Independently checked scope'], 'missing_conditions':[]} for c in cases]}
    return cases,payload,adjudications


def test_explicit_overrides_preserve_original_reviews_and_answers():
    cases,payload,adjudications=fixture()
    before=copy.deepcopy((cases,payload))
    report=aggregate(cases,payload,'original.json',adjudications,{'sha256':'hash'})
    assert report['counts']=={'AI-reviewed source-relative':2}
    assert all(row['original_review']['verdict']=='reject' for row in report['rows'])
    assert report['rows'][0]['adjudication_provenance']['sha256']=='hash'
    assert (cases,payload)==before
    assert not report['source_relative_ai_review_complete'] # category/count gates remain


@pytest.mark.parametrize('fault,error', [('unknown','unknown_adjudication_id'),('duplicate','duplicate_adjudication_id'),('empty','invalid_adjudication_schema')])
def test_invalid_adjudications_fail_closed(fault,error):
    cases,payload,adjudications=fixture()
    if fault=='unknown': adjudications['reviews'][0]['id']='unknown'
    if fault=='duplicate': adjudications['reviews'].append(dict(adjudications['reviews'][0]))
    if fault=='empty': adjudications['reviews'][0]['reasons']=[]
    with pytest.raises(ValueError,match=error): aggregate(cases,payload,adjudications=adjudications)


def test_adjudication_does_not_bypass_source_or_mechanical_issues():
    cases,payload,adjudications=fixture()
    cases[0]['issues']=['mechanical_failure']
    cases[1]['category']='procedure'
    report=aggregate(cases,payload,adjudications=adjudications)
    assert report['counts']=={'rejected':2}
    assert 'answerable_missing_source' in report['rows'][1]['issues']
