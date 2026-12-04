import copy
import json
import pytest
from traffic_rag.runtime.answer_completeness import validate_obligations
from traffic_rag.runtime.evidence_bound_answer import validate_answer,generation_prompt
from traffic_rag.runtime.semantic_coverage import CoverageContractError

QUESTION='Xe máy vượt đèn đỏ và thiếu bảo hiểm thì sao?'
CHUNKS=[{'chunk_id':'law:red','text':'Xe máy vượt đèn đỏ bị phạt 4 triệu đồng.','heading_chain':['Xe máy']},
        {'chunk_id':'law:insurance','text':'Xe máy thiếu bảo hiểm bị phạt 200 nghìn đồng.'}]
LEDGER=validate_obligations({'obligations':[
    {'id':'o1','kind':'legal','request':'Vượt đèn đỏ','origin_id':'question','origin_quote':'vượt đèn đỏ'},
    {'id':'o2','kind':'legal','request':'Thiếu bảo hiểm','origin_id':'question','origin_quote':'thiếu bảo hiểm'}]},QUESTION,[])


def payload():
    return {'units':[{'obligation_id':f'o{i+1}','status':'answered','text':c['text'],
                      'bindings':[{'chunk_id':c['chunk_id'],'source_quote':c['text']}]} for i,c in enumerate(CHUNKS)]}


def check(p,**kw):
    args=dict(question=QUESTION,trusted_context=[],chunks=CHUNKS,ledger=LEDGER); args.update(kw)
    return validate_answer(p,**args)


def test_renderer_derives_citations_and_offsets_from_bound_sources():
    r=check(payload())
    assert r['citations']==['law:red','law:insurance']
    for unit,m in zip(r['units'],r['citation_mapping']):
        assert r['answer'][m['answer_start']:m['answer_end']]==unit['text']
    assert not r['semantic_support_verified'] and not r['may_override_guard'] and r['shadow_only']


@pytest.mark.parametrize('mutate',[
    lambda p:p['units'].pop(),lambda p:p['units'].reverse(),
    lambda p:p['units'][0].update(obligation_id='o2'),
    lambda p:p['units'][0].update(status='conversational'),
    lambda p:p['units'][0].update(bindings=[]),
    lambda p:p['units'][0].update(text='law:red says this'),
    lambda p:p['units'][0]['bindings'][0].update(chunk_id='outside'),
    lambda p:p['units'][0]['bindings'][0].update(source_quote='Invented source quote'),
    lambda p:p['units'][0]['bindings'][0].update(source_quote=' '),
    lambda p:p['units'][0]['bindings'].append(copy.deepcopy(p['units'][0]['bindings'][0])),
    lambda p:p['units'][0].update(status='limitation'),
    lambda p:p.update(answer='bypass renderer'),
    lambda p:p['units'][0].update(text='x'*2001),
])
def test_adversarial_contract_rejected(mutate):
    p=payload(); mutate(p)
    with pytest.raises(CoverageContractError):check(p)


def test_metadata_cannot_be_quoted_as_body():
    p=payload(); p['units'][0]['bindings'][0]['source_quote']='A legal heading only'
    chunks=copy.deepcopy(CHUNKS); chunks[0]['heading_chain']=['A legal heading only']
    with pytest.raises(CoverageContractError):check(p,chunks=chunks)


def test_explicit_limitation_does_not_drop_other_answer():
    p=payload(); p['units'][1].update(status='limitation',text='Chưa có nguồn đủ cho phần bảo hiểm.',bindings=[])
    r=check(p); assert r['citations']==['law:red'] and len(r['units'])==2


def test_unknown_ledger_and_query_drift_fail():
    ledger=copy.deepcopy(LEDGER); ledger['obligations'][0]['origin_quote']='Not in question'
    with pytest.raises(CoverageContractError):check(payload(),ledger=ledger)
    with pytest.raises(CoverageContractError):check(payload(),question=QUESTION+' khác')


def test_prompt_does_not_serialize_arbitrary_chunk_metadata():
    chunks=copy.deepcopy(CHUNKS); chunks[0]['expected_facts']=['GOLD SECRET']
    prompt=generation_prompt(QUESTION,[],chunks,LEDGER)
    assert 'GOLD SECRET' not in prompt and 'expected_facts' not in prompt


def test_admission_cap():
    chunks=[{'chunk_id':f's:{i}','text':'Text'} for i in range(21)]
    with pytest.raises(CoverageContractError):check(payload(),chunks=chunks)
