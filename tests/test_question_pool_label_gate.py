import pytest
from tools.data.question_pool_label_gate import current_negative
from tools.data.question_pool_campaign import digest

def fixture():
    p={'id':'q','query':'Query','facts':[{'fact':'Fact'}],'fact_revision_sha256':'f'}
    n={'id':'n','query':'Query','required_facts':['Fact'],'fact_revision_sha256':'f','candidate_passage_visible':'Other','packet_sha256':'p'}
    r={'id':'n','query_id':'q','query':'Query','required_facts':['Fact'],'fact_revision_sha256':'f','packet_sha256':'p','label':'negative','support':'none','supported_fact_indices':[],'uncertain':False,'needs_external_context':False,'reviewer':'Codex /root/worker','reason':'Other subject supports zero facts.'}
    return p,n,r

def test_current_negative_requires_same_fact_revision():
    p,n,r=fixture();assert current_negative(p,n,r)
    r['fact_revision_sha256']='old';assert not current_negative(p,n,r)

@pytest.mark.parametrize('field,value',[('uncertain','false'),('needs_external_context',True),('support','partial'),('supported_fact_indices',[True]),('reason','')])
def test_not_zero_fact_negative_cannot_pass(field,value):
    p,n,r=fixture();r[field]=value;assert not current_negative(p,n,r)
