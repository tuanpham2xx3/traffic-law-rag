import pytest

from tools.data.build_balanced_source_split import build_relation_graph, assign_component_splits, verify_pins


def row(doc, article, text, suffix='0001'):
    return {'doc_id':doc,'official_symbol':doc,'chunk_id':f'{doc}::dieu_{article}::{suffix}',
            'article_path':{'article':f'Điều {article}'},'text':text,'page_start':1}


def group(split, *families):
    return {'id':families[0], 'split':split, 'families':list(families)}


def test_internal_reference_propagates_gold_without_creating_heading():
    rows=[row('A',1,'Thực hiện theo Điều 2 của văn bản này.'),row('A',2,'Quy định khác.')]
    graph=build_relation_graph(rows, [], include_near=False)
    result=assign_component_splits(graph, [group('train','A::dieu_1')], {'A::dieu_2'}, set())
    assert {r['split'] for r in result['families'].values()} == {'gold_blocked'}
    assert any(e['kind']=='internal_article_reference' for e in graph['edges'])


def test_prior_split_conflict_is_quarantined_not_reassigned():
    rows=[row('A',1,'same legal text'),row('B',1,'same legal text')]
    graph=build_relation_graph(rows, [], include_near=False)
    result=assign_component_splits(graph,[group('train','A::dieu_1'),group('test','B::dieu_1')],set(),set())
    assert {r['split'] for r in result['families'].values()} == {'quarantine'}
    assert all('prior_split_conflict' in r['reasons'] for r in result['families'].values())


def test_cross_document_reference_closes_amendment_documents_conservatively():
    rows=[row('A',1,'Sửa đổi Thông tư số 79/2024/TT-BCA.'),row('B',2,'Quy định gốc.')]
    rows[1]['official_symbol']='79/2024/TT-BCA'
    graph=build_relation_graph(rows,[],include_near=False)
    result=assign_component_splits(graph,[group('train','A::dieu_1')],{'B::dieu_2'},set())
    assert result['families']['A::dieu_1']['split']=='gold_blocked'
    assert any(e['kind']=='cross_document_symbol_reference_conservative' for e in graph['edges'])


def test_corrected_origin_and_unassigned_cannot_enter_train():
    rows=[row('A',1,'Một nội dung.'),row('B',1,'Nội dung khác.')]
    graph=build_relation_graph(rows,[],include_near=False)
    result=assign_component_splits(graph,[group('train','A::dieu_1')],set(),{'A::dieu_1'})
    assert result['families']['A::dieu_1']['split']=='quarantine'
    assert result['families']['B::dieu_1']['split']=='quarantine'


def test_pin_mismatch_stops_before_parsing(tmp_path):
    p=tmp_path/'gold.yaml';p.write_text('new',encoding='utf8')
    with pytest.raises(ValueError,match='input_hash_mismatch'):
        verify_pins({'gold.yaml':'0'*64},tmp_path)


def test_noncanonical_rows_are_disposed_not_assigned_to_an_article():
    rows=[{'doc_id':'A','chunk_id':'A::table::1','article_path':{'table':'1'},'text':'table'}]
    graph=build_relation_graph(rows,[],include_near=False)
    assert graph['families']==[]
    assert graph['row_dispositions'][0]['reason']=='not_canonical_article'
