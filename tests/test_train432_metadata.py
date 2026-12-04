"""Metadata checks must detect content corruption, invented provenance and stale inputs."""
import copy
import importlib
import pytest


def module():
    return importlib.import_module('tools.data.train432_normalize_metadata')


def record():
    return {'id':'q1','query':'Question','canonical_family':'DOC::dieu_1',
            'topic':'road_infrastructure','required_facts':['Fact'],
            'candidates':[{'label':'positive','passage':'Fact'},
                          {'label':'negative','passage':'Other','mining_kind':'hard_diagnostic'}]}


def test_normalization_preserves_original_content_and_does_not_mutate():
    m=module(); original=record(); before=copy.deepcopy(original)
    normalized,ledger=m.normalize_record(original,m.TAXONOMY)
    assert original==before
    assert m.original_record(normalized)==before
    assert ledger and normalized['_pretrain']['topic']=='road_infrastructure'


def test_missing_topic_and_unproven_hardness_remain_explicit_unknown():
    m=module(); q=record();q.pop('topic')
    normalized,_=m.normalize_record(q,m.TAXONOMY)
    assert normalized['_pretrain']['topic']=='unknown'
    assert normalized['_pretrain']['topic_review_status']=='NEEDS_CONTENT_REVIEW'
    assert normalized['_pretrain']['candidates'][1]['hardness']=='unknown'
    assert normalized['_pretrain']['candidates'][1]['declared_mining_kind']=='hard_diagnostic'


def test_known_taxonomy_alias_is_not_claimed_semantically_reviewed():
    m=module();q=record();q['topic']='infrastructure_safety'
    normalized,_=m.normalize_record(q,m.TAXONOMY)
    assert normalized['_pretrain']['topic']=='road_infrastructure'
    assert normalized['_pretrain']['topic_review_status']=='DECLARED_ALIAS_ONLY'


def test_unknown_topic_is_not_inferred_from_document_id():
    m=module();q=record();q['topic']='future_label';q['instrument_id']='ND-168-2024'
    normalized,_=m.normalize_record(q,m.TAXONOMY)
    assert normalized['_pretrain']['topic']=='unknown'
    assert normalized['_pretrain']['instrument_id']=='ND-168-2024'


def test_existing_source_hashes_are_preserved_without_reinterpretation():
    m=module();q=record();q['source_sha256']='legacy-text-hash'
    normalized,_=m.normalize_record(q,m.TAXONOMY)
    assert m.original_record(normalized)['source_sha256']=='legacy-text-hash'
    assert normalized['_pretrain']['validity_status']=='source_relative'
    assert normalized['_pretrain']['semantic_review_status']=='NOT_REVIEWED_IN_THIS_REVISION'


def test_rejects_existing_envelope_and_blank_identity():
    m=module();q=record();q['_pretrain']={}
    with pytest.raises(ValueError,match='envelope'):m.normalize_record(q,m.TAXONOMY)
    q=record();q['id']=''
    with pytest.raises(ValueError,match='identity'):m.normalize_record(q,m.TAXONOMY)


def test_verifier_detects_changed_question_and_unchanged_input_pair_contract():
    m=module();q=record();n,_=m.normalize_record(q,m.TAXONOMY)
    pairs=[{'query_id':'q1','query':'Question','passage':'Fact','label':1.0},
           {'query_id':'q1','query':'Question','passage':'Other','label':0.0}]
    assert m.validate_records([q],[n],pairs,copy.deepcopy(pairs))==[]
    broken=copy.deepcopy(n);broken['query']='Changed'
    assert any('original_record_changed' in e for e in m.validate_records([q],[broken],pairs,pairs))
    corrupted=copy.deepcopy(pairs);corrupted[0]['label']=0.0
    assert 'pair_content_changed' in m.validate_records([q],[n],pairs,corrupted)


def test_verifier_recomputes_envelope_instead_of_trusting_flags():
    m=module();q=record();n,_=m.normalize_record(q,m.TAXONOMY)
    n['_pretrain']['semantic_review_status']='PASS'
    assert any('metadata_envelope_changed' in e for e in m.validate_records([q],[n],[],[]))
