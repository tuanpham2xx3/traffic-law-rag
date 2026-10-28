import pytest
import json
from pathlib import Path

from tools.data.build_balanced_source_split import build_relation_graph, assign_component_splits, verify_pins, run, load_verified_metadata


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


def test_verified_document_amendment_closes_every_article_of_both_documents():
    corpus=[row('ND-241-2026',16,'Nội dung được sửa đổi.'),row('ND-165-2024',30,'Nội dung gốc.')]
    metadata=[{'path':'pinned.yaml','sha256':'abc','payload':{'documents':{
        'ND-241-2026':{'amends':[{'doc_id':'ND-165-2024'}]}}}}]
    graph=build_relation_graph(corpus,[],include_near=False,metadata_sources=metadata)
    result=assign_component_splits(graph,[group('train','ND-241-2026::dieu_16')],{'ND-165-2024::dieu_30'},set())
    assert result['families']['ND-241-2026::dieu_16']['split']=='gold_blocked'
    edge=next(e for e in graph['edges'] if e['kind']=='pinned_metadata_document_relation')
    assert edge['provenance']=={'path':'pinned.yaml','sha256':'abc','field':'documents.ND-241-2026.amends[0]'}


def test_table_rows_get_source_group_and_follow_gold_document_component():
    table={'doc_id':'A','chunk_id':'table::A::p2::t1::1','table_id':'A::p2::t1',
           'level':'table_fact','article_path':{},'text':'Mức phí là 100 đồng.'}
    graph=build_relation_graph([row('A',1,'Quy định mức phí.'),table],[],include_near=False)
    assert len(graph['families'])==1
    assert graph['table_nodes']==['table_group::A::p2::t1']
    disposition=graph['row_dispositions'][1]
    assert disposition['canonical_family'] is None
    assert disposition['source_node_id']=='table_group::A::p2::t1'
    result=assign_component_splits(graph,[],{'A::dieu_1'},set())
    assert result['table_groups']['table_group::A::p2::t1']['split']=='gold_blocked'


def test_table_id_collision_across_documents_does_not_merge_source_groups():
    tables=[{'doc_id':doc,'chunk_id':f'table::{doc}::1','table_id':'t1','level':'table_fact',
             'article_path':{},'text':f'Table of {doc}'} for doc in ('A','B')]
    graph=build_relation_graph(tables,[],include_near=False)
    assert graph['table_nodes']==['table_group::A::t1','table_group::B::t1']
    result=assign_component_splits(graph,[],set(),set())
    assert len(result['components'])==2


def test_unresolved_reference_is_recorded_and_quarantines_source():
    graph=build_relation_graph([row('A',1,'Áp dụng Điều 99 của văn bản này.')],[],include_near=False)
    assert graph['unresolved'][0]['witness_chunk_id']=='A::dieu_1::0001'
    assert graph['unresolved'][0]['quote']=='Điều 99'
    result=assign_component_splits(graph,[group('train','A::dieu_1')],set(),set())
    assert result['families']['A::dieu_1']['split']=='quarantine'
    assert 'unresolved_reference' in result['families']['A::dieu_1']['reasons']


def test_metadata_related_chunk_ids_connect_components():
    corpus=[row('A',1,'Nguồn A.'),row('B',2,'Nguồn B.')]
    metadata=[{'path':'meta.yaml','sha256':'abc','payload':{'chunks':{
        'A::dieu_1::0001':{'related_chunk_ids':['B::dieu_2::0001']}}}}]
    graph=build_relation_graph(corpus,[],include_near=False,metadata_sources=metadata)
    result=assign_component_splits(graph,[group('train','A::dieu_1')],{'B::dieu_2'},set())
    assert result['families']['A::dieu_1']['split']=='gold_blocked'


def test_metadata_is_not_parsed_until_input_pin_matches(tmp_path):
    path=tmp_path/'metadata.yaml';path.write_text('not: [valid',encoding='utf8')
    with pytest.raises(ValueError,match='input_hash_mismatch'):
        load_verified_metadata({'inputs':{str(path):'0'*64}},tmp_path)


def test_real_split_export_reads_pinned_gold_and_preserves_input_bytes(tmp_path):
    root = Path(__file__).resolve().parents[1]
    output = tmp_path / 'split'
    report = run(output, 'integration-execution', root=root)
    assert report['metrics']['candidate_rows'] == 5616
    assert report['metrics']['gold_inputs_verified'] == 70
    assert report['execution_id'] == 'integration-execution'
    assert report['metrics']['table_rows_accounted']==582
    decisions=json.loads((output/'split-decisions.json').read_text(encoding='utf8'))
    nd241=[r for r in decisions if r['canonical_family']=='ND-241-2026::dieu_16']
    assert nd241 and {r['split'] for r in nd241}=={'gold_blocked'}
    tables=[r for r in decisions if r['node_kind']=='table_group']
    assert len(tables)==582
    assert all(r['source_node_id'] and r['component_id'] for r in tables)
    assert all(r['split']!='excluded_noncanonical' for r in tables)
    assert (output / 'manifest.json').is_file()
    with pytest.raises(FileExistsError):
        run(output, 'second-execution', root=root)
