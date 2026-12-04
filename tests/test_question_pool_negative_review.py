from tools.data.question_pool_negative_review import adjudicate_negative


def test_negative_requires_zero_facts_strict_booleans_and_valid_indices():
    packet={'id':'x','required_facts':['f'],'fact_revision_sha256':'h'}
    verdict={'id':'x','support':'none','supported_fact_indices':[],'uncertain':False,'needs_external_context':False,'reason':'candidate supports none'}
    assert adjudicate_negative(packet,verdict)['verified_negative']
    assert not adjudicate_negative(packet,{**verdict,'uncertain':'false'})['schema_valid']
    assert not adjudicate_negative(packet,{**verdict,'supported_fact_indices':[True]})['schema_valid']
    assert not adjudicate_negative(packet,{**verdict,'support':'partial','supported_fact_indices':[0]})['verified_negative']


def test_negative_response_requires_same_fact_hash_and_request_prompt():
    import hashlib,json,pytest
    from tools.data.question_pool_negative_review import verify_response
    from tools.data.question_pool_campaign import digest
    from tools.data.verify_reranker_negatives import PROMPT
    p={'id':'x','query':'q','required_facts':['f'],'fact_revision_sha256':'fact','candidate_passage_visible':'visible'}
    batch=[p];prompt=PROMPT+json.dumps(batch,ensure_ascii=False)
    verdict={'id':'x','support':'none','supported_fact_indices':[],'uncertain':False,'needs_external_context':False,'reason':'zero facts'}
    request={'prompt':prompt,'prompt_sha256':hashlib.sha256(prompt.encode()).hexdigest(),'model':'m'}
    raw={'ok':True,'model':'m','response':{'verdicts':[verdict]}}
    entry={'packet_sha256':digest(p),'fact_revision_sha256':'fact','prompt_sha256':request['prompt_sha256'],'reviewer':'9router/m','verdict':verdict}
    assert verify_response(p,entry,raw,request,batch)['verified_negative']
    with pytest.raises(ValueError,match='negative_packet_fact_hash'):
        verify_response(p,{**entry,'fact_revision_sha256':'stale'},raw,request,batch)
    with pytest.raises(ValueError,match='negative_prompt_hash'):
        verify_response(p,entry,raw,{**request,'prompt':'changed'},batch)
