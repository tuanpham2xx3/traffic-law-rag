from tools.eval.benchmark_temporal_local import assess, run_suite


def case(status='starts_by_date'):
    return {'id':'temporal_001','question':'Luật có hiệu lực từ lúc nào?', 'as_of':'2025-01-01','expected_status':status,'source':{'chunk_id':'s','effective_date':'2025-01-01'},'required_facts':[{'text':'Ngày bắt đầu','source_quote':'có hiệu lực ngày 01/01/2025'}]}


def test_generic_unknown_does_not_pass_positive_date_case():
    result=assess(case(),{'status':'unknown','answer':'Chưa xác minh được','citations':[],'temporal_trace':{'current_applicability':'unknown'}},{'s':{'text':'có hiệu lực ngày 01/01/2025'}})
    assert not result['pass']
    assert result['wrong_active'] is False


def test_correct_quote_with_wrong_exception_date_still_fails():
    row=case();row['source']['effective_date']='2026-01-01'
    corpus={'s':{'text':'có hiệu lực ngày 01/01/2025'}}
    output={'status':'date_only','answer':'Theo nguồn','citations':[{'chunk_id':'s','quote':corpus['s']['text']}],'temporal_trace':{'queried_date':'2025-01-01','entries':[{'begins_on':'2025-01-01','queried_before_start':False,'sources':[{'source_id':'s'}]}]}}
    assert not assess(row,output,corpus)['pass']


def test_runtime_inputs_never_contain_gold_oracle_and_denominator_is_all_cases():
    calls=[]
    def service(query,as_of,chunks,corpus):
        calls.append((query,as_of,chunks,corpus))
        return {'status':'not_handled','answer':None,'citations':[],'temporal_trace':{}}
    corpus={'s':{'chunk_id':'s','text':'source-only'}}
    report=run_suite([case(),case('unknown_applicability')],corpus,mode='source_provided',service=service)
    assert report['total']==2 and report['passed']==0
    assert calls[0][2]==[corpus['s']]
    assert 'expected_status' not in calls[0][2][0]


def test_current_active_assertion_fails_unknown_control():
    output={'status':'active','answer':'Đang có hiệu lực','citations':[],'temporal_trace':{'current_applicability':'active'}}
    result=assess(case('unknown_applicability'),output,{})
    assert result['wrong_active'] and not result['pass']


def test_query_only_does_not_seed_gold_source_and_reports_exact_recall():
    calls=[]
    class Retriever:
        def retrieve(self,query,**kwargs):
            calls.append((query,kwargs))
            return {'retrieved_chunk_ids':['distractor'],'candidate_pool_ids':['distractor','s']}
    def service(query,as_of,chunks,corpus):
        assert [c['chunk_id'] for c in chunks]==['distractor']
        assert 'required_facts' not in chunks[0]
        return {'status':'not_handled','answer':None,'citations':[],'temporal_trace':{}}
    corpus={'s':{'chunk_id':'s','text':'source'},'distractor':{'chunk_id':'distractor','text':'other'}}
    result=run_suite([case()],corpus,'query_only',service,Retriever())
    assert calls[0][0]==case()['question']
    assert result['total']==1 and result['passed']==0
    assert result['exact_source_recall_at20']==0
    assert result['exact_source_recall_at50']==1
    assert result['retrieval_gate']=='DIAGNOSTIC_ONLY'


def test_query_only_retriever_failure_stays_in_denominator():
    class BrokenRetriever:
        def retrieve(self,*args,**kwargs):raise RuntimeError('broken')
    result=run_suite([case()],{'s':{'chunk_id':'s','text':'source'}},'query_only',retriever=BrokenRetriever())
    assert result['total']==1 and result['failed']==1
    assert result['rows'][0]['actual_status']=='runtime_error'
    assert result['exact_source_recall_at20']==0


def test_query_only_foreign_source_fails_closed():
    class ForeignRetriever:
        def retrieve(self,*args,**kwargs):return {'retrieved_chunk_ids':['foreign'],'candidate_pool_ids':[]}
    result=run_suite([case()],{'s':{'chunk_id':'s','text':'source'}},'query_only',retriever=ForeignRetriever())
    assert result['rows'][0]['actual_status']=='runtime_error'
    assert result['rows'][0]['retrieval']['runtime_seed_ids']==[]


def test_query_only_requires_retriever():
    import pytest
    with pytest.raises(ValueError,match='requires_runtime_retriever'):
        run_suite([case()],{},'query_only')
