import copy
import hashlib
import json

import pytest

from tools.eval.prepare_gold100_query_disjoint import prepare, repair_072, verify_carried_cases


def put(root,name,data):
    (root/name).write_text(json.dumps(data),encoding='utf-8')


def test_072_quote_expands_condition_and_effect_without_changing_facts():
    text='4. Trong thời hạn 24 tháng condition mà chưa làm thì phải lập hồ sơ lại.\nTrong thời hạn 24 tháng second chưa làm thì phải lập hồ sơ lại.'
    case={'id':'pg100_072','source':{'text':text},'expected_answer':'Unchanged', 'required_facts':[{'text':'Condition','source_quote':'condition mà chưa làm'},{'text':'Second','source_quote':'second chưa làm'}]}
    result=repair_072(case)
    assert result['expected_answer']==case['expected_answer']
    assert [f['text'] for f in result['required_facts']]==['Condition','Second']
    assert all('thì phải lập hồ sơ' in f['source_quote'] for f in result['required_facts'])
    assert all(text[f['source_start']:f['source_end']]==f['source_quote'] for f in result['required_facts'])
    assert 'approved' not in case and result['approved'] is False


def test_prepare_carries_91_unchanged_and_marks_9_pending(tmp_path):
    root=tmp_path/'v3';root.mkdir();output=tmp_path/'demo'
    text='4. Trong thời hạn 24 tháng condition mà chưa làm thì phải lập hồ sơ lại.\nTrong thời hạn 24 tháng second chưa làm thì phải lập hồ sơ lại.'
    source={'text':text,'chunk_id':'DOC::dieu_1::a','split_family':'DOC::dieu_1','text_sha256':hashlib.sha256(text.encode()).hexdigest()}
    cases=[{'id':f'pg100_{i:03}','category':'procedure' if i<=20 else 'single_fact','source':copy.deepcopy(source),'question':f'Question{i}','expected_answer':'Same','required_facts':[{'text':'Samefact','source_quote':'condition mà chưa làm'}]} for i in range(1,101)]
    replace_ids={c['id'] for c in cases[:8]}
    rows=[{'case':c,'status':'rejected' if c['id'] in replace_ids|{'pg100_072'} else 'AI-reviewed source-relative', 'review':{'id':c['id'],'verdict':'pass','reasons':['Checked'],'missing_conditions':[]},'reviewer_provenance':{'provider':'Original reviewer'}} for c in cases]
    put(root,'gold100-review-adjudicated-report.json',{'rows':rows})
    corpus=tmp_path/'source-corpus.jsonl'
    corpus.write_text(json.dumps(source)+'\n',encoding='utf-8')
    corpus_hash=hashlib.sha256(corpus.read_bytes()).hexdigest()
    put(root,'draft-manifest.json',{'corpus_sha256':corpus_hash,'exclusion_inputs':{'history':'pinned'},'selected_families':['DOC::dieu_1']})
    proposal=tmp_path/'proposal.json'
    proposal.write_text(json.dumps({'corpus_sha256':corpus_hash,'proposals':[{'old_case_id':c['id'],'new_source':copy.deepcopy(source),'source_family_seen_in_historical':True} for c in cases[:8]]}),encoding='utf-8')
    manifest=prepare(root,proposal,output)
    actual=json.loads((output/'provisional-gold100.json').read_text(encoding='utf-8'))
    assert len({c['id'] for c in actual})==100
    for previous,current in zip(cases,actual):
        if previous['id'] not in replace_ids|{'pg100_072'}: assert previous==current
    assert manifest['source_independence_claimed'] is False
    assert manifest['split']=='query_disjoint_not_source_disjoint'
    assert len(manifest['pending_case_ids'])==9
    assert manifest['exclusion_inputs']=={'history':'pinned'}
    assert manifest['replacement_historical_overlap_count']==8
    carried=json.loads((output/'carry-review-results.json').read_text())['results']
    assert len(carried)==91
    original=next(c for c in cases if c['id']==carried[0]['response']['reviews'][0]['id'])
    assert carried[0]['original_case_sha256']==hashlib.sha256(json.dumps(original,sort_keys=True,ensure_ascii=False).encode()).hexdigest()
    assert len(json.loads((output/'author-jobs.json').read_text(encoding='utf-8')))==4
    jobs=json.loads((output/'author-jobs.json').read_text(encoding='utf-8'))
    assert all('previous_question' not in j['prompt'] and 'original_source' not in j['prompt'] for j in jobs)
    verify_carried_cases(output, actual)
    altered=copy.deepcopy(actual)
    next(c for c in altered if c['id']==original['id'])['question']='Changed'
    with pytest.raises(ValueError,match='carried_case_changed'):verify_carried_cases(output,altered)
    with pytest.raises(ValueError,match='immutable_output_exists'):prepare(root,proposal,output)
