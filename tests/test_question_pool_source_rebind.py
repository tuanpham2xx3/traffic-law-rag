import pytest
from tools.data.question_pool_source_rebind import bind_source


def chunk(cid,article,text='evidence 100 đồng'):
    return {'chunk_id':cid,'doc_id':'D','article_path':{'article':article},'text':text,'heading_chain':[article],'page_start':1}


def inputs():
    old=chunk('D::dieu_42::1','Điều 42')
    new=chunk('D::dieu_45::1','Điều 45')
    row={'id':'q','row_sha256':'r','query':'question','required_facts':[{'fact':'fact','quote':'100 đồng'}], 'source_chunk_id':old['chunk_id'],'passage':'evidence 100 đồng','source_family_claim':'D::dieu_42','selected_revision':{},'current_admitted_membership_verified':False}
    raw={'source':{'chunk_id':old['chunk_id'],'text':old['text']}}
    mapping={old['chunk_id']:{'new_ids':[new['chunk_id']],'status':'exact_body_metadata_changed'}}
    split={new['chunk_id']:{'canonical_family':'D::dieu_45','split':'train','component_id':'group45'}}
    return row,raw,[old],[new],mapping,split


def test_corrected_inline_heading_uses_containing_article_and_gold_registry():
    result=bind_source(*inputs(),gold_families={'D::dieu_45'})
    assert result['disposition']=='protected'
    assert result['destinations'][0]['canonical_family']=='D::dieu_45'
    assert result['source_eligibility']=='protected_not_train'
    assert result['old_source']['family_claim']=='D::dieu_42'


def test_missing_gold_registry_fails_closed():
    with pytest.raises(ValueError,match='gold_registry_missing'):
        bind_source(*inputs(),gold_families=None)


def test_matching_id_without_source_bytes_does_not_bind():
    args=list(inputs());args[1]={'source':{'chunk_id':args[0]['source_chunk_id'],'text':'different 200 đồng'}}
    result=bind_source(*args,gold_families=set())
    assert result['disposition']=='unmatched'
    assert result['destinations']==[]


def test_mixed_family_exact_body_is_ambiguous_and_preserves_protection():
    args=list(inputs());second=chunk('D::dieu_46::1','Điều 46');args[3].append(second)
    args[4]['D::dieu_42::1']['new_ids'].append(second['chunk_id'])
    result=bind_source(*args,gold_families={'D::dieu_46'})
    assert result['disposition']=='ambiguous'
    assert result['protected_families']==['D::dieu_46']
    assert result['source_eligibility']=='quarantined_source'


def test_retained_admission_is_not_recertified():
    args=list(inputs());args[0]['current_admitted_membership_verified']=True
    result=bind_source(*args,gold_families=set())
    assert result['retained_current_train_not_recertified'] is True
    assert result['semantic_protocol_recertified'] is False
    assert result['disposition']=='rebound'


def test_quote_diagnostics_preserve_amount_difference():
    args=list(inputs());args[0]['required_facts']=[{'fact':'bad','quote':'1000 đồng'}]
    result=bind_source(*args,gold_families=set())
    assert result['destinations'][0]['quote_diagnostics'][0]['exact_substring'] is False


def test_manifest_verifier_rejects_tampered_source(tmp_path):
    import json,hashlib
    from tools.data.question_pool_source_rebind import verify_manifest
    p=tmp_path/'source.txt';p.write_text('first')
    (tmp_path/'manifest.json').write_text(json.dumps({'outputs':{'source.txt':hashlib.sha256(p.read_bytes()).hexdigest()}}))
    assert verify_manifest(tmp_path,tmp_path)==[]
    p.write_text('changed')
    assert verify_manifest(tmp_path,tmp_path)==['outputs:source.txt']


def test_runtime_does_not_include_unverified_heading_metadata():
    args=list(inputs());args[3][0]['heading_chain']=['unverified subject']
    result=bind_source(*args,gold_families=set())
    assert result['destinations'][0]['passage']=='evidence 100 đồng'
    assert result['destinations'][0]['scope_context_unverified_not_runtime']==['unverified subject']


def test_unmapped_old_body_resolves_exact_contained_current_body_not_query_keywords():
    args=list(inputs());args[2][0]['text']='evidence 100 đồng'+' a'*50+'\nCHAPTER NEXT'
    args[1]['source']['text']=args[2][0]['text'];args[3][0]['text']='evidence 100 đồng'+' a'*50
    args[4]['D::dieu_42::1']['new_ids']=[]
    result=bind_source(*args,gold_families=set())
    assert result['disposition']=='rebound'
    assert result['destinations'][0]['chunk_id']=='D::dieu_45::1'


def test_supplementary_admitted_boundary_requires_source_hash_and_real_article(tmp_path):
    import hashlib
    from tools.data.question_pool_source_rebind import admitted_boundary
    p=tmp_path/'source.md';p.write_text('## Điều 45. Title\n\nevidence 100 đồng',encoding='utf8')
    positive={'chunk_id':'D::dieu_45::boundary_repair_v1::1','canonical_family':'D::dieu_45','source_md':str(p),'source_revision_sha256':hashlib.sha256(p.read_bytes()).hexdigest(),'passage':'Điều 45. Title\nevidence 100 đồng'}
    assert admitted_boundary({'train_admitted':True,'positive':positive})['article_path']['article']=='Điều 45'
    positive['source_revision_sha256']='bad'
    with pytest.raises(ValueError,match='boundary_source_hash'):
        admitted_boundary({'train_admitted':True,'positive':positive})


def test_mapping_evidence_order_is_stable_for_repeated_source_bodies():
    args=list(inputs());old2=chunk('D::dieu_41::1','Điều 41');args[2].append(old2)
    args[4][old2['chunk_id']]={'new_ids':['D::dieu_45::1'],'status':'exact_body_metadata_changed'}
    first=bind_source(*args,gold_families=set())
    args[2].reverse()
    second=bind_source(*args,gold_families=set())
    assert first['mapping_evidence']==second['mapping_evidence']
