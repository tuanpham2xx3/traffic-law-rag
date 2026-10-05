"""Offline AI candidate intake: binding is structural, never adjudication."""
from copy import deepcopy
import hashlib
import importlib.util
import json

import pytest

from tools.eval.calibrated_evidence_protocol import validate_case
from traffic_rag.runtime.evidence_augmentation import validate_augmentation_sidecar


def adapter():
    assert importlib.util.find_spec('tools.eval.calibrated_ai_campaign_v2'), 'AI intake adapter missing'
    from tools.eval.calibrated_ai_campaign_v2 import adapt_ai_candidates
    return adapt_ai_candidates


def jsonl(rows):
    return ''.join(json.dumps(row, ensure_ascii=False) + '\n' for row in rows).encode('utf-8')


def fixtures():
    text = 'Điều 1. Người lái xe phải tuân thủ luật.'
    pin = hashlib.sha256(text.encode('utf-8')).hexdigest()
    native = dict(chunk_id='c1', doc_id='LAW-1', official_symbol='LAW/1', text=text,
                  heading_chain=['Điều 1'], article_path={'article': '1'},
                  page_start=2, page_end=3, content_hash='sha256:' + pin,
                  doc_role='law', enriched_text='This metadata is not the source body.')
    candidate = dict(case_id='ai-1', query='Người lái xe phải làm gì?',
                     required_intents=['Nêu nghĩa vụ.'], expected_facts=['Phải tuân thủ luật.'],
                     citations=[dict(chunk_id='c1', quote='Người lái xe phải tuân thủ luật.')],
                     source_chunk_id='c1', source_doc_id='LAW-1', source_hash=pin,
                     case_type='direct', status='draft_ai_generated',
                     provenance='AI-adjudicated-gemini-via-9router', independent_adjudication=False)
    return candidate, native


def run(candidate=None, native=None, heldout=()):
    default_candidate, default_native = fixtures()
    return adapter()(jsonl([default_candidate if candidate is None else candidate]),
                     jsonl(list(heldout)), jsonl([default_native if native is None else native]))


def test_candidate_becomes_native_case_without_becoming_a_gold_label():
    result = run()
    case = result['cases']['calibration'][0]
    assert validate_case(case) == case
    assert case['raw_question'] == 'Người lái xe phải làm gì?'
    assert case['draft'] == 'Phải tuân thủ luật.'
    assert case['family'] == 'LAW-1'
    assert case['original_sources'][0]['source_pages'] == [2, 3]
    assert case['original_sources'][0]['source_pdf'] is None
    assert case['actual_citations'] == ['c1']
    assert result['labels'] == []
    assert result['ai_only'] is True and result['formal'] is False
    assert result['shadow_only'] is True and result['eligible_for_independent_pilot'] is False
    assert result['dispatch_eligible'] is False
    assert result['provenance']['ai-1']['source_provenance'] == 'AI-adjudicated-gemini-via-9router'
    assert result['provenance']['ai-1']['entailment_verified'] is False


def test_projected_corpus_bytes_and_sidecar_bind_exactly():
    result = run()
    projected = [json.loads(line) for line in result['corpus_jsonl'].decode().splitlines()]
    source = result['cases']['calibration'][0]['original_sources'][0]
    assert projected == [source]
    assert 'content_hash' not in source and 'enriched_text' not in source
    assert result['corpus_sha256'] == hashlib.sha256(result['corpus_jsonl']).hexdigest()
    assert result['input_corpus_sha256'] != result['corpus_sha256']
    checked = validate_augmentation_sidecar(result['sidecars']['calibration']['ai-1'],
        case_id='ai-1', original_sources=[source], corpus_by_id={'c1': source},
        corpus_sha256=result['corpus_sha256'])
    assert checked['augmented_pack']['accepted_additions'] == []


@pytest.mark.parametrize('field,value,reason', [
    ('source_hash', '0' * 64, 'source_hash_mismatch'),
    ('source_doc_id', 'another-law', 'source_doc_mismatch'),
    ('source_chunk_id', 'missing', 'unknown_source'),
    ('provenance', '', 'ai_provenance_required'),
    ('independent_adjudication', True, 'independent_claim_forbidden'),
    ('expected_facts', [], 'invalid_expected_facts'),
    ('required_intents', [], 'invalid_required_intents'),
])
def test_unsafe_candidates_are_rejected_without_silent_promotion(field, value, reason):
    candidate, _ = fixtures()
    candidate[field] = value
    result = run(candidate)
    assert result['cases']['calibration'] == []
    assert result['rejections'][0]['reason'] == reason
    assert result['dispatch_eligible'] is False


def test_inexact_quotes_and_unbound_secondary_citations_are_rejected():
    candidate, _ = fixtures()
    candidate['citations'][0]['quote'] = 'not in the native source'
    assert run(candidate)['rejections'][0]['reason'] == 'citation_quote_mismatch'
    candidate, _ = fixtures()
    candidate['citations'].append(dict(chunk_id='unbound-source', quote='Something'))
    assert run(candidate)['rejections'][0]['reason'] == 'unbound_citation_source'


def test_failed_generation_keeps_original_identity_in_rejection():
    failed = dict(case_id='heldout-source-029', status='generation_failed', error='provider failure')
    result = run(heldout=[failed])
    assert result['rejections'] == [dict(split='heldout', line=1, case_id='heldout-source-029',
                                         reason='generation_failed')]
    assert result['input_counts'] == {'calibration': 1, 'heldout': 1}


def test_real_generation_failure_shape_is_preserved_as_a_failed_row():
    candidate, _ = fixtures()
    candidate.update(case_type='generation_failed', generation_error='JSONDecodeError',
                     query='', expected_facts=[], required_intents=[], citations=[])
    assert run(candidate)['rejections'][0]['reason'] == 'generation_failed'


def test_protocol_valid_but_role_pack_unusable_native_sources_are_rejected():
    _, native = fixtures()
    native['article_path']['unexpected_scope'] = None
    result = run(native=native)
    assert result['cases']['calibration'] == []
    assert result['rejections'][0]['reason'] == 'source_pack_unusable'


def test_duplicate_candidate_ids_are_rejected_across_partitions():
    candidate, _ = fixtures()
    result = run(heldout=[candidate])
    assert result['cases']['heldout'] == []
    assert result['rejections'][0]['reason'] == 'duplicate_case_id'


def test_shared_documents_remain_visible_even_when_chunk_and_text_differ():
    candidate, native = fixtures()
    other = deepcopy(native)
    other.update(chunk_id='c2', text='Điều 2. Nghĩa vụ khác.')
    candidate2 = deepcopy(candidate)
    candidate2.update(case_id='ai-2', source_chunk_id='c2', source_hash=hashlib.sha256(other['text'].encode()).hexdigest(),
                      citations=[dict(chunk_id='c2', quote='Nghĩa vụ khác.')])
    result = adapter()(jsonl([candidate]), jsonl([candidate2]), jsonl([native, other]))
    assert result['overlap']['cross_split_document_ids'] == ['LAW-1']
    assert result['overlap']['cross_split_chunk_ids'] == []
    assert result['overlap']['cross_split_source_sha256'] == []


def test_negative_strata_are_blocked_even_with_24_and_48_bound_drafts():
    candidate, native = fixtures()
    calibration, heldout = [], []
    for split, count in ((calibration, 24), (heldout, 48)):
        for i in range(count):
            row = deepcopy(candidate)
            row['case_id'] = ('cal-' if split is calibration else 'eval-') + str(i)
            split.append(row)
    result = adapter()(jsonl(calibration), jsonl(heldout), jsonl([native]))
    assert result['actual_counts'] == {'calibration': 24, 'heldout': 48, 'labels': 0}
    assert result['strata'] == {'calibration': {'supported': 0, 'contradicted': 0, 'insufficient': 0},
                                 'heldout': {'supported': 0, 'contradicted': 0, 'insufficient': 0}}
    assert 'negative_strata_not_authored' in result['blockers']
    assert 'evidence_policy_labels_missing' in result['blockers']
    assert result['balanced_campaign_ready'] is False


@pytest.mark.parametrize('kind', ['duplicate_source', 'bad_hash', 'bad_locator', 'malformed_json'])
def test_corrupt_corpus_is_fatal_instead_of_partially_adapted(kind):
    candidate, native = fixtures()
    rows = [native]
    if kind == 'duplicate_source':
        rows.append(native)
    if kind == 'bad_hash':
        native.update(source_pages=[1], source_pdf=None, sha256='0' * 64)
    if kind == 'bad_locator':
        native['page_end'] = 0
    raw = b'{\n' if kind == 'malformed_json' else jsonl(rows)
    with pytest.raises(ValueError, match='corpus'):
        adapter()(jsonl([candidate]), b'', raw)


def test_duplicate_json_keys_are_rejected_and_inputs_are_never_mutated():
    candidate, native = fixtures()
    before = deepcopy(candidate), deepcopy(native)
    raw = jsonl([candidate]).replace(b'"case_id": "ai-1"', b'"case_id": "old", "case_id": "ai-1"')
    with pytest.raises(ValueError, match='duplicate'):
        adapter()(raw, b'', jsonl([native]))
    run(candidate, native)
    assert (candidate, native) == before


@pytest.mark.parametrize('field,value', [('doc_id', {'invalid': 'identity'}),
                                        ('article_path', {'article': '1', 'gold_status': 'supported'}),
                                        ('heading_chain', [1])])
def test_unused_corrupt_corpus_sources_are_fatal(field, value):
    candidate, native = fixtures()
    unused = deepcopy(native)
    unused['chunk_id'] = 'unused'
    unused[field] = value
    with pytest.raises(ValueError, match='corpus line 2:'):
        adapter()(jsonl([candidate]), b'', jsonl([native, unused]))


@pytest.mark.parametrize('identity', [{'secret': 'arbitrary payload'}, ['arbitrary'],
                                     'x' * 257, ' spaced ', 'line\nbreak', '', None])
def test_invalid_candidate_identity_does_not_echo_arbitrary_data(identity):
    candidate, _ = fixtures()
    candidate['case_id'] = identity
    result = run(candidate)
    assert result['cases']['calibration'] == []
    assert result['rejections'] == [dict(split='calibration', line=1, case_id=None,
                                         reason='invalid_case_id')]
