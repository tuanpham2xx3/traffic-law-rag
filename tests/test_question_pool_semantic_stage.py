import pytest
from tools.data.question_pool_semantic_stage import account_semantics
from tools.data.question_pool_campaign import digest

def fixture():
    r={'id':'q','row_sha256':'row'}
    b={'id':'q','row_sha256':'row','disposition':'source_equal','source_binding_verified':True,'destinations':[{'canonical_family':'F','protected':False}]}
    p={'id':'q','row_sha256':'row','source_binding_sha256':digest(b),'packet_sha256':'packet','fact_revision_sha256':'fact'}
    a={'id':'q','packet_sha256':'packet','fact_revision_sha256':'fact','reviewer':'Codex /root/reviewer','positive_pass':False,'reason':'Specific missing actor.'}
    return [r],[b],[p],[a]

def test_verified_rejection_accounts_source_without_training_admission():
    out=account_semantics(*fixture())
    assert out[0]['semantic_disposition']=='quarantined_scope'
    assert out[0]['train_admitted'] is False

def test_supported_original_is_pending_labels_not_train():
    r,b,p,a=fixture();a[0]['positive_pass']=True
    assert account_semantics(r,b,p,a)[0]['semantic_disposition']=='supported_pending_labels_split'

@pytest.mark.parametrize('field,value',[('positive_pass','false'),('packet_sha256','stale'),('fact_revision_sha256','stale'),('reviewer',''),('reason','')])
def test_stale_or_forged_review_fails_closed(field,value):
    r,b,p,a=fixture();a[0][field]=value
    with pytest.raises(ValueError):account_semantics(r,b,p,a)

def test_incomplete_or_duplicate_independent_reviews_fail():
    r,b,p,a=fixture()
    with pytest.raises(ValueError):account_semantics(r,b,p,[])
    with pytest.raises(ValueError):account_semantics(r,b,p,a+a)

def test_changed_source_binding_is_not_semantically_recertified():
    r,b,p,a=fixture();b[0]['destinations'][0]['canonical_family']='OTHER'
    with pytest.raises(ValueError,match='source_packet'):account_semantics(r,b,p,a)

def test_string_source_boolean_and_protected_destination_fail():
    r,b,p,a=fixture();b[0]['source_binding_verified']='true';p[0]['source_binding_sha256']=digest(b[0])
    with pytest.raises(ValueError,match='source_eligibility'):account_semantics(r,b,p,a)
    r,b,p,a=fixture();b[0]['destinations'][0]['protected']=True;p[0]['source_binding_sha256']=digest(b[0])
    with pytest.raises(ValueError,match='source_eligibility'):account_semantics(r,b,p,a)
