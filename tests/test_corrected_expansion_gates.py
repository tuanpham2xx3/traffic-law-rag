from tools.data.run_corrected_expansion_gates import build_expansion_neighbors, check_veto, check_generation_ready
import pytest


class Tokenizer:
    def no_padding(self):pass
    def enable_truncation(self,**kw):pass
    def encode(self,q,p):
        class E:ids=[1];sequence_ids=[1];offsets=[(0,len(p))]
        return E()


def row(qid,query,group='g'):
    return {'id':qid,'query':query,'passage':'text','source_group':group,'required_facts':[{'fact':'f','quote':'text'}]}


def test_baseline_in_neighbors_but_not_review_targets():
    jobs=build_expansion_neighbors([row('new','phat vuot den do')],[row('old','vuot den do phat sao')],[],Tokenizer())
    assert jobs
    for j in jobs.values():
        assert {j['packet'][k]['kind'] for k in ('left','right')}=={'new','baseline'}


def test_baseline_id_collision_rejected():
    with pytest.raises(ValueError,match='id_collision'):
        build_expansion_neighbors([row('a','q')],[row('a','q')],[],Tokenizer())


def test_veto_is_preserved():
    assert [r['id'] for r in check_veto([row('a','q'),row('b','q')],{'a'})]==['b']


def test_pending_generation_blocked():
    with pytest.raises(ValueError,match='generation_incomplete'):
        check_generation_ready({'records':{'q':{'status':'author_pending'}}})
    check_generation_ready({'records':{'q':{'status':'quarantine'}}})


def test_request_preflight_blocks_before_api():
    from tools.data.run_corrected_expansion_gates import check_request_bound
    with pytest.raises(RuntimeError,match='REQUEST_PREFLIGHT'):
        check_request_bound({'reserved_or_sent_requests':90,'request_limit':100},11)
    check_request_bound({'reserved_or_sent_requests':90,'request_limit':100},10)


def test_merge_exact550_and_surplus_is_not_discarded():
    from tools.data.run_corrected_expansion_gates import select_target_rows
    baseline=[{'id':'b'+str(i)} for i in range(299)]
    additions=[{'id':'n'+str(i).zfill(3)} for i in range(260)]
    chosen,surplus=select_target_rows(baseline,additions)
    assert len(chosen)==550 and len(surplus)==9
    assert chosen[:299]==baseline
    assert {p['id'] for p in chosen}|{p['id'] for p in surplus}=={p['id'] for p in baseline+additions}


def test_merge_under_target_does_not_fabricate_rows():
    from tools.data.run_corrected_expansion_gates import select_target_rows
    chosen,surplus=select_target_rows([{'id':'b'}],[{'id':'n'}])
    assert len(chosen)==2 and not surplus


def test_merge_duplicate_id_rejected():
    from tools.data.run_corrected_expansion_gates import select_target_rows
    with pytest.raises(ValueError,match='merge_duplicate_ids'):
        select_target_rows([{'id':'a'}],[{'id':'a'}])


def test_merge_global_source_family_caps():
    from tools.data.run_corrected_expansion_gates import assert_global_caps
    with pytest.raises(ValueError,match='combined_source_or_family_cap'):
        assert_global_caps([{'positive_chunk_id':'D::dieu_1::x'}]*4)


def test_merged_partial_or_stale_fact_pair_is_rejected():
    from tools.data.run_corrected_expansion_gates import verify_merged_pair
    from tools.data.coverage_campaign import digest
    p=row('q','query')
    n={'query':p['query'],'required_facts':['f'],'fact_revision_sha256':digest(p['required_facts']),
       'verified_negative':True,'label':0,'verdict':{'support':'partial','supported_fact_indices':[0],
            'uncertain':False,'needs_external_context':False,'reason':'supports part'}}
    with pytest.raises(ValueError,match='not_verified_none'):verify_merged_pair(n,p)
    n['fact_revision_sha256']='old'
    with pytest.raises(ValueError,match='fact_revision_mismatch'):verify_merged_pair(n,p)
