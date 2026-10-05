from copy import deepcopy

import pytest

from traffic_rag.runtime.evidence_role_pack import build_role_pack, validate_relation
from traffic_rag.runtime.semantic_coverage import CoverageContractError


CORPUS_SHA = 'a' * 64


def source(chunk_id, *, doc_id='law-1', symbol='11/2024/QH15', article='Điều 38', text=None):
    return {
        'chunk_id': chunk_id,
        'doc_id': doc_id,
        'official_symbol': symbol,
        'title': 'Luật trật tự, an toàn giao thông đường bộ',
        'text': text or f'Nội dung đầy đủ của {article} tại {chunk_id}; viện dẫn Điều 2.',
        'article_path': {'article': article, 'clause': None, 'point': None},
        'heading_chain': ['Chương IV', article],
        'page_start': 12,
        'page_end': 12,
    }


def relation(*, direction='governing_to_target', target_source='target',
             target_article='Điều 2', status='adjudicated', hop=1):
    return {
        'relation_id': 'rel-1',
        'kind': 'references',
        'direction': direction,
        'governing_source': 'governing',
        'governing_locator': {'article': 'Điều 38', 'clause': None, 'point': None},
        'target': {'source_id': target_source,
                   'locator': {'article': target_article, 'clause': None, 'point': None}},
        'operative': {'source_id': 'governing', 'quote': 'viện dẫn Điều 2'},
        'provenance_status': status,
        'hop': hop,
    }


def pack(original=None, additions=None, relations=None):
    original = [source('governing')] if original is None else original
    additions = [source('target', article='Điều 2')] if additions is None else additions
    relations = [relation()] if relations is None else relations
    return build_role_pack(original, additions, relations, CORPUS_SHA)


def test_governing_38_target_2_do_not_have_to_equal():
    result = pack()
    edge = result['relations'][0]
    assert edge['structural_status'] == 'pass'
    assert edge['governing_locator']['article'] == 'Điều 38'
    assert edge['target']['locator']['article'] == 'Điều 2'
    assert edge['governing_locator'] != edge['target']['locator']
    assert edge['semantic_authority'] == 'adjudicated'
    assert not result['semantic_entailment_verified']


def test_cross_document_quote_does_not_prove_identity():
    target = source('target', doc_id='law-2', symbol='22/2025/QH15', article='Điều 2',
                    text='viện dẫn Điều 2')
    rel = relation()
    rel['operative']['source_id'] = 'target'
    result = pack(additions=[target], relations=[rel])
    edge = result['relations'][0]
    assert edge['structural_status'] == 'unknown'
    assert edge['reason'] == 'operative_binding_mismatch'
    assert not edge['identity_verified']


def test_reverse_repeal_edge_is_unknown_or_invalid():
    rel = relation(direction='target_to_governing')
    rel['kind'] = 'repeals'
    result = pack(relations=[rel])
    assert result['relations'][0]['structural_status'] == 'unknown'
    assert result['relations'][0]['reason'] == 'reverse_relation_direction'


def test_20_original_chunks_are_not_evicted():
    originals = [source(f'original-{i}', article=f'Điều {i + 1}') for i in range(20)]
    result = pack(original=originals, additions=[source('target', article='Điều 2')], relations=[])
    assert result['original_ids'] == [s['chunk_id'] for s in originals]
    assert len(result['sources']) == 20
    assert result['accepted_additions'] == []
    assert result['rejected_additions'][0]['reason'] == 'source_budget_full'
    assert result['structural_status'] == 'unknown'
    assert result['missing_context']


def test_more_than_four_additions_or_one_hop_rejected():
    additions = [source(f'added-{i}', article=f'Điều {i}') for i in range(5)]
    edges = []
    for i in range(5):
        edge = relation(target_source=f'added-{i}', target_article=f'Điều {i}')
        edge['relation_id'] = f'rel-{i}'
        edges.append(edge)
    result = pack(additions=additions, relations=edges)
    assert len(result['accepted_additions']) == 4
    assert result['rejected_additions'] == [{'source_id': 'added-4', 'reason': 'addition_budget'}]

    far = relation(target_source='far', hop=2)
    result = pack(additions=[source('far', article='Điều 2')], relations=[far])
    assert result['relations'][0]['structural_status'] == 'unknown'
    assert result['relations'][0]['reason'] == 'relation_hop_budget'
    assert result['accepted_additions'] == []


def test_addition_chain_and_unrelated_sources_are_not_one_hop_from_originals():
    first = relation(target_source='added-a', target_article='Điều 2')
    second = relation(target_source='added-b', target_article='Điều 2')
    second.update(relation_id='rel-2', governing_source='added-a',
                  governing_locator={'article': 'Điều 2'})
    second['operative']['source_id'] = 'added-a'
    result = pack(additions=[source(name, article='Điều 2')
                             for name in ('added-a', 'added-b', 'unrelated')],
                  relations=[first, second])
    assert result['accepted_additions'] == ['added-a']
    assert [item['source_id'] for item in result['rejected_additions']] == ['added-b', 'unrelated']
    assert result['structural_status'] == 'unknown'
    assert result['missing_context']


@pytest.mark.parametrize('mutation', ['missing_identity', 'body_hash', 'heading_hash',
                                     'source_hash', 'quote', 'locator', 'native_body',
                                     'native_headings', 'native_identity', 'span'])
def test_validate_relation_rechecks_public_source_envelopes(mutation):
    records = pack()['sources']
    mapping = {record['source_id']: deepcopy(record) for record in records}
    governing = mapping['governing']
    if mutation == 'missing_identity':
        for key in ('doc_id', 'official_symbol', 'native_source'):
            governing.pop(key, None)
    elif mutation.endswith('_hash'):
        governing[{'body_hash': 'body_sha256', 'heading_hash': 'heading_sha256',
                   'source_hash': 'source_sha256'}[mutation]] = '0' * 64
    elif mutation == 'quote':
        governing['source_quote'] += ' altered'
    elif mutation == 'native_body':
        governing['native_source'].pop('text')
    elif mutation == 'native_headings':
        governing['native_source']['heading_chain'] = []
    elif mutation == 'native_identity':
        governing['native_source'].pop('doc_id')
    elif mutation == 'span':
        governing['source_end'] += 1
    else:
        governing['source_locator']['article'] = 'Điều 99'
    checked = validate_relation(relation(), mapping)
    assert checked['structural_status'] == 'unknown'
    assert not checked['identity_verified']


def test_title_or_symbol_alone_cannot_create_scope():
    incomplete = source('target', article='Điều 2')
    incomplete.pop('text')
    incomplete['title'] = 'Điều 2 controls everything'
    result = pack(additions=[incomplete], relations=[relation()])
    assert result['accepted_additions'] == []
    assert result['rejected_additions'][0]['reason'] == 'source_identity_or_body'
    assert result['relations'][0]['structural_status'] == 'unknown'
    assert result['relations'][0]['reason'] == 'unresolved_target'


def test_exact_body_and_heading_hashes_are_structural_provenance_only():
    result = pack(relations=[])
    record = result['sources'][0]
    assert len(record['body_sha256']) == 64
    assert len(record['heading_sha256']) == 64
    assert record['source_quote'] == source('governing')['text']
    assert record['structural_provenance_verified']
    assert not record['semantic_entailment_verified']
    assert not record['current_validity_verified']


def test_candidate_and_unresolved_relations_stay_advisory_or_unknown():
    candidate = relation(status='candidate')
    result = pack(relations=[candidate])
    assert result['relations'][0]['structural_status'] == 'pass'
    assert result['relations'][0]['semantic_authority'] == 'advisory'

    unresolved = relation(target_source='missing')
    result = pack(additions=[], relations=[unresolved])
    assert result['relations'][0]['structural_status'] == 'unknown'
    assert result['relations'][0]['unresolved_target'] == 'missing'


def test_validate_relation_accepts_native_source_map_and_pins_operative_span():
    governing = source('governing')
    target = source('target', article='Điều 2')
    checked = validate_relation(relation(), {'governing': governing, 'target': target})
    assert checked['structural_status'] == 'pass'
    binding = checked['operative_binding']
    assert governing['text'][binding['source_start']:binding['source_end']] == binding['source_quote']
    assert binding['source_quote'] == 'viện dẫn Điều 2'
    assert len(binding['body_sha256']) == 64


@pytest.mark.parametrize('mutation', ['kind', 'direction', 'governing_source', 'target', 'operative'])
def test_required_relation_bindings(mutation):
    rel = relation()
    rel.pop(mutation)
    with pytest.raises(CoverageContractError, match='relation_schema'):
        validate_relation(rel, {'governing': source('governing'), 'target': source('target')})


def test_duplicate_sources_bad_hash_and_unknown_fields_fail_closed():
    duplicate = source('governing')
    with pytest.raises(CoverageContractError, match='source_identity'):
        pack(additions=[duplicate], relations=[])
    with pytest.raises(CoverageContractError, match='corpus_sha256'):
        build_role_pack([], [], [], 'bad')
    rel = relation()
    rel['inferred_truth'] = True
    with pytest.raises(CoverageContractError, match='relation_schema'):
        pack(relations=[rel])


def test_input_records_are_not_mutated():
    originals = [source('governing')]
    additions = [source('target', article='Điều 2')]
    relations = [relation()]
    before = deepcopy((originals, additions, relations))
    pack(originals, additions, relations)
    assert (originals, additions, relations) == before
