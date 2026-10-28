from tools.data.legal_reference_scope import resolve_article_references
from tools.data.build_balanced_source_split import build_relation_graph
import json
from pathlib import Path


def test_explicit_foreign_thong_tu_wins_over_host_document():
    refs = resolve_article_references(
        'Khoản này được sửa đổi theo Điều 1 Thông tư số 55/2022/TT-BTC.',
        '08-VBHN-BTC-2023', {'55/2022/tt-btc': 'TT-55-2022-TT-BTC'})
    assert refs[0]['target_family'] == 'TT-55-2022-TT-BTC::dieu_1'
    assert refs[0]['scope'] == 'explicit_foreign_document'


def test_foreign_electricity_law_stays_external_not_host_article_51():
    refs = resolve_article_references(
        'Bổ sung khoản 5a vào sau khoản 5 Điều 51 của Luật\nĐiện lực số 28/2004/QH11.',
        'LAW-DUONGBO-2024', {})
    assert refs[0]['target_family'] is None
    assert refs[0]['target_symbol'] == '28/2004/QH11'
    assert refs[0]['scope'] == 'external_document'


def test_explicit_same_document_and_bare_references_preserve_conservative_edges():
    refs = resolve_article_references('Theo Điều 2 của Luật này và Điều 3.', 'LAW', {})
    assert [r['target_family'] for r in refs] == ['LAW::dieu_2', 'LAW::dieu_3']


def test_enclosing_amendment_target_resolves_quoted_article():
    refs = resolve_article_references('Sửa đổi Điều 30 như sau: nội dung mới.', 'ND-241-2026', {},
                                      enclosing_target_doc='ND-165-2024')
    assert refs[0]['target_family'] == 'ND-165-2024::dieu_30'


def test_unknown_named_document_does_not_fall_back_to_host():
    refs = resolve_article_references('Điều 51 của Luật Điện lực quy định như sau.', 'LAW', {})
    assert refs[0]['target_family'] is None
    assert refs[0]['scope'] == 'unresolved_document_scope'


def test_grouped_foreign_article_reference_does_not_assign_first_to_host():
    refs=resolve_article_references('Theo Điều 1 và Điều 2 Thông tư số 55/2022/TT-BTC.',
                                    'HOST',{'55/2022/tt-btc':'TT55'})
    assert refs[0]['target_family'] is None
    assert refs[0]['scope']=='unresolved_group_reference'
    assert refs[1]['target_family']=='TT55::dieu_2'


def test_v3_graph_external_scope_quarantines_without_false_host_edge():
    def row(article,text):
        return {'doc_id':'LAW','chunk_id':f'LAW::dieu_{article}::1',
                'article_path':{'article':f'Điều {article}'},'text':text}
    graph = build_relation_graph([row(84,'Điều 51 của Luật Điện lực số 28/2004/QH11.'),
                                  row(51,'Quy tắc đường bộ.')], [], include_near=False,
                                  reference_revision='v3')
    assert not any(e['a']=='LAW::dieu_84' and e['b']=='LAW::dieu_51' for e in graph['edges'])
    assert 'LAW::dieu_84' in graph['quarantine_nodes']


def test_real_candidate_witnesses_resolve_foreign_scope_without_host_edges():
    root=Path(__file__).resolve().parents[1]
    rows=[json.loads(line) for line in (root/'reports/reranker-source-correction-20261027/candidate-v5/source-corpus.candidate.jsonl').read_text(encoding='utf8').splitlines()]
    graph=build_relation_graph(rows,[],include_near=False,reference_revision='v3')
    witnesses={
        '08-VBHN-BTC-2023::dieu_3::0007':('08-VBHN-BTC-2023::dieu_1','TT-55-2022-TT-BTC::dieu_1'),
        'LAW-DUONGBO-2024::dieu_84::khoan_4::0748':('LAW-DUONGBO-2024::dieu_51',None),
    }
    for cid,(wrong,correct) in witnesses.items():
        scoped=[e for e in graph['edges'] if e['kind']=='scoped_article_reference' and cid in e['witness_chunk_ids']]
        assert not any(e['b']==wrong for e in scoped)
        if correct:assert any(e['b']==correct for e in scoped)
        else:
            unresolved=[r for r in graph['unresolved'] if r.get('witness_chunk_id')==cid]
            assert any(r.get('target_symbol')=='28/2004/QH11' for r in unresolved)


def test_amendment_bare_reference_quarantines_ambiguous_enclosing_scope():
    def row(doc,number,text):
        return {'doc_id':doc,'chunk_id':f'{doc}::dieu_{number}::1',
                'article_path':{'article':f'Điều {number}'},'text':text}
    corpus=[row('ND-241-2026',16,'Sửa đổi Điều 30 như sau: nội dung mới.'),
            row('ND-241-2026',30,'Điều của văn bản chủ.'),
            row('ND-165-2024',30,'Điều của văn bản được sửa đổi.')]
    metadata=[{'path':'verified.yaml','sha256':'abc','payload':{'documents':{
        'ND-241-2026':{'amends':[{'doc_id':'ND-165-2024'}]}}}}]
    graph=build_relation_graph(corpus,[],include_near=False,metadata_sources=metadata,
                               reference_revision='v3')
    assert 'ND-241-2026::dieu_16' in graph['quarantine_nodes']
    assert any(r['kind']=='ambiguous_enclosing_amendment_target' and
               r['witness_chunk_id']=='ND-241-2026::dieu_16::1'
               for r in graph['unresolved'])
    assert any(e['kind']=='pinned_metadata_document_relation' for e in graph['edges'])
