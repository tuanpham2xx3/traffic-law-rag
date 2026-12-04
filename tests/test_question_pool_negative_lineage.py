import pytest
from tools.data.question_pool_negative_lineage import verify_llm_negative


def test_raw_prompt_verdict_facts_and_visible_bytes_all_required():
    import json,hashlib
    from tools.data.verify_reranker_negatives import PROMPT
    packet={'id':'n','query':'q','required_facts':['f'],'candidate_doc_id':'D','candidate_passage_visible':'text'}
    prompt=PROMPT+json.dumps([packet],ensure_ascii=False)
    verdict={'id':'n','support':'none','supported_fact_indices':[],'uncertain':False,'needs_external_context':False,'reason':'zero facts'}
    request={'prompt':prompt,'prompt_sha256':hashlib.sha256(prompt.encode()).hexdigest(),'model':'m'}
    raw={'ok':True,'model':'m','response':{'verdicts':[verdict]}}
    negative={**packet,'verdict':verdict,'judge_provenance':{'prompt_sha256':request['prompt_sha256'],'model_requested':'m'}}
    assert verify_llm_negative({'query':'q','required_facts':[{'fact':'f','quote':'e'}]},negative,raw,request)['verified']
    negative['candidate_passage_visible']='changed'
    assert not verify_llm_negative({'query':'q','required_facts':[{'fact':'f','quote':'e'}]},negative,raw,request)['verified']
