import copy
import pytest
from traffic_rag.runtime.validity_provenance_links import resolve_date_provenance, general_date_witness


def fixture():
    source = {'chunk_id': 'source', 'doc_id': 'LAW-X-P2', 'official_symbol': '36/2024/QH15',
              'text': '1. Luật này có hiệu lực thi hành từ ngày 01 tháng 01 năm 2025, trừ khoản 2 Điều này.',
              'heading_chain': ['Điều 88. Hiệu lực thi hành']}
    seed = {'chunk_id': 'seed', 'doc_id': 'LAW-X-P1', 'official_symbol': source['official_symbol'], 'text': 'quy định',
            'effective_date': '2025-01-01', 'effective_date_verified': True,
            'validity': {'effective_date': '2025-01-01', 'effective_date_verified': True,
                         'source_chunk_ids': ['source'], 'official_source_refs': ['https://vanban.chinhphu.vn/example']}}
    return seed, {'seed': seed, 'source': source}


def test_valid_exact_cross_part_exception_is_not_applicability():
    seed, corpus = fixture()
    before = copy.deepcopy(corpus)
    link = resolve_date_provenance(seed, corpus)[0]
    assert link['date'] == '2025-01-01' and link['exception_text_flagged']
    assert not link['applicability_verified'] and not link['semantic_necessity_verified']
    assert corpus == before
    s = corpus['source']['text']
    assert s[link['start']:link['end']] == link['quote']


@pytest.mark.parametrize('mutation,reason', [
    ('quote', 'quoted'), ('kind', 'document_kind'), ('scoped', 'general_date'),
    ('double', 'general_date'), ('heading', 'heading'), ('foreign', 'foreign'),
    ('symbol', 'foreign'), ('dangling', 'dangling'), ('false', 'unverified'),
    ('scalar', 'top_level'), ('date', 'disagreement'), ('duplicate', 'references'),
    ('malformed', 'metadata_date'), ('ref', 'official_reference'), ('wrongbody', 'exact_corpus')])
def test_fail_closed(mutation, reason):
    seed, corpus = fixture()
    if mutation == 'quote': corpus['source']['text'] = '“' + corpus['source']['text'] + '”'
    elif mutation == 'kind': corpus['source']['text'] = corpus['source']['text'].replace('Luật này', 'Thông tư này')
    elif mutation == 'scoped': corpus['source']['text'] = corpus['source']['text'].replace('1. Luật', '1. Khoản 3 của Luật')
    elif mutation == 'double': corpus['source']['text'] += '\nLuật này có hiệu lực từ ngày 01 tháng 01 năm 2026.'
    elif mutation == 'heading': corpus['source']['heading_chain'] = ['Điều 9. Sửa đổi']
    elif mutation == 'foreign': corpus['source']['doc_id'] = 'OTHER'
    elif mutation == 'symbol': corpus['source']['official_symbol'] = '35/2024/QH15'
    elif mutation == 'dangling': del corpus['source']
    elif mutation == 'false': seed['validity']['effective_date_verified'] = 1
    elif mutation == 'scalar': seed['effective_date'] = '2024-01-01'
    elif mutation == 'date': corpus['source']['text'] = corpus['source']['text'].replace('2025', '2026')
    elif mutation == 'duplicate': seed['validity']['source_chunk_ids'] *= 2
    elif mutation == 'malformed': seed['validity']['effective_date'] = '20250101'
    elif mutation == 'ref': seed['validity']['official_source_refs'] = []
    elif mutation == 'wrongbody': seed = {**seed, 'text': 'modified'}
    with pytest.raises(ValueError, match=reason): resolve_date_provenance(seed, corpus)


def test_no_selective_rescue_of_scoped_date_link():
    seed, corpus = fixture()
    corpus['specific'] = {**corpus['source'], 'chunk_id': 'specific',
                          'text': '2. Khoản 3 của Luật này có hiệu lực từ ngày 01 tháng 01 năm 2026.'}
    seed['validity']['source_chunk_ids'].append('specific')
    with pytest.raises(ValueError, match='general_date'): resolve_date_provenance(seed, corpus)


def test_invalid_calendar_date():
    with pytest.raises(ValueError, match='invalid_source_date'):
        general_date_witness({**fixture()[1]['source'],
                              'text': 'Luật này có hiệu lực từ ngày 31 tháng 02 năm 2025.'})


def test_nested_gold_fields_rejected():
    seed, corpus = fixture()
    seed['validity']['required_facts'] = ['leaked evaluation target']
    with pytest.raises(ValueError, match='Gold_fields'): resolve_date_provenance(seed, corpus)
