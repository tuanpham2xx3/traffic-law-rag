from copy import deepcopy
import importlib.util
import pytest
from traffic_rag.runtime.semantic_coverage import CoverageContractError


def fixture():
    def source(cid):
        return dict(chunk_id=cid, doc_id='neutral', official_symbol='N', text='Actor may act.', heading_chain=['Article 1'], article_path={'article': '1'})
    original, addition = source('source-a'), source('source-b')
    corpus = {s['chunk_id']: s for s in (original, addition)}
    relation = dict(relation_id='r1', kind='references', direction='governing_to_target', governing_source='source-a', governing_locator={'article': '1'}, target={'source_id': 'source-b', 'locator': {'article': '1'}}, operative={'source_id': 'source-a', 'quote': 'Actor'}, provenance_status='candidate', hop=1)
    return original, corpus, relation


def module():
    assert importlib.util.find_spec('traffic_rag.runtime.evidence_augmentation'), 'strict augmentation contract missing'
    from traffic_rag.runtime import evidence_augmentation
    return evidence_augmentation


def sidecar():
    m = module(); original, corpus, relation = fixture()
    raw = dict(version='evidence-augmentation-sidecar-v2', case_id='case-neutral', corpus_sha256='a'*64, original_sources_sha256=m.canonical_digest([original]), addition_ids=['source-b'], relations=[relation])
    return m, original, corpus, raw


def test_reconstructs_complete_packs_without_semantic_truth():
    m, original, corpus, raw = sidecar(); before = deepcopy(raw)
    result = m.validate_augmentation_sidecar(raw, case_id='case-neutral', original_sources=[original], corpus_by_id=corpus, corpus_sha256='a'*64)
    assert raw == before
    assert result['augmented_pack']['accepted_additions'] == ['source-b']
    assert result['augmented_pack']['sources'][0]['native_source'] == original
    assert result['augmented_pack_sha256'] == m.canonical_digest(result['augmented_pack'])
    assert result['augmented_pack']['relations'][0]['semantic_entailment_verified'] is False


@pytest.mark.parametrize('mutation', ['extra', 'corpus', 'case', 'original', 'duplicate', 'reverse', 'hop', 'kind', 'quote', 'missing'])
def test_strict_fail_closed(mutation):
    m, original, corpus, raw = sidecar()
    if mutation == 'extra': raw['labels'] = []
    if mutation == 'corpus': raw['corpus_sha256'] = 'b'*64
    if mutation == 'case': raw['case_id'] = 'other'
    if mutation == 'original': raw['original_sources_sha256'] = 'b'*64
    if mutation == 'duplicate': raw['addition_ids'] *= 2
    if mutation == 'reverse': raw['relations'][0]['direction'] = 'reverse'
    if mutation == 'hop': raw['relations'][0]['hop'] = True
    if mutation == 'kind': raw['relations'][0]['kind'] = []
    if mutation == 'quote': raw['relations'][0]['operative']['quote'] = 'absent'
    if mutation == 'missing': del corpus['source-b']
    with pytest.raises(CoverageContractError):
        m.validate_augmentation_sidecar(raw, case_id='case-neutral', original_sources=[original], corpus_by_id=corpus, corpus_sha256='a'*64)


@pytest.mark.parametrize('original_count,addition_count,body_length,passes', [(16,4,10,True),(16,5,10,False),(17,4,10,False),(20,0,10,True),(1,1,50000,True),(1,1,50001,False)])
def test_pack_limits_without_eviction(original_count, addition_count, body_length, passes):
    m, original, _, base = sidecar()
    originals = []; corpus = {}; ids = []; relations = []
    for i in range(original_count + addition_count):
        source = deepcopy(original); source['chunk_id'] = f'source-{i}'; source['text'] = 'A' * body_length
        corpus[source['chunk_id']] = source
        if i < original_count: originals.append(source)
        else:
            ids.append(source['chunk_id']); row = deepcopy(base['relations'][0]); row['relation_id'] = f'r{i}'
            row['governing_source'] = 'source-0'; row['operative'] = {'source_id':'source-0','quote':'A'}; row['target']['source_id'] = source['chunk_id']; relations.append(row)
    base.update(original_sources_sha256=m.canonical_digest(originals), addition_ids=ids, relations=relations)
    if not passes:
        with pytest.raises(CoverageContractError): m.validate_augmentation_sidecar(base, case_id='case-neutral', original_sources=originals, corpus_by_id=corpus, corpus_sha256='a'*64)
    else:
        result = m.validate_augmentation_sidecar(base, case_id='case-neutral', original_sources=originals, corpus_by_id=corpus, corpus_sha256='a'*64)
        assert [s['native_source'] for s in result['augmented_pack']['sources'][:original_count]] == originals


@pytest.mark.parametrize('change', ['native', 'operative_cross', 'target_locator', 'second_hop', 'duplicate_relation', 'nan'])
def test_relation_and_native_tampering(change):
    m, original, corpus, raw = sidecar()
    if change == 'native': original['text'] = 'forged'; raw['original_sources_sha256'] = m.canonical_digest([original]); corpus = deepcopy(corpus); corpus['source-a']['text'] = 'pinned'
    if change == 'operative_cross': raw['relations'][0]['operative']['source_id'] = 'source-b'
    if change == 'target_locator': raw['relations'][0]['target']['locator'] = {'article': '2'}
    if change == 'second_hop': raw['relations'][0]['hop'] = 2
    if change == 'duplicate_relation': raw['relations'] *= 2
    if change == 'nan': raw['relations'][0]['hop'] = float('nan')
    with pytest.raises(CoverageContractError): m.validate_augmentation_sidecar(raw, case_id='case-neutral', original_sources=[original], corpus_by_id=corpus, corpus_sha256='a'*64)
