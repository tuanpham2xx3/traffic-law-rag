import hashlib
import json

import pytest

from tools.data.review_relation_precision import verify_manifest, validate_reviews, sample_packets


def test_manifest_drift_blocks_read(tmp_path):
    (tmp_path/'rows.jsonl').write_text('original',encoding='utf8')
    manifest={'outputs':{'rows.jsonl':hashlib.sha256(b'original').hexdigest()}}
    (tmp_path/'manifest.json').write_text(json.dumps(manifest),encoding='utf8')
    verify_manifest(tmp_path)
    (tmp_path/'rows.jsonl').write_text('changed',encoding='utf8')
    with pytest.raises(ValueError,match='output_hash_mismatch'):
        verify_manifest(tmp_path)


def packet():
    return {'id':'edge-1','edge':{'kind':'internal_article_reference'},
            'source':{'text':'Thực hiện theo Điều 2 của Luật này.'}}


def review(**updates):
    row={'id':'edge-1','classification':'required_source_dependency',
         'source_quote':'Điều 2 của Luật này','reason':'Specific reference to this article.',
         'confidence':'medium','advisory_only':True}
    return {**row,**updates}


def test_review_rejects_unknown_duplicate_ids_and_fake_quote():
    assert validate_reviews({'reviews':[review()]},[packet()])==[]
    assert 'unknown_review_id:bad' in validate_reviews({'reviews':[review(id='bad')]},[packet()])
    assert 'duplicate_review_id:edge-1' in validate_reviews({'reviews':[review(),review()]},[packet()])
    assert 'quote_not_in_source:edge-1' in validate_reviews({'reviews':[review(source_quote='invented')]},[packet()])


def test_review_requires_real_boolean_and_no_eligibility_authority():
    assert 'invalid_advisory_boolean:edge-1' in validate_reviews({'reviews':[review(advisory_only='true')]},[packet()])
    assert 'invalid_classification:edge-1' in validate_reviews({'reviews':[review(classification='remove')]},[packet()])


def test_sampling_preserves_original_type_and_uses_distinct_witnesses():
    rows=[]
    edges=[]
    for i in range(1,9):
        rows.append({'chunk_id':f'A::dieu_{i}::1','doc_id':'A',
            'article_path':{'article':f'Điều {i}'},'heading_chain':[f'Điều {i}'],
            'text':f'Nội dung theo Điều {i+1} của Luật khác.', 'page_start':i,'page_end':i})
        rows.append({'chunk_id':f'B::dieu_{i}::1','doc_id':'B',
            'article_path':{'article':f'Điều {i}'},'heading_chain':[f'Điều {i}'],
            'text':'Đối tượng và điều kiện khác.', 'page_start':i,'page_end':i})
        for kind in ('internal_article_reference','cross_document_symbol_reference_conservative'):
            edges.append({'a':f'A::dieu_{i}','b':f'B::dieu_{i}','kind':kind,
                          'witness_chunk_ids':[f'A::dieu_{i}::1'],'quote':f'Điều {i+1}'})
    packets=sample_packets(rows,edges,limit=12)
    assert len(packets)==12
    assert len({p['id'] for p in packets})==12
    assert {p['edge']['kind'] for p in packets}=={'internal_article_reference','cross_document_symbol_reference_conservative'}
    assert all(p['source']['sha256']==hashlib.sha256(p['source']['text'].encode()).hexdigest() for p in packets)
