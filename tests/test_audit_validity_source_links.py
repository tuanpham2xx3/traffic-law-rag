import copy

import pytest

from tools.eval import audit_validity_source_links as v


def rows():
    source = {'chunk_id': 'DOC-P2::dieu_88::0001', 'doc_id': 'DOC-P2', 'official_symbol': '36/2024/QH15',
              'text': '1. Luật này có hiệu lực thi hành từ ngày 01 tháng 01 năm 2025, trừ khoản 2 Điều này.',
              'page_start': 44, 'page_end': 44}
    target = {'chunk_id': 'DOC-P1::dieu_1::0001', 'doc_id': 'DOC-P1', 'official_symbol': '36/2024/QH15',
              'text': 'Original legal source body', 'effective_date': '2025-01-01', 'effective_date_verified': True,
              'validity': {'effective_date': '2025-01-01', 'effective_date_verified': True,
                           'source_chunk_ids': [source['chunk_id']]}}
    return [target, source]


def test_split_document_exact_link_exception_not_applicability():
    records = rows()
    original = copy.deepcopy(records)
    result = v.audit(records)
    target = result['rows'][0]
    assert target['provenance_links_usable'] is True
    assert target['exception_text_flagged'] is True
    assert target['applicability_verified'] is False
    evidence = result['sources'][records[1]['chunk_id']]
    witness = evidence['witnesses'][0]
    assert witness['origin_quote'] == records[1]['text'][witness['start']:witness['end']]
    assert witness['date'] == '2025-01-01'
    assert witness['source_body_sha256'] == v.digest(records[1]['text'])
    assert records == original


@pytest.mark.parametrize('change, issue', [
    ('dangling', 'dangling_source_id'), ('doc', 'foreign_document_identity'),
    ('symbol', 'foreign_or_missing_official_symbol'), ('wrongdate', 'effective_date_disagrees_or_unresolved'),
    ('false', 'false_or_missing_verified_flag'), ('top', 'top_level_date_conflict'),
    ('topverified', 'top_level_verification_conflict'), ('duplicate', 'missing_malformed_or_duplicate_source_ids'),
    ('historical', 'no_unique_authoritative_effective_date_phrase'), ('invalid', 'invalid_explicit_date'),
    ('foreignphrase', 'effective_phrase_without_own_document_reference'),
    ('multiple', 'multiple_contradictory_effective_dates')])
def test_invalid_or_ambiguous_link_fails_closed(change, issue):
    r = rows()
    if change == 'dangling': r[0]['validity']['source_chunk_ids'] = ['missing']
    elif change == 'doc': r[1]['doc_id'] = 'FOREIGN'
    elif change == 'symbol': r[1]['official_symbol'] = '37/2024/QH15'
    elif change == 'wrongdate': r[0]['validity']['effective_date'] = r[0]['effective_date'] = '2026-01-01'
    elif change == 'false': r[0]['validity']['effective_date_verified'] = False
    elif change == 'top': r[0]['effective_date'] = '2026-01-01'
    elif change == 'topverified': r[0]['effective_date_verified'] = False
    elif change == 'duplicate': r[0]['validity']['source_chunk_ids'] *= 2
    elif change == 'historical': r[1]['text'] = 'Thông tư ban hành ngày 01 tháng 01 năm 2025.'
    elif change == 'invalid': r[1]['text'] = 'Luật này có hiệu lực thi hành từ ngày 32 tháng 01 năm 2025.'
    elif change == 'foreignphrase': r[1]['text'] = 'Luật số 99/2025 có hiệu lực thi hành từ ngày 01 tháng 01 năm 2025.'
    elif change == 'multiple': r[1]['text'] += ' Luật này có hiệu lực thi hành từ ngày 01 tháng 01 năm 2026.'
    result = v.audit(r)['rows'][0]
    assert result['provenance_links_usable'] is False
    assert issue in result['issues']
    assert result['applicability_verified'] is False


def test_historical_citation_date_not_false_contradiction():
    r = rows()
    r[1]['text'] += ' Thay thế Thông tư 16/2021 ban hành ngày 12 tháng 8 năm 2021.'
    result = v.audit(r)
    assert result['rows'][0]['provenance_links_usable'] is True
    assert len(result['sources'][r[1]['chunk_id']]['witnesses']) == 1


def test_self_reference_before_foreign_law_cannot_authorize_foreign_start_date():
    r = rows()
    r[1]['text'] = 'Luật này bãi bỏ Luật số 99/2020 có hiệu lực thi hành từ ngày 01 tháng 01 năm 2025.'
    assert not v.audit(r)['rows'][0]['provenance_links_usable']


def test_two_linked_effective_dates_block_all_link_use():
    r = rows()
    second = copy.deepcopy(r[1])
    second['chunk_id'] = 'DOC-P2::dieu_88::0002'
    second['text'] = 'Luật này có hiệu lực thi hành từ ngày 01 tháng 01 năm 2026.'
    r.append(second)
    r[0]['validity']['source_chunk_ids'].append(second['chunk_id'])
    result = v.audit(r)['rows'][0]
    assert 'multiple_linked_effective_dates' in result['issues']
    assert result['provenance_links_usable'] is False
    assert result['links'][0]['link_valid'] is True
    assert result['links'][1]['link_valid'] is False


def test_arbitrary_doc_suffix_not_alias_and_malformed_reference_safe():
    r = rows()
    r[1]['doc_id'] = 'DOC-P3'
    assert not v.audit(r)['rows'][0]['provenance_links_usable']
    r = rows()
    r[0]['validity']['source_chunk_ids'] = [{'source': 'bad'}]
    assert 'dangling_source_id' in v.audit(r)['rows'][0]['issues']


def test_duplicate_corpus_and_repeated_effective_phrases_rejected():
    r = rows()
    with pytest.raises(ValueError, match='duplicate_or_malformed'):
        v.audit(r + [copy.deepcopy(r[0])])
    r[1]['text'] += ' Luật này có hiệu lực thi hành từ ngày 01 tháng 01 năm 2025.'
    assert 'multiple_effective_phrases_ambiguous' in v.audit(r)['rows'][0]['issues']


@pytest.mark.parametrize('existing', ['validity-link-audit.json', 'validity-link-audit.md'])
def test_create_only_rejects_existing_before_corpus_read(tmp_path, existing):
    (tmp_path / existing).write_bytes(b'preserved')
    with pytest.raises(ValueError, match='immutable_audit_exists'):
        v.run(tmp_path / 'missing', tmp_path)
    assert (tmp_path / existing).read_bytes() == b'preserved'


def test_hash_guard_before_census(tmp_path):
    corpus = tmp_path / 'corpus.jsonl'
    corpus.write_text('{}', encoding='utf-8')
    with pytest.raises(ValueError, match='frozen_corpus_drift'):
        v.run(corpus, tmp_path / 'out')
