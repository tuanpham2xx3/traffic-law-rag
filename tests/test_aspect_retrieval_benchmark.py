"""Isolated standalone benchmark tests; fake remote import aliases, no providers."""
import copy
import hashlib
import importlib.util
import json
from pathlib import Path
import sys
from types import ModuleType, SimpleNamespace

import pytest

from traffic_rag.runtime import aspect_allocation


def module(name,**attributes):
    m=ModuleType(name)
    for k,v in attributes.items():setattr(m,k,v)
    return m


@pytest.fixture
def isolated(tmp_path,monkeypatch):
    rows=[{'chunk_id':f'c{i}','text':f'Exact source body {i}.',
        'effective_date':'2025-01-01','effective_date_verified':False,
        'validity':{'status':'unverified'},'heading_chain':['Pinned source heading']} for i in range(5613)]
    cases=[{'id':f'q{i:02}','question':f'Câu {i}: Xe máy phạt gì và bị trừ điểm không?',
        'as_of_date':'2026-06-24','answerable':i<87,'relevant_chunk_ids':['c0'],
        'expected_answer':'GOLD_SENTINEL','required_facts':['GOLD_FACT_SENTINEL']} for i in range(90)]
    plans={'rows':[{'id':c['id'],'question':c['question'],'fallback_original':False,
        'plan':{'aspects':[{'origin_quote':'phạt gì'},{'origin_quote':'bị trừ điểm không?'}]},
        'search_queries':[c['question'],c['question']+'\nÝ cần tìm trong câu hỏi: phạt gì',
            c['question']+'\nÝ cần tìm trong câu hỏi: bị trừ điểm không?']} for c in cases]}
    chunks=tmp_path/'corpus.jsonl';chunks.write_text('\n'.join(json.dumps(r) for r in rows),encoding='utf-8')
    plan_path=tmp_path/'plans.json';plan_path.write_text(json.dumps(plans,ensure_ascii=False),encoding='utf-8')
    model_path=tmp_path/'model.onnx';model_path.write_bytes(b'mocked-model')
    state=SimpleNamespace(search_calls=[],rerank_calls=[],engines=[],pool_ids=[f'c{i}' for i in range(50)],
        cases=cases,rows=rows,plans=plans,corrupt_body=False)
    class Retriever:
        def __init__(self,config):
            self.config=config;self.chunks=copy.deepcopy(rows)
            self.chunks_by_id={r['chunk_id']:copy.deepcopy(r) for r in rows}
            if state.corrupt_body:self.chunks_by_id['c0']['text']='Changed body'
        def retrieve(self,query,query_date):
            state.search_calls.append({'query':query,'date':query_date})
            return {'candidate_pool_ids':state.pool_ids}
    def rerank(**kwargs):
        state.rerank_calls.append(kwargs)
        return ([{**r,'reranker_score':1.0} for r in kwargs['rows'][:kwargs['top_k']]],{'enabled':True})
    def engine(*args,**kwargs):
        state.engines.append((args,kwargs));return object()
    bench=module('benchmark_reranker_ab',score_ranking=lambda expected,actual,**kwargs:{'hit':bool(set(expected)&set(actual))},
        _summarize=lambda rows:{'count':len(rows)},_provenance=lambda args,config:{'mocked':True})
    monkeypatch.setitem(sys.modules,'aspect_allocation',aspect_allocation)
    monkeypatch.setitem(sys.modules,'benchmark_reranker_ab',bench)
    monkeypatch.setitem(sys.modules,'traffic_eval.gold_v2.core',module('traffic_eval.gold_v2.core',load_cases=lambda paths:state.cases))
    monkeypatch.setitem(sys.modules,'traffic_rag.runtime.retriever',module('traffic_rag.runtime.retriever',
        RuntimeRetriever=Retriever,RuntimeRetrieverConfig=lambda **kwargs:SimpleNamespace(**kwargs)))
    monkeypatch.setitem(sys.modules,'traffic_rag.runtime.onnx_reranker',module('traffic_rag.runtime.onnx_reranker',
        OnnxCrossEncoderReranker=engine,rerank_with_fallback=rerank))
    spec=importlib.util.spec_from_file_location('_isolated_aspect_benchmark',Path('tools/eval/aspect_retrieval_benchmark.py'))
    mod=importlib.util.module_from_spec(spec);spec.loader.exec_module(mod)
    args=SimpleNamespace(gold=[tmp_path/'gold.yaml'],chunks=chunks,model=model_path,plans=plan_path)
    def save_plans():plan_path.write_text(json.dumps(state.plans,ensure_ascii=False),encoding='utf-8')
    return mod,args,state,save_plans


def test_full90_original_first_shared_date_no_gold_query_or_rerank_inputs(isolated,capsys):
    mod,args,state,_=isolated
    result,sources=mod.run(args)
    assert len(state.search_calls)==270 and len(state.rerank_calls)==270
    for i,c in enumerate(state.cases):
        calls=state.search_calls[i*3:i*3+3]
        assert calls[0]['query']==c['question']
        assert all(x['query'].startswith(c['question']) and x['date']==c['as_of_date'] for x in calls)
        rankings=state.rerank_calls[i*3:i*3+3]
        assert all(x['query']==c['question'] for x in rankings)
        assert all(set(x['rows'][0])=={'chunk_id'} for x in rankings)
    assert 'GOLD_SENTINEL' not in repr(state.search_calls)+repr(state.rerank_calls)
    assert 'GOLD_FACT_SENTINEL' not in repr(state.search_calls)+repr(state.rerank_calls)
    assert result['planned_gold_cases']==90 and result['planned_answerable_with_relevant_ids']==87
    assert all(len(v)==87 for v in result['rows'].values())
    assert sources['provider_calls']==result['provider_calls']==0 and result['promoted'] is False
    original={r['chunk_id']:r for r in state.rows}
    for arm in sources['arms'].values():
        assert len(arm['cases'])==90
        for pack in arm['cases']:
            assert len(pack['retrieval']['candidate_pool_ids'])<=50
            assert len(pack['admitted_chunks'])<=20
            assert [r['chunk_id'] for r in pack['admitted_chunks']]==pack['retrieval']['retrieved_chunk_ids']
            assert all(r==original[r['chunk_id']] for r in pack['admitted_chunks'])
            assert all(pack['source_body_sha256'][r['chunk_id']]==hashlib.sha256(r['text'].encode()).hexdigest() for r in pack['admitted_chunks'])
            assert pack['semantic_coverage_verified'] is False
            assert not {'expected_answer','required_facts','relevant_chunk_ids','answerable'}&set(pack)


@pytest.mark.parametrize('change',['not_original_first','unknown_span','changed_actor'])
def test_unattested_search_channels_rejected_before_retrieval(isolated,change):
    mod,args,state,save=isolated
    p=state.plans['rows'][0]
    if change=='not_original_first':p['search_queries'][0]='Xe tải'
    if change=='unknown_span':p['search_queries'][1]=p['question']+'\nÝ cần tìm trong câu hỏi: invented law'
    if change=='changed_actor':p['search_queries'][1]=p['question'].replace('Xe máy','Xe tải')+'\nÝ cần tìm trong câu hỏi: phạt gì'
    save()
    with pytest.raises(ValueError,match='question_or_channel_drift|unattested_search_channel'):mod.run(args)
    assert state.search_calls==[] and state.rerank_calls==[]


def test_unknown_pool_identity_is_not_admitted(isolated):
    mod,args,state,_=isolated
    state.pool_ids=['GOLD_TARGET_NOT_IN_CORPUS']
    with pytest.raises(ValueError,match='unknown_pool_source'):mod.run(args)
    assert state.rerank_calls==[]


def test_baseline_pool_over50_rejected_not_silently_truncated(isolated):
    mod,args,state,_=isolated
    state.pool_ids=[f'c{i}' for i in range(51)]
    with pytest.raises(ValueError,match='candidate_pool_budget'):mod.run(args)
    assert state.rerank_calls==[]


def test_source_body_drift_blocks_neighbor_allocation(isolated):
    mod,args,state,_=isolated
    state.corrupt_body=True
    with pytest.raises(ValueError,match='source-attested'):mod.run(args)
    assert state.rerank_calls==[]


def test_corpus_inventory_mismatch_rejected_before_search(isolated):
    mod,args,state,_=isolated
    args.chunks.write_text(json.dumps(state.rows[0]),encoding='utf-8')
    with pytest.raises(ValueError,match='loaded_corpus_mismatch'):mod.run(args)
    assert state.search_calls==[]


def test_case_inventory_error_keeps_no_successful_subset(isolated):
    mod,args,state,_=isolated
    state.cases.pop()
    with pytest.raises(ValueError,match='case_inventory'):mod.run(args)
    assert state.search_calls==[]
