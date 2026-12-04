from copy import deepcopy

import pytest
from test_date_statement_verifier import sources
from traffic_rag.runtime.pinned_document_aliases import build_document_aliases
from traffic_rag.runtime.typed_question_coverage import date_question_coverage

QUERY = 'Thời điểm có hiệu lực chung của Luật ATĐB 2024 và thời điểm riêng của khoản 3 Điều 10 quy định ra sao?'


def test_alias_resolved_from_entire_pinned_corpus_not_admitted_title_initials():
    chunks = sources()
    registry = build_document_aliases(chunks, corpus_sha256='a' * 64)
    r = date_question_coverage(question=QUERY, chunks=chunks, document_aliases=registry)
    assert r['question_coverage_verified'] and r['alias_registry_sha256'] == 'a' * 64
    assert not r['may_override_guard']


def test_collision_different_laws_unknown_even_with_one_admitted_law():
    chunks = sources()
    other = deepcopy(chunks)
    for c in other:
        c.update(title='Luật An toàn đảo biển', official_symbol='42/2024/QH15', doc_id='OTHER')
    registry = build_document_aliases(chunks + other, corpus_sha256='b' * 64)
    assert not registry.resolves('Luật ATĐB 2024', chunks[0]['title'], chunks[0]['official_symbol'])
    assert date_question_coverage(question=QUERY, chunks=chunks, document_aliases=registry)['status'] == 'unknown'


def test_registry_does_not_resolve_forged_admitted_identity():
    chunks = sources()
    registry = build_document_aliases(chunks, corpus_sha256='a' * 64)
    for c in chunks:
        c.update(title='Luật An toàn đảo biển', official_symbol='42/2024/QH15', doc_id='OTHER')
    assert date_question_coverage(question=QUERY, chunks=chunks, document_aliases=registry)['status'] == 'unknown'


def test_dict_cannot_be_supplied_as_trusted_registry():
    assert date_question_coverage(question=QUERY, chunks=sources(), document_aliases={'ATĐB': 'law'})['status'] == 'unknown'


def test_parts_of_same_symbol_and_full_title_are_not_distinct_documents():
    chunks = sources()
    other = deepcopy(chunks)
    for c in chunks: c['title'] += ' - phần 1'
    for c in other: c['title'] += ' - phần 2'
    registry = build_document_aliases(chunks + other, corpus_sha256='c' * 64)
    assert registry.resolves('Luật ATĐB 2024', chunks[0]['title'], chunks[0]['official_symbol'])


@pytest.mark.parametrize('chunks,digest', [([], 'a'*64), ([None], 'a'*64), (sources(), 'not-a-hash')])
def test_invalid_corpus_contract(chunks,digest):
    with pytest.raises(ValueError):
        build_document_aliases(chunks, corpus_sha256=digest)
