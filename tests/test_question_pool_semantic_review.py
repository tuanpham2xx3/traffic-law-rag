import json
import pytest
from tools.data.question_pool_semantic_review import BoundedClient,prepare_packet,capture

class Encoding:
    sequence_ids=[0,1];offsets=[(0,1),(0,3)];ids=[1,2]
class Tokenizer:
    def no_padding(self):pass
    def enable_truncation(self,**kw):assert kw['max_length']==384
    def encode(self,q,p):return Encoding()

def fixture():
    row={'id':'q','row_sha256':'h','query':'Q','required_facts':[{'fact':'answer','quote':'abc'}]}
    binding={'id':'q','row_sha256':'h','disposition':'rebound','destinations':[{'passage':'abc','chunk_id':'c','source_revision_sha256':'s','canonical_family':'f','source_group':'g','split':'train'}]}
    return row,binding

def test_missing_answer_is_not_failure():
    r,b=fixture();p,e=prepare_packet(r,b,Tokenizer(),'t')
    assert not e and p['facts']==r['required_facts'] and p['train_admitted'] is False

def test_missing_passage_is_not_runtime_binding():
    r,b=fixture();b['destinations'][0].pop('passage')
    assert prepare_packet(r,b,Tokenizer(),'t')==(None,['runtime_passage_not_bound'])

def test_stale_binding_and_invalid_fact_fail_closed():
    r,b=fixture();b['row_sha256']='changed'
    with pytest.raises(ValueError,match='stale_source_binding'):prepare_packet(r,b,Tokenizer(),'t')
    b['row_sha256']='h';r['required_facts']=[{'fact':True,'quote':'abc'}]
    assert 'invalid_facts' in prepare_packet(r,b,Tokenizer(),'t')[1]

def test_probe_and_failure_limits_survive_restart(tmp_path):
    calls=[]
    def send(prompt,name):calls.append(name);return {'ok':False,'error':'HTTPError','detail':'HTTP Error 404: Not Found','model':'m'}
    for i in range(3):BoundedClient(tmp_path,'m',send).request('tiny',probe=True)
    with pytest.raises(RuntimeError,match='STOP_PROBE_LIMIT'):BoundedClient(tmp_path,'m',send).request('tiny',probe=True)
    with pytest.raises(RuntimeError,match='STOP_PROVIDER_THREE_FAILURES'):BoundedClient(tmp_path,'m',send).request('tiny')
    assert len(calls)==3

def test_interrupted_reservation_counts(tmp_path):
    c=BoundedClient(tmp_path,'m',lambda p,n: (_ for _ in ()).throw(RuntimeError('interrupted')))
    with pytest.raises(RuntimeError):c.request('tiny',True)
    assert len(list(tmp_path.glob('*.request.json')))==1
    assert json.loads(next(tmp_path.glob('*.request.json')).read_text())['probe'] is True

def test_strict_boolean_and_boolean_index_rejected():
    from tools.data.full_semantic_audit import adjudicate
    job={'id':'q','facts':[{'fact':'f','quote':'q'}],'negatives':[{'id':'n'}]}
    review={'id':'q','answerable':True,'complete':True,'scope_correct':True,'conditions_correct':True,'no_external_context':True,'facts_supported':[True],'reason':'specific','negatives':[{'id':'n','support':'none','supported_fact_indices':[],'uncertain':False,'needs_external_context':False,'reason':'unrelated'}]}
    assert adjudicate(job,review)['positive_pass']
    review['answerable']='false';assert not adjudicate(job,review)['schema_valid']
    review['answerable']=True;review['negatives'][0]['supported_fact_indices']=[False]
    assert not adjudicate(job,review)['schema_valid']

def test_verdict_requires_raw_and_revision():
    import hashlib
    from tools.data.question_pool_semantic_review import verify_review,PROMPT
    r,b=fixture();packet,_=prepare_packet(r,b,Tokenizer(),'t')
    verdict={'id':'q','answerable':True,'complete':True,'scope_correct':True,'conditions_correct':True,'no_external_context':True,'facts_supported':[True],'reason':'exact abc answers Q','negatives':[]}
    entry={'packet_sha256':packet['packet_sha256'],'fact_revision_sha256':packet['fact_revision_sha256'],'model':'m','reviewer':'real','verdict':verdict,'prompt_sha256':hashlib.sha256((PROMPT+json.dumps([packet],ensure_ascii=False)).encode()).hexdigest()}
    raw={'ok':True,'model':'m','response':{'reviews':[verdict]}}
    assert verify_review(packet,entry,raw)['positive_pass']
    entry['fact_revision_sha256']='old';assert not verify_review(packet,entry,raw)['positive_pass']

def test_false_accept_locks_entire_pilot():
    from tools.data.question_pool_semantic_review import independent_pilot_gate
    entries=[{'id':'q','packet_sha256':'p','decision':{'positive_pass':True}}]
    audit=[{'id':'q','packet_sha256':'p','reviewer':'Codex/root','reason':'missing subject','positive_pass':False}]
    gate=independent_pilot_gate(entries,audit)
    assert gate['wave_locked'] and gate['expand_audit_entire_pilot'] and gate['false_accept_ids']==['q']

def test_budget_counts_other_model_revisions(tmp_path):
    first=BoundedClient(tmp_path/'a','a',lambda p,n:{'ok':True,'model':'a'},budget_root=tmp_path)
    for i in range(3):first.request('tiny',True)
    second=BoundedClient(tmp_path/'b','b',lambda p,n:{'ok':True,'model':'b'},budget_root=tmp_path)
    with pytest.raises(RuntimeError,match='STOP_PROBE_LIMIT'):second.request('tiny',True)

def test_unknown_split_allows_content_review_not_train():
    r,b=fixture();b['destinations'][0]['source_group']=None;b['destinations'][0]['split']=None
    packet,errors=prepare_packet(r,b,Tokenizer(),'t')
    assert not errors and packet['unresolved_split_metadata'] and packet['train_admitted'] is False

def test_packet_integrity_detects_changed_query():
    from tools.data.question_pool_semantic_review import verify_packet_integrity
    r,b=fixture();p,_=prepare_packet(r,b,Tokenizer(),'t')
    assert verify_packet_integrity(p)
    p['query']='changed';assert not verify_packet_integrity(p)

def test_remaining_requires_real_gate_proofs(tmp_path,monkeypatch):
    from tools.data import question_pool_semantic_review as module
    gate=tmp_path/'gate.json';gate.write_text(json.dumps({'wave_locked':False}))
    monkeypatch.setattr(module,'remaining_preflight',lambda *args: ({'feasible':True},[],[]))
    with pytest.raises(ValueError,match='independent_gate_proof'):module.run_remaining(tmp_path,tmp_path/'bindings',tmp_path,gate)
    assert not list(tmp_path.rglob('*.request.json'))

def test_preflight_rejects_unsupported_batch_size(tmp_path):
    from tools.data.question_pool_semantic_review import remaining_preflight
    with pytest.raises(ValueError,match='batch_size'):remaining_preflight(tmp_path,tmp_path/'b',tmp_path,True)
    with pytest.raises(ValueError,match='batch_size'):remaining_preflight(tmp_path,tmp_path/'b',tmp_path,7)

def strict_verdict():
    return {'id':'q','answerable':True,'complete':True,'scope_correct':True,'conditions_correct':True,'no_external_context':True,'facts_supported':[True],'reason':'specific','negatives':[],'subject_scope_supported':True,'subject_evidence':[],'facts_concrete':[True],'complete_enumeration':True}

def test_strict_named_subject_requires_visible_evidence():
    from tools.data.question_pool_semantic_review import strict_adjudicate
    packet={'id':'q','facts':[{'fact':'f'}],'positive_visible':'Action only','negatives':[],'required_subjects':['Agency']}
    verdict=strict_verdict();verdict['subject_evidence']=[{'subject':'Agency','quote':'Agency performs action'}]
    assert not strict_adjudicate(packet,verdict)['positive_pass']

def test_strict_generic_fact_rejected_despite_exact_quote():
    from tools.data.question_pool_semantic_review import strict_adjudicate
    packet={'id':'q','facts':[{'fact':'requirements concerning goods','quote':'pack and restrain goods'}],'positive_visible':'pack and restrain goods','negatives':[]}
    verdict=strict_verdict();verdict['facts_concrete']=[False]
    assert not strict_adjudicate(packet,verdict)['positive_pass']

def test_slim_prompt_excludes_token_arrays_but_keeps_packet_hash():
    from tools.data.question_pool_semantic_review import slim_strict_packet
    r,b=fixture();packet,_=prepare_packet(r,b,Tokenizer(),'t');slim=slim_strict_packet(packet)
    assert slim['packet_sha256']==packet['packet_sha256']
    assert not {'pair_token_ids','sequence_ids','offsets'} & set(slim)

def test_new_stage_policy_carries_prior_reservations(tmp_path):
    BoundedClient(tmp_path/'old','m',lambda p,n:{'ok':True,'model':'m'},budget_root=tmp_path).request('old')
    policy={'request_limit':1,'token_reservation_limit':4000000,'authorization':'root bounded extension'}
    c=BoundedClient(tmp_path/'new','m',lambda p,n:{'ok':True,'model':'m'},budget_root=tmp_path,policy=policy)
    with pytest.raises(RuntimeError,match='STOP_BUDGET'):c.request('new')

def test_strict_absent_subject_can_be_valid_rejection_without_fake_quote():
    from tools.data.question_pool_semantic_review import strict_adjudicate
    packet={'id':'q','facts':[{'fact':'f'}],'positive_visible':'Action only','negatives':[],'required_subjects':['Agency']}
    verdict=strict_verdict();verdict['subject_scope_supported']=False;verdict['scope_correct']=False;verdict['subject_evidence']=[]
    assert strict_adjudicate(packet,verdict)['schema_valid']
    assert not strict_adjudicate(packet,verdict)['positive_pass']

def test_known_bad_acceptance_locks_strict_full_wave():
    from tools.data.question_pool_semantic_review import strict_regression_gate
    bad=[{'id':'q','packet_sha256':'p'}]
    assert strict_regression_gate([{'id':'q','packet_sha256':'p','decision':{'positive_pass':True}}],bad)['wave_locked']
    assert not strict_regression_gate([{'id':'q','packet_sha256':'p','decision':{'positive_pass':False}}],bad)['wave_locked']
    assert strict_regression_gate([],bad)['missing_regression_ids']==['q']

def test_strict_malformed_and_empty_positive_subject_evidence_fail_closed():
    from tools.data.question_pool_semantic_review import strict_adjudicate
    packet={'id':'q','facts':[{'fact':'f'}],'positive_visible':'Some subject performs action','negatives':[]}
    assert not strict_adjudicate(packet,None)['schema_valid']
    assert not strict_adjudicate(packet,strict_verdict())['positive_pass']

def test_subject_label_can_describe_but_required_authority_must_be_in_exact_quote():
    from tools.data.question_pool_semantic_review import strict_adjudicate
    packet={'id':'q','facts':[{'fact':'Concrete'}],'negatives':[],
            'positive_visible':'Agency regulates health and transport.','required_subjects':['Agency']}
    verdict=strict_verdict();verdict['subject_evidence']=[{'subject':'Regulator of health and transport','quote':'Agency regulates health and transport.'}]
    assert strict_adjudicate(packet,verdict)['positive_pass']
    packet['required_subjects']=['Other Agency']
    assert not strict_adjudicate(packet,verdict)['positive_pass']

def test_wire_receipts_are_not_extra_provider_failures(tmp_path):
    import json
    from tools.data.question_pool_semantic_review import BoundedClient
    (tmp_path/'api-001.json').write_text(json.dumps({'ok':False}),encoding='utf-8')
    for i in range(3):
        (tmp_path/f'api-{i}.wire.json').write_text(json.dumps({'choices':[]}),encoding='utf-8')
    client=BoundedClient(tmp_path,'model',send=lambda prompt,name:{'ok':True,'model':'model'})
    result,_=client.request('small prompt')
    assert result['ok'] is True
