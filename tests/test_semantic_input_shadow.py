"""Temp-only semantic phase stage contracts; no provider or frozen artifact edits."""
import copy
import hashlib
import json

import pytest

from tools.eval import semantic_input_shadow as mod


def save(path,data):path.write_text(json.dumps(data,ensure_ascii=False),encoding='utf-8')


def raw(question,query='Xe máy bốc đầu bị xử lý thế nào?'):
    return {'aspects':[{'id':'a1','origin_quote':question,'query':query}]}


@pytest.fixture
def phase(tmp_path,monkeypatch):
    root=tmp_path/'phase';gold=tmp_path/'gold';root.mkdir();gold.mkdir()
    monkeypatch.setattr(mod,'ROOT',root);monkeypatch.setattr(mod,'GOLD',gold)
    for name in ('dev.yaml','validation.yaml'):(gold/name).write_text('pinned test Gold bytes')
    (root/'PROTOCOL.md').write_text('No retries. No providers. Temporary test.')
    controls=[{'id':f'ctrl{i:02}','question':f'Câu {i}: Xe máy bốc đầu bị xử lý sao?',
        'proposal':raw(f'Câu {i}: Xe máy bốc đầu bị xử lý sao?',
            'Xe máy bốc đầu bị xử lý thế nào?' if i<12 else 'Ô tô bốc đầu bị xử lý thế nào?'),
        'expected_consistent':i<12,'label_explanation':'LABEL_SENTINEL',
        'expected_facts':'GOLD_FACT_SENTINEL'} for i in range(24)]
    save(root/'scope-controls.json',{'cases':controls})
    cases=[{'id':f'q{i:02}','question':f'Câu {i}: Xe máy bốc đầu bị xử lý sao?',
        'as_of_date':'2026-06-24','required_facts':'GOLD_FACT_SENTINEL',
        'relevant_chunk_ids':['GOLD_ID_SENTINEL'],'expected_answer':'GOLD_ANSWER_SENTINEL'} for i in range(90)]
    monkeypatch.setattr(mod,'load_cases',lambda paths:copy.deepcopy(cases))
    return root,gold,controls,cases


def envelopes(jobs,responses):
    return {'results':[{'id':j['id'],'ok':True,'prompt_sha256':hashlib.sha256(j['prompt'].encode()).hexdigest(),
        'response':responses[j['id']]} for j in jobs]}


def control_results(root,controls,mutate=None):
    jobs=mod.read(root/'control-jobs.json')
    records=envelopes(jobs,{c['id']:{'consistent':c['expected_consistent'],'reasons':['Input comparison checked.']} for c in controls})
    if mutate:mutate(records['results'])
    save(root/'control-results.json',records)


def passed_controls(phase):
    root,_,controls,_=phase
    mod.controls_prepare();control_results(root,controls)
    assert mod.controls_report()['gate_pass'] is True
    return root


def proposal_results(root,cases,mutate=None):
    jobs=mod.read(root/'proposal-jobs.json')
    data=envelopes(jobs,{c['id']:raw(c['question']) for c in cases})
    if mutate:mutate(data['results'])
    save(root/'proposal-results.json',data)


def review_results(root):
    jobs=mod.read(root/'review-jobs.json')
    save(root/'review-results.json',envelopes(jobs,{j['id']:{'consistent':True,'reasons':['Scope checked.']} for j in jobs}))


def test_control_and_proposal_prompts_exclude_labels_and_gold(phase):
    root,_,controls,_=phase
    assert mod.controls_prepare()['planned_controls']==24
    for job,c in zip(mod.read(root/'control-jobs.json'),controls):
        data=json.loads(job['prompt'].split('\n',1)[1])
        assert data=={'question':c['question'],'proposal':c['proposal']}
        assert 'LABEL_SENTINEL' not in job['prompt'] and 'GOLD_FACT_SENTINEL' not in job['prompt']
    control_results(root,controls);mod.controls_report();mod.proposals_prepare()
    for job in mod.read(root/'proposal-jobs.json'):
        assert set(json.loads(job['prompt'].split('\n',1)[1]))=={'question'}
        assert 'GOLD_' not in job['prompt']
    assert all(set(c)=={'id','question','as_of_date'} for c in mod.read(root/'inputs.json'))


@pytest.mark.parametrize('failure',['negative_accept','nine_positive','malformed','missing','wrong_prompt_hash'])
def test_strict_failed_control_gate_blocks_proposal_preparation(phase,failure):
    root,_,controls,_=phase
    mod.controls_prepare()
    def change(rows):
        if failure=='negative_accept':rows[12]['response']['consistent']=True
        if failure=='nine_positive':
            for row in rows[:3]:row['response']['consistent']=False
        if failure=='malformed':rows[0]['response']={'consistent':'unknown','reasons':['Unknown.']}
        if failure=='missing':rows.pop()
        if failure=='wrong_prompt_hash':rows[0]['prompt_sha256']='not-job-hash'
    control_results(root,controls,change)
    result=mod.controls_report()
    assert result['gate_pass'] is False and result['planned']==24
    with pytest.raises(ValueError,match='scope_control_gate_failed'):mod.proposals_prepare()
    assert not (root/'inputs.json').exists() and not (root/'proposal-jobs.json').exists()


@pytest.mark.parametrize('kind',['duplicate','unknown'])
def test_duplicate_or_unknown_control_records_block_reporting(phase,kind):
    root,_,controls,_=phase
    mod.controls_prepare()
    def change(rows):
        if kind=='duplicate':rows.append(copy.deepcopy(rows[0]))
        else:rows[0]['id']='not-a-control'
    control_results(root,controls,change)
    with pytest.raises(ValueError,match='duplicate_or_unknown'):mod.controls_report()
    assert not (root/'control-report.json').exists()


@pytest.mark.parametrize('name',['PROTOCOL.md','scope-controls.json','control-jobs.json'])
def test_frozen_input_or_protocol_drift_blocks_before_more_jobs(phase,name):
    root=passed_controls(phase)
    (root/name).write_text('drift')
    with pytest.raises(ValueError,match='frozen_source_drift'):mod.proposals_prepare()
    assert not (root/'proposal-jobs.json').exists()


def test_proposal_job_hash_drift_blocks_reviews(phase):
    root=passed_controls(phase);mod.proposals_prepare()
    (root/'proposal-jobs.json').write_text('[]')
    with pytest.raises(ValueError,match='proposal_input_drift'):mod.reviews_prepare()
    assert not (root/'review-jobs.json').exists()


@pytest.mark.parametrize('bad',['vehicle','schema','malformed','hash'])
def test_invalid_proposal_never_gets_review_job_and_retains_full90_fallback(phase,bad):
    root=passed_controls(phase);cases=phase[3];mod.proposals_prepare()
    def change(rows):
        if bad=='vehicle':rows[0]['response']=raw(cases[0]['question'],'Ô tô bốc đầu bị xử lý thế nào?')
        if bad=='schema':rows[0]['response']['aspects'][0]['source_id']='invented'
        if bad=='malformed':rows[0]['response']='not a JSON contract'
        if bad=='hash':rows[0]['prompt_sha256']='different'
    proposal_results(root,cases,change)
    result=mod.reviews_prepare()
    assert result=={'review_jobs':89,'deterministic_fallbacks':1}
    assert 'q00' not in {j['id'] for j in mod.read(root/'review-jobs.json')}
    review_results(root)
    result=mod.report()
    assert result['planned_queries']==90 and result['fallback_original']==1
    first=mod.read(root/'plans.json')['rows'][0]
    assert first['search_queries']==[cases[0]['question']] and first['review'] is None


def test_positive_review_cannot_be_injected_for_deterministically_invalid_case(phase):
    root=passed_controls(phase);cases=phase[3];mod.proposals_prepare()
    proposal_results(root,cases,lambda rows:rows[0].update(response=raw(cases[0]['question'],'Ô tô bốc đầu bị xử lý thế nào?')))
    mod.reviews_prepare();review_results(root)
    data=mod.read(root/'review-results.json')
    data['results'].append({'id':'q00','ok':True,'prompt_sha256':'fake',
        'response':{'consistent':True,'reasons':['Rescue invalid proposal.']}})
    save(root/'review-results.json',data)
    with pytest.raises(ValueError,match='duplicate_or_unknown'):mod.report()
    assert not (root/'plans.json').exists()


def test_immutable_stage_reexecution_cannot_overwrite_jobs(phase):
    root=passed_controls(phase);mod.proposals_prepare()
    previous=(root/'proposal-jobs.json').read_bytes()
    with pytest.raises(ValueError,match='immutable_output_exists'):mod.proposals_prepare()
    assert (root/'proposal-jobs.json').read_bytes()==previous


def test_review_provenance_drift_blocks_final_plan(phase):
    root=passed_controls(phase);mod.proposals_prepare();proposal_results(root,phase[3]);mod.reviews_prepare()
    review_results(root)
    (root/'proposals.json').write_text('[]')
    with pytest.raises(ValueError,match='review_input_drift'):mod.report()
    assert not (root/'plans.json').exists()
