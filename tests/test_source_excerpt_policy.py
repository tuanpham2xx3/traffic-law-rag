from copy import deepcopy
from dataclasses import replace, asdict

import pytest

from test_typed_source_roles import date_chunks, exam_chunk
from test_bounded_response_policy_v2 import fixture as accepted_fixture
from traffic_rag.runtime import source_excerpt_policy as candidate
from traffic_rag.runtime import bounded_response_policy_v2 as legacy
from traffic_rag.runtime.answer_completeness import validate_obligations
from traffic_rag.runtime.semantic_coverage import CoverageContractError


def fixture(exam=False):
    chunks = [exam_chunk()] if exam else date_chunks()
    for c in chunks:
        c['heading_chain'] = ['Thông tin nguồn thử nghiệm']
        c['page_start'] = c['page_end'] = 3
    q = 'Quy định thời gian và điểm thi lý thuyết hạng A1?' if exam else 'Ngày hiệu lực chung và riêng của khoản 3 Điều 10 là khi nào?'
    ledger = validate_obligations({'obligations': [{'id': 'o1', 'kind': 'legal', 'request': q,
                                                   'origin_id': 'question', 'origin_quote': q}]}, q, [])
    # A deliberately unsupported model assertion must not be redisplayed.
    text = 'Thời gian là 999 phút.' if exam else 'Luật này có hiệu lực từ năm 2080.'
    return dict(question=q, trusted_context=[], chunks=chunks, ledger=ledger,
                payload={'units': [{'obligation_id': 'o1', 'status': 'answered', 'text': text,
                                    'bindings': [{'chunk_id': c['chunk_id'], 'source_quote': c['text']}
                                                 for c in chunks]}]})


def run(kw):
    decisions, _ = legacy.verify_units(**kw)
    return candidate.compose_response(**kw, hard_unit_decisions=decisions)


@pytest.mark.parametrize('exam', [False, True])
def test_failed_model_prose_is_not_rendered_or_approved(exam):
    kw = fixture(exam)
    before = deepcopy(kw)
    decisions, _ = legacy.verify_units(**kw)
    baseline = legacy.compose_response(**kw, hard_unit_decisions=decisions)
    out = candidate.compose_response(**kw, hard_unit_decisions=decisions)
    assert out['disposition'] == 'source_excerpt'
    for key in ('answer', 'citations', 'accepted_units', 'gap_units', 'end_session'):
        assert out[key] == baseline[key]
    assert kw['payload']['units'][0]['text'] not in out['display_answer']
    assert candidate.INTRO in out['display_answer'] and candidate.NOTICE in out['display_answer']
    assert not out['fully_answered'] and not out['may_override_guard']
    assert not out['complete_proposition_coverage_verified']
    assert not out['session_persistence_tested']
    assert kw == before


def test_source_body_and_heading_provenance_and_output_partition():
    kw = fixture()
    out = run(kw)
    for x in out['source_excerpts']:
        source = next(c for c in kw['chunks'] if c['chunk_id'] == x['chunk_id'])
        assert source['text'][x['source_start']:x['source_end']] == x['quote']
        assert x['heading_chain'] == source['heading_chain']
        assert x['source_sha256'] == candidate._hash(source)
        assert not x['relevance_verified'] and not x['current_validity_verified']
        assert not x['pdf_resolution_verified']
    assert '\n\n'.join(p['text'] for p in out['display_parts']) == out['display_answer']
    for p in out['display_parts']:
        assert out['display_answer'][p['start']:p['end']] == p['text']


def test_accepted_unit_and_citation_parity():
    kw = accepted_fixture()
    decisions, _ = legacy.verify_units(**kw)
    before = legacy.compose_response(**kw, hard_unit_decisions=decisions)
    after = candidate.compose_response(**kw, hard_unit_decisions=decisions)
    assert after['disposition'] == before['disposition'] == 'answered'
    assert after['display_answer'] == after['answer'] == before['answer']
    assert after['accepted_units'] == before['accepted_units']
    assert after['citations'] == before['citations']
    assert not after['source_excerpts']


def test_missing_decision_is_gap_not_excerpt():
    out = candidate.compose_response(**fixture(), hard_unit_decisions=[])
    assert out['disposition'] == 'evidence_gap' and not out['source_excerpts']


@pytest.mark.parametrize('mutation', ['dict', 'verdict', 'source', 'heading', 'context'])
def test_forged_or_stale_decisions_do_not_enable_fallback(mutation):
    kw = fixture()
    decisions, _ = legacy.verify_units(**kw)
    if mutation == 'dict': decisions = [asdict(decisions[0])]
    if mutation == 'verdict': decisions = [replace(decisions[0], verdict='passed')]
    if mutation == 'source': kw['chunks'][0]['official_symbol'] = '99/1999/QH10'
    if mutation == 'heading': kw['chunks'][0]['heading_chain'] = ['Phạm vi khác']
    if mutation == 'context': kw['trusted_context'] = [{'id': 'turn1', 'text': 'Một câu mới.'}]
    with pytest.raises(CoverageContractError):
        candidate.compose_response(**kw, hard_unit_decisions=decisions)


def test_only_bound_sources_no_admission_union_shortcut():
    kw = fixture()
    # Bind only the general clause. The unbound exception is admitted but must
    # not be grafted onto the source bundle to hide a missing link.
    kw['payload']['units'][0]['bindings'] = kw['payload']['units'][0]['bindings'][:1]
    out = run(kw)
    assert not out['source_excerpts']
    assert out['disposition'] == 'evidence_gap'


@pytest.mark.parametrize('mutation', ['mixed_doc', 'wrong_ordinal', 'wrong_ordinal_glued', 'unsupported_body', 'missing_identity'])
def test_bad_source_bundle_cannot_render_excerpt(mutation):
    kw = fixture()
    c = kw['chunks'][1]
    if mutation == 'mixed_doc': c['doc_id'] = 'OTHER'
    if mutation == 'wrong_ordinal': c['text'] = c['text'].replace('2. Khoản', '3. Khoản')
    if mutation == 'wrong_ordinal_glued': c['text'] = c['text'].replace('2. Khoản', '3.Khoản')
    if mutation == 'unsupported_body': c['text'] += ' Không áp dụng trong các trường hợp khác.'
    if mutation == 'missing_identity': c['official_symbol'] = ''
    kw['payload']['units'][0]['bindings'][1]['source_quote'] = c['text']
    assert not run(kw)['source_excerpts']


def test_unrelated_topic_is_not_certified_as_covered():
    kw = fixture()
    kw['question'] = 'Đăng ký tàu thủy ở đâu?'
    kw['ledger'] = validate_obligations({'obligations': [{'id': 'o1', 'kind': 'legal',
        'request': kw['question'], 'origin_id': 'question', 'origin_quote': kw['question']}]}, kw['question'], [])
    out = run(kw)
    # A labelled retrieved excerpt is permitted, NEVER a relevant answer proof.
    assert not out['source_excerpt_relevance_verified']
    assert not out['accepted_units'] and out['gap_units'] == ['o1']


def test_context_origin_does_not_become_a_new_answer_by_fallback():
    kw = fixture()
    ctx = [{'id': 'turn1', 'text': kw['question']}]
    q = 'Hỏi tiếp được không?'
    ledger = validate_obligations({'obligations': [{'id': 'o1', 'kind': 'legal',
        'request': ctx[0]['text'], 'origin_id': 'turn1', 'origin_quote': ctx[0]['text']}]}, q, ctx)
    kw.update(question=q, trusted_context=ctx, ledger=ledger)
    assert not run(kw)['source_excerpts']


@pytest.mark.parametrize('mutation', ['deep_metadata', 'large_metadata', 'large_heading', 'too_many_units'])
def test_budget_rejection_precedes_legacy_hashing(mutation, monkeypatch):
    kw = fixture()
    if mutation == 'deep_metadata':
        extra = 'x'
        for _ in range(15): extra = {'next': extra}
        kw['chunks'][0]['metadata'] = extra
    if mutation == 'large_metadata': kw['chunks'][0]['metadata'] = 'x' * 70000
    if mutation == 'large_heading': kw['chunks'][0]['heading_chain'] = ['x' * 2001]
    if mutation == 'too_many_units': kw['payload']['units'] *= 9
    def fail(**kwargs): raise AssertionError('legacy_should_not_be_called')
    monkeypatch.setattr(legacy, 'compose_response', fail)
    with pytest.raises(CoverageContractError):
        candidate.compose_response(**kw, hard_unit_decisions=[])


def test_combined_excerpt_budget_cannot_silently_trim_exception(monkeypatch):
    kw = fixture()
    monkeypatch.setattr(candidate, 'MAX_OUTPUT_SOURCE_CHARS', 10)
    out = run(kw)
    assert not out['source_excerpts']
    assert out['excerpt_diagnostics'][0]['reason'] == 'combined_excerpt_budget'


def test_limitation_no_binding_no_fallback():
    kw = fixture()
    kw['payload']['units'][0].update(status='limitation', bindings=[])
    assert not run(kw)['source_excerpts']
