"""Native hierarchy metadata stays hashed while relation locators stay strict."""
from copy import deepcopy
import hashlib
import json

import pytest

from traffic_rag.runtime.evidence_role_pack import build_role_pack, validate_relation
from traffic_rag.runtime.evidence_augmentation import canonical_digest, validate_augmentation_sidecar
from traffic_rag.runtime.semantic_coverage import CoverageContractError


def native(cid='governing', article='1'):
    return dict(chunk_id=cid, doc_id='LAW-2024', official_symbol='35/2024/QH15',
                text='Điều 1. Quy định này viện dẫn Điều 2.',
                heading_chain=['Chương I', 'Mục 1', 'Điều ' + article],
                article_path=dict(chapter='I', section=None, article=article, clause=None,
                                  point=None, appendix=None, table=None),
                source_pages=[1], source_pdf=None)


def edge():
    return dict(relation_id='r1', kind='references', direction='governing_to_target',
                governing_source='governing', governing_locator={'article': '1'},
                target={'source_id': 'target', 'locator': {'article': '2'}},
                operative={'source_id': 'governing', 'quote': 'viện dẫn Điều 2'},
                provenance_status='candidate', hop=1)


@pytest.mark.parametrize('chapter,section', [('I', '1'), (None, None)])
def test_seven_key_native_locator_projects_roles_but_preserves_native_bytes(chapter, section):
    source = native()
    source['article_path'].update(chapter=chapter, section=section)
    before = deepcopy(source)
    record = build_role_pack([source], [], [], 'a' * 64)['sources'][0]
    assert record['source_locator'] == {'article': '1', 'clause': None, 'point': None,
                                        'appendix': None, 'table': None}
    assert record['native_source'] == before and source == before
    assert record['native_source'] is not source
    assert record['source_quote'] == 'Điều 1. Quy định này viện dẫn Điều 2.'
    expected_sha = hashlib.sha256(json.dumps(before, ensure_ascii=False, sort_keys=True,
                                           separators=(',', ':')).encode('utf-8')).hexdigest()
    assert record['source_sha256'] == expected_sha
    changed = deepcopy(source)
    changed['article_path']['chapter'] = 'II'
    assert build_role_pack([changed], [], [], 'a' * 64)['sources'][0]['source_sha256'] != expected_sha


def test_native_hierarchy_sources_reconstruct_bound_augmentation_without_metadata_loss():
    governing, target = native(), native('target', '2')
    sources = {'governing': governing, 'target': target}
    raw = dict(version='evidence-augmentation-sidecar-v2', case_id='case-1',
               corpus_sha256='a' * 64, original_sources_sha256=canonical_digest([governing]),
               addition_ids=['target'], relations=[edge()])
    result = validate_augmentation_sidecar(raw, case_id='case-1', original_sources=[governing],
        corpus_by_id=sources, corpus_sha256='a' * 64)
    assert result['augmented_pack']['accepted_additions'] == ['target']
    assert [record['native_source'] for record in result['augmented_pack']['sources']] == [governing, target]
    assert result['augmented_pack']['relations'][0]['structural_status'] == 'pass'
    assert result['augmented_pack']['semantic_entailment_verified'] is False


@pytest.mark.parametrize('field,value', [('chapter', 1), ('section', []), ('chapter', {}),
                                         ('section', False), ('unexpected_scope', None)])
def test_invalid_native_hierarchy_metadata_is_rejected(field, value):
    source = native()
    source['article_path'][field] = value
    with pytest.raises(CoverageContractError, match='source_identity_or_body'):
        build_role_pack([source], [], [], 'a' * 64)


@pytest.mark.parametrize('article', [None, '', '   ', 1, []])
def test_nonarticle_native_sources_stay_unusable(article):
    source = native()
    source['article_path']['article'] = article
    with pytest.raises(CoverageContractError, match='source_identity_or_body'):
        build_role_pack([source], [], [], 'a' * 64)


def test_missing_article_stays_unusable_even_with_a_chapter():
    source = native()
    del source['article_path']['article']
    with pytest.raises(CoverageContractError, match='source_identity_or_body'):
        build_role_pack([source], [], [], 'a' * 64)


@pytest.mark.parametrize('location', ['governing', 'target'])
@pytest.mark.parametrize('field', ['chapter', 'section'])
def test_native_compatibility_does_not_expand_relation_locator_schema(location, field):
    relation = edge()
    locator = relation['governing_locator'] if location == 'governing' else relation['target']['locator']
    locator[field] = None
    with pytest.raises(CoverageContractError, match='relation_schema'):
        validate_relation(relation, {})


@pytest.mark.parametrize('field', ['chapter', 'section'])
def test_native_metadata_tampering_invalidates_a_public_source_record(field):
    packed = build_role_pack([native()], [native('target', '2')], [edge()], 'a' * 64)
    sources = {record['source_id']: deepcopy(record) for record in packed['sources']}
    sources['governing']['native_source']['article_path'][field] = 'tampered'
    checked = validate_relation(edge(), sources)
    assert checked['structural_status'] == 'unknown'
    assert checked['reason'] == 'source_identity_mismatch'
    assert checked['identity_verified'] is False
