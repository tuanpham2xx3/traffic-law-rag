import hashlib,json
import pytest
from tools.data.question_pool_campaign import digest
from tools.data.question_pool_semantic_review import slim_strict_packet
from tools.data.question_pool_semantic_finalize import revalidate_entry


def fixture():
    original={'id':'q','query':'What?','facts':[{'fact':'duty','quote':'Authority performs duty'}],'positive_visible':'Authority performs duty','source_context_for_scope_only':'Authority performs duty','fact_revision_sha256':'facts','negatives':[]}
    original['packet_sha256']=digest(original)
    p=slim_strict_packet(original,['Authority']);batch=[p];prompt='PROMPT\n'
    verdict={'id':'q','answerable':True,'complete':True,'facts_supported':[True],'scope_correct':True,'conditions_correct':True,'no_external_context':True,'reason':'exact evidence','negatives':[],'subject_scope_supported':True,'subject_evidence':[{'subject':'responsible body descriptive label','quote':'Authority performs duty'}],'facts_concrete':[True],'complete_enumeration':True}
    request={'model':'model','prompt':prompt+json.dumps(batch,ensure_ascii=False)};request['prompt_sha256']=hashlib.sha256(request['prompt'].encode()).hexdigest()
    raw={'ok':True,'model':'model','response':{'reviews':[verdict]}}
    entry={'id':'q','packet_sha256':p['packet_sha256'],'fact_revision_sha256':'facts','verdict':verdict,'prompt_sha256':request['prompt_sha256'],'batch_ids':['q'],'reviewer':'9router/model','decision':{'schema_valid':False,'positive_pass':False}}
    return original,p,batch,entry,raw,request,prompt


def test_reconstructs_raw_and_accepts_descriptive_subject_with_exact_authority_quote():
    result=revalidate_entry(*fixture())
    assert result['decision']['schema_valid'] is True
    assert result['decision']['positive_pass'] is True
    assert result['prior_decision']['positive_pass'] is False
    assert result['independent_review_pending'] is True


def test_descriptive_subject_does_not_replace_required_authority_inside_quote():
    args=list(fixture());args[1]['required_subjects']=['Missing Authority']
    args[5]['prompt']=args[6]+json.dumps(args[2],ensure_ascii=False)
    args[5]['prompt_sha256']=hashlib.sha256(args[5]['prompt'].encode()).hexdigest();args[3]['prompt_sha256']=args[5]['prompt_sha256']
    assert revalidate_entry(*args)['decision']['positive_pass'] is False


def test_wrong_raw_model_or_prompt_fails():
    args=list(fixture());args[4]['model']='other'
    with pytest.raises(ValueError,match='provider_provenance'):
        revalidate_entry(*args)
    args=list(fixture());args[5]['prompt']='different'
    with pytest.raises(ValueError,match='prompt_reconstruction'):
        revalidate_entry(*args)


def test_changed_packet_fact_or_raw_verdict_fails():
    args=list(fixture());args[3]['fact_revision_sha256']='old'
    with pytest.raises(ValueError,match='packet_fact_revision'):
        revalidate_entry(*args)
    args=list(fixture());args[4]['response']['reviews']=[{**args[3]['verdict'],'reason':'different'}]
    with pytest.raises(ValueError,match='raw_verdict'):
        revalidate_entry(*args)


def test_finalizer_refuses_partial_or_duplicate_full_reviews():
    from tools.data.question_pool_semantic_finalize import require_complete
    projections=[{'id':'a'},{'id':'b'}]
    with pytest.raises(ValueError,match='STOP_RESULTS_INCOMPLETE'):
        require_complete(projections,[{'id':'a'}],expected=2)
    with pytest.raises(ValueError,match='STOP_RESULTS_INCOMPLETE'):
        require_complete(projections,[{'id':'a'},{'id':'a'}],expected=2)


def test_subject_quote_must_be_exact_runtime_substring():
    args=list(fixture());verdict={**args[3]['verdict'],'subject_evidence':[{'subject':'Authority','quote':'Authority invents different duty'}]}
    args[3]['verdict']=verdict;args[4]['response']['reviews']=[verdict]
    result=revalidate_entry(*args)
    assert result['decision']['schema_valid'] is False
    assert result['decision']['positive_pass'] is False


def test_latest_valid_attempt_selection_preserves_new_negative_and_ignores_invalid():
    from tools.data.question_pool_semantic_finalize import select_current_attempt
    old={'decision':{'schema_valid':True,'positive_pass':True},'name':'old'}
    rejected={'decision':{'schema_valid':True,'positive_pass':False},'name':'negative'}
    invalid={'decision':{'schema_valid':False,'positive_pass':False},'name':'invalid'}
    assert select_current_attempt([old,rejected,invalid])['name']=='negative'
    assert select_current_attempt([invalid])['name']=='invalid'


def test_independent_receipt_adds_verified_packet_hashes_without_fake_model_provenance():
    from tools.data.question_pool_semantic_finalize import independent_receipt
    original=fixture()[0]
    result=independent_receipt(original,{'id':'q','positive_pass':True,'reason':'Read exact visible evidence'},reviewer='Codex /root',proof_path='root-review.json',proof_sha256='proof')
    assert result['packet_sha256']==original['packet_sha256']
    assert result['fact_revision_sha256']==original['fact_revision_sha256']
    assert result['reviewer']=='Codex /root'
    with pytest.raises(ValueError,match='independent_stale'):
        independent_receipt(original,{'id':'q','packet_sha256':'stale','positive_pass':True,'reason':'evidence'},reviewer='Codex /root',proof_path='p',proof_sha256='s')
