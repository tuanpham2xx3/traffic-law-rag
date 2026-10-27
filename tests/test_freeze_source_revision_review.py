import pytest
from tools.data.coverage_campaign import digest
from tools.data.freeze_source_revision_review import compose_draft


def fixtures():
    p={'id':'q','query':'hoi','required_facts':[{'fact':'f','quote':'f'}],
       'passage':'f','positive_chunk_id':'c','source_group':'g'}
    p['fact_revision_sha256']=digest(p['required_facts'])
    scope={'q':{'admitted':True,'positive_sha256':digest(p)}}
    semantic=[{'id':'q','positive_sha256':digest(p),'semantic_novelty':True,
               'hard_gate':'verified_hard','hard_negative_ids':['n1'],
               'uncertain_pair_ids':[],'disputed_negative_ids':[],'review_job_ids':['j']}]
    ns=[{'id':f'n{i}','query_id':'q','query':'hoi','required_facts':['f'],
         'fact_revision_sha256':p['fact_revision_sha256'],'verified_negative':True,'label':0,
         'candidate_passage_visible':f'other{i}','candidate_chunk_id':f'c{i}',
         'verdict':{'support':'none','supported_fact_indices':[], 'uncertain':False,
                    'needs_external_context':False,'reason':'Different requested rule.'}} for i in [1,2]]
    return p,scope,semantic,ns


def test_silver_draft_never_claims_train_ready_or_manual_full_review():
    p,s,m,ns=fixtures()
    rows,negatives,quarantine=compose_draft([p],s,m,ns)
    assert len(rows)==1 and len(negatives)==2 and not quarantine
    assert rows[0]['train_admitted'] is False
    assert rows[0]['reviewer_type']=='Gemini_Silver'
    assert rows[0]['manual_full_review'] is False


def test_duplicate_negative_content_cannot_satisfy_two():
    p,s,m,ns=fixtures();ns[1]['candidate_passage_visible']=ns[0]['candidate_passage_visible']
    rows,_,q=compose_draft([p],s,m,ns)
    assert not rows and 'minimum2_distinct_verified_none_missing' in q[0]['reasons']


@pytest.mark.parametrize('field,value', [('semantic_novelty','true'),('hard_gate','negative_support_dispute'),
                                        ('disputed_negative_ids',['n1']),('uncertain_pair_ids',['d'])])
def test_unsafe_semantic_dispositions_are_excluded(field,value):
    p,s,m,ns=fixtures();m[0][field]=value
    assert not compose_draft([p],s,m,ns)[0]


def test_negative_of_other_fact_revision_is_not_reused():
    p,s,m,ns=fixtures();ns[0]['fact_revision_sha256']='stale'
    with pytest.raises(ValueError,match='negative_revision_mismatch'):compose_draft([p],s,m,ns)


def test_stale_semantic_verdict_is_fatal():
    p,s,m,ns=fixtures();m[0]['positive_sha256']='stale'
    with pytest.raises(ValueError,match='semantic_positive_revision_mismatch'):compose_draft([p],s,m,ns)


def test_scope_string_true_is_not_admission():
    p,s,m,ns=fixtures();s['q']['admitted']='true'
    assert not compose_draft([p],s,m,ns)[0]


def test_exemption_requires_real_reason():
    p,s,m,ns=fixtures();m[0]['hard_gate']='documented_exemption'
    m[0]['hard_exemption_reason']=''
    assert not compose_draft([p],s,m,ns)[0]


def test_freeze_output_cannot_escape_review_root(tmp_path):
    from tools.data.freeze_source_revision_review import run
    with pytest.raises(ValueError,match='freeze_output_must_stay_inside_review_root'):
        run(tmp_path/'review',tmp_path/'elsewhere')


def test_failed_raw_scope_never_writes_draft(tmp_path,monkeypatch):
    import tools.data.freeze_source_revision_review as freeze
    from tools.data import run_source_revision_review,coverage_scope_review
    monkeypatch.setattr(freeze,'verify_source_dependencies',lambda root:object())
    monkeypatch.setattr(run_source_revision_review,'configure',lambda root:None)
    monkeypatch.setattr(coverage_scope_review,'verify_scope',lambda root:(['scope_export_differs_from_raw'],{}))
    with pytest.raises(ValueError,match='raw_scope_integrity'):
        freeze.run(tmp_path)
    assert not (tmp_path/'freeze-v1').exists()
