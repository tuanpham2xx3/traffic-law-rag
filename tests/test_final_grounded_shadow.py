import copy
import json
from pathlib import Path

import pytest

from tools.eval import final_grounded_shadow as mod
from traffic_rag.runtime.proposition_review import digest
from traffic_rag.runtime.gemini import GeminiRuntimeError


def save(path,value):
    path.write_text(json.dumps(value,ensure_ascii=False),encoding='utf-8')


def fixture(tmp_path):
    chunk={'chunk_id':'c1','text':'Actor must satisfy condition P.','heading_chain':['Actor scope']}
    corpus=tmp_path/'corpus.jsonl'
    save(corpus,chunk)
    original={'cases':[{'id':f'q{i:02}','question':'What is condition for Actor?',
        'expected_answer':'GOLD_SENTINEL','expected_citation':'GOLD_ID_SENTINEL'} for i in range(90)]}
    src={'shadow_only':True,'promoted':False,'input_pins':{str(corpus):mod.sha(corpus)},
        'cases':[{'id':c['id'],'question':c['question'],'as_of_date':None,'trusted_context':[],
            'retrieval':{'retrieved_chunk_ids':['c1'],'candidate_pool_ids':['c1'],'ranked_chunks':[{'chunk_id':'c1','rank':1}]},
            'admitted_chunks':[copy.deepcopy(chunk)]} for c in original['cases']]}
    f,p=tmp_path/'fixture.json',tmp_path/'packs.json'
    save(f,original);save(p,src)
    return f,p,corpus,[f'q{i:02}' for i in range(10)]


def prepared(tmp_path):
    args=fixture(tmp_path)
    root=tmp_path/'run'
    assert mod.prepare(root,*args)=={'generation_jobs':90,'obligation_jobs':0,'preparation_errors':0}
    return root,args


def generations(root,bad=None):
    rows=[]
    for j in mod.read(root/'generation-jobs.json'):
        response={'answer':'Actor must satisfy condition P.','citations':['c1'],'disposition':'answer'}
        if bad and j['id']==bad:
            response={'answer':'Bad.','citations':['GOLD_ID_SENTINEL'],'disposition':'answer'}
        rows.append({'id':j['id'],'ok':True,'prompt_sha256':digest(j['prompt']),'response':response})
    save(root/'generation-results.json',{'results':rows})


def reviews(root):
    rows=[]
    for j in mod.read(root/'support-jobs.json'):
        rows.append({'id':j['id'],'ok':True,'prompt_sha256':digest(j['prompt']),
            'response':{'checks':[{'id':'p1','status':'supported','bindings':[{'chunk_id':'c1',
                'source_quote':'Actor must satisfy condition P.'}],'reason':'source supports written assertion'}]}})
    save(root/'support-results.json',{'results':rows})


def test_admission_must_be_ordered_top20_not_candidate_union(tmp_path):
    args=fixture(tmp_path)
    packs=mod.read(args[1])
    packs['cases'][0]['retrieval']['retrieved_chunk_ids']=[]
    save(args[1],packs)
    with pytest.raises(ValueError,match='admission_not_ordered_top20'):
        mod.prepare(tmp_path/'run',*args)


@pytest.mark.parametrize('name',['obligation-results.json','completeness-results.json'])
def test_unplanned_diagnostic_calls_cannot_be_hidden(tmp_path,name):
    root,_=prepared(tmp_path)
    generations(root)
    save(root/name,{'results':[{'id':'q00','ok':False}]})
    with pytest.raises(ValueError,match='unplanned_diagnostic_provider_calls'):
        mod.review_prepare(root)


def test_whole_partition_preserves_full_draft_budget():
    answer='A'*16000
    part=mod.partition(answer)
    assert part['segments'][0]['quote']==answer


def test_local_attestation_envelope_pins_immutable_remote_pack(tmp_path):
    f,p,c,ids=fixture(tmp_path)
    packs=mod.read(p);pins=packs.pop('input_pins');save(p,packs)
    envelope=tmp_path/'generation-source-packs-envelope-v1.json'
    save(envelope,{'source_pack_path':str(p),'source_pack_sha256':mod.sha(p),'input_pins':pins})
    root=tmp_path/'run'
    assert mod.prepare(root,f,p,c,ids)['generation_jobs']==90
    assert str(envelope) in mod.read(root/'manifest.json')['input_pins']


def test_no_gold_in_prompts_full_sources_headings_pinned_and_budget_correct(tmp_path):
    root,args=prepared(tmp_path)
    jobs=mod.read(root/'generation-jobs.json')
    assert len(jobs)==90 and mod.read(root/'obligation-jobs.json')==[]
    for j in jobs:
        assert 'GOLD_SENTINEL' not in j['prompt'] and 'GOLD_ID_SENTINEL' not in j['prompt']
        d=json.loads(j['prompt'].split('\n',1)[1])
        assert set(d)=={'question','trusted_context','as_of_date','allowed_citations','sources'}
        assert d['sources']['c1']=={'text':'Actor must satisfy condition P.','heading_chain':['Actor scope']}
    m=mod.read(root/'manifest.json')
    assert m['maximum_provider_attempts']==180 and m['iteration_prior_attempts']==315
    assert m['remaining_attempt_budget']==185 and m['unused_reserve']==5
    assert not m['full90_completeness_measured'] and m['repair_attempts']==m['retry_attempts']==0
    assert mod.read(root/'labels.json')[0]['expected_answer']=='GOLD_SENTINEL'
    mod.verify(root)
    with pytest.raises(ValueError,match='immutable_run_exists'):
        mod.prepare(root,*args)


def test_full_flow_preserves_all90_and_keeps_hardguard_separate(tmp_path,monkeypatch):
    root,args=prepared(tmp_path);generations(root);result=mod.review_prepare(root)
    assert result=={'drafts':90,'support_jobs':90,'completeness_jobs':0,'errors':0}
    reviews(root)
    monkeypatch.setattr(mod,'verify_claim_aware_answer',lambda **kwargs:{'verdict':'rejected'})
    summary=mod.report(root)
    assert summary=={'total':90,'generated':90,'support_evaluated':90,'completeness_evaluated':0,'provider_attempt_records':180}
    report=mod.read(root/'report.json')
    assert not report['may_override_guard'] and not report['promoted'] and not report['full90_completeness_measured']
    assert all(r['support']['supported_advisory'] and r['hard_verifier']['verdict']=='rejected' for r in report['rows'])
    assert all(not r['completeness_evaluated'] and not r['completeness_planned'] for r in report['rows'])
    with pytest.raises(ValueError,match='immutable_output_exists'):
        mod.report(root)


def test_missing_provider_records_and_bad_citation_keep_denominator(tmp_path,monkeypatch):
    root,args=prepared(tmp_path);generations(root,bad='q00')
    raw=mod.read(root/'generation-results.json');raw['results']=raw['results'][:-1];save(root/'generation-results.json',raw)
    assert mod.review_prepare(root)['drafts']==88
    save(root/'support-results.json',{'results':[]})
    monkeypatch.setattr(mod,'verify_claim_aware_answer',lambda **kwargs:{'verdict':'rejected'})
    summary=mod.report(root)
    assert summary['total']==90 and summary['generated']==88 and summary['support_evaluated']==0
    report=mod.read(root/'report.json')
    assert len(report['rows'])==90
    for cid in ('q00','q89'):
        assert next(r for r in report['rows'] if r['id']==cid)['disposition']=='technical_error'


@pytest.mark.parametrize('mutation',[
    lambda s:s['cases'][0]['admitted_chunks'][0].update(text='invented'),
    lambda s:s['cases'][0]['retrieval'].update(retrieved_chunk_ids=[],candidate_pool_ids=[]),
    lambda s:s['cases'][0].update(question='different'),
    lambda s:s['cases'][0].update(as_of_date={'expected_answer':'GOLD'}),
    lambda s:s.update(promoted=True),
    lambda s:s.update(input_pins={}),
    lambda s:s['cases'].pop(),
])
def test_source_pack_drift_blocks_before_run_creation(tmp_path,mutation):
    f,p,c,ids=fixture(tmp_path)
    src=mod.read(p);mutation(src);save(p,src)
    root=tmp_path/'run'
    with pytest.raises((ValueError,KeyError,TypeError)):
        mod.prepare(root,f,p,c,ids)
    assert not root.exists()


@pytest.mark.parametrize('ids', [['q00']*10,['q00']*9, [f'q{i:02}' for i in range(9)]+['unknown']])
def test_diagnostic_selection_requires10predeclared_unique_cases(tmp_path,ids):
    f,p,c,_=fixture(tmp_path)
    with pytest.raises(ValueError,match='predeclared10_contract'):
        mod.prepare(tmp_path/'run',f,p,c,ids)


def test_heading_context_or_corpus_changes_block_review(tmp_path):
    root,(f,p,c,ids)=prepared(tmp_path);generations(root)
    c.write_text(c.read_text(encoding='utf-8')+' ',encoding='utf-8')
    with pytest.raises(ValueError,match='input_pins_drift'):
        mod.review_prepare(root)


def test_generation_failures_not_retried_immutable_downstream(tmp_path):
    root,args=prepared(tmp_path);save(root/'generation-results.json',{'results':[]})
    assert mod.review_prepare(root)=={'drafts':0,'support_jobs':0,'completeness_jobs':0,'errors':90}
    with pytest.raises(ValueError,match='immutable_output_exists'):
        mod.review_prepare(root)


@pytest.mark.parametrize('changes',[
    {'disposition':'supported'}, {'disposition':[]}, {'answer':''},
    {'citations':['c1','c1']}, {'citations':['not-admitted']}, {'answer':'x'*16001},
    {'extra_gold':True},
])
def test_strict_generation_contract(changes):
    c={'admitted_chunks':[{'chunk_id':'c1','text':'source'}]}
    value={'answer':'text','citations':['c1'],'disposition':'answer'};value.update(changes)
    with pytest.raises((ValueError,GeminiRuntimeError)):
        mod.draft_result({'ok':True,'prompt_sha256':digest('prompt'),'response':value},'prompt',c)


def test_unknown_duplicate_provider_ids_rejected(tmp_path):
    root,args=prepared(tmp_path);generations(root)
    raw=mod.read(root/'generation-results.json');raw['results'].append(raw['results'][0]);save(root/'generation-results.json',raw)
    with pytest.raises(ValueError,match='duplicate_unknown_results'):
        mod.review_prepare(root)


def test_review_raw_drift_and_offline_verifier_error_never_waived(tmp_path,monkeypatch):
    root,args=prepared(tmp_path);generations(root);mod.review_prepare(root);reviews(root)
    def fail(**kwargs):
        raise RuntimeError('private unsafe text not to forward')
    monkeypatch.setattr(mod,'verify_claim_aware_answer',fail)
    mod.report(root)
    data=mod.read(root/'report.json')
    assert all(r['hard_verifier_error']=='offline_verifier_failed' for r in data['rows'])
    assert 'private unsafe text' not in (root/'report.json').read_text(encoding='utf-8')
