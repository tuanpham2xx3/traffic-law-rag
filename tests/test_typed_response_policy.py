from copy import deepcopy
from dataclasses import asdict, replace

import pytest
from test_typed_question_coverage import QUERY
from test_date_statement_verifier import sources
from test_bounded_response_policy_v2 import fixture as accepted_fixture
from traffic_rag.runtime import typed_response_policy as candidate
from traffic_rag.runtime import bounded_response_policy_v2 as legacy
from traffic_rag.runtime.answer_completeness import validate_obligations
from traffic_rag.runtime.semantic_coverage import CoverageContractError


def fixture(q=QUERY):
    cs = sources()
    ledger = validate_obligations({'obligations': [{'id': 'o1', 'kind': 'legal',
        'request': q, 'origin_id': 'question', 'origin_quote': q}]}, q, [])
    return dict(question=q, trusted_context=[], chunks=cs, ledger=ledger,
        payload={'units': [{'obligation_id': 'o1', 'status': 'answered',
            'text': 'Luật này có hiệu lực từ năm 2080.',
            'bindings': [{'chunk_id': cs[1]['chunk_id'], 'source_quote': cs[1]['text']}]}]})


def run(kw):
    decisions, _ = legacy.verify_units(**kw)
    return candidate.compose_response(**kw, hard_unit_decisions=decisions)


def test_repair_is_new_proved_answer_not_old_prose_approval():
    kw = fixture()
    frozen = deepcopy(kw)
    r = run(kw)
    assert r['candidate_disposition'] == 'source_relative_repaired'
    assert r['legacy']['gap_units'] == ['o1'] and not r['legacy']['accepted_units']
    assert '2080' not in r['display_answer']
    assert len(r['candidate_citations']) == 2 and len(r['repairs'][0]['added_citations']) == 1
    assert r['repairs'][0]['question_coverage_verified']
    assert not r['repairs'][0]['original_model_prose_approved']
    assert not r['may_override_guard'] and not r['current_validity_verified']
    assert candidate.NOTICE in r['display_answer'] and not r['end_session']
    assert kw == frozen


def test_accepted_legacy_output_has_no_repair_or_change():
    kw = accepted_fixture()
    d, _ = legacy.verify_units(**kw)
    before = legacy.compose_response(**kw, hard_unit_decisions=d)
    r = candidate.compose_response(**kw, hard_unit_decisions=d)
    assert r['legacy'] == before and r['display_answer'] == before['answer']
    assert not r['repairs'] and not r['repair_attempts']


def test_extra_intent_is_not_silently_dropped_even_with_single_model_obligation():
    r = run(fixture(QUERY + ' Và mức phạt là bao nhiêu?'))
    assert not r['repairs'] and r['legacy']['gap_units']


def test_multiple_matching_source_bundles_ambiguous_not_best_of():
    kw = fixture()
    duplicate = deepcopy(kw['chunks'])
    for c in duplicate:
        c['chunk_id'] += '-copy'
    kw['chunks'] += duplicate
    assert not run(kw)['repairs']


def test_missing_server_decision_does_not_repair():
    r = candidate.compose_response(**fixture(), hard_unit_decisions=[])
    assert not r['repairs']


@pytest.mark.parametrize('mutation', ['dict', 'verdict', 'source', 'heading', 'context'])
def test_stale_or_forged_decisions_cannot_enable_repair(mutation):
    kw = fixture()
    d, _ = legacy.verify_units(**kw)
    if mutation == 'dict': d = [asdict(d[0])]
    if mutation == 'verdict': d = [replace(d[0], verdict='passed')]
    if mutation == 'source': kw['chunks'][0]['official_symbol'] = '42/2030/QH15'
    if mutation == 'heading': kw['chunks'][0]['heading_chain'] = ['Nguồn khác']
    if mutation == 'context': kw['trusted_context'] = [{'id': 'turn1', 'text': 'Khác'}]
    with pytest.raises(CoverageContractError):
        candidate.compose_response(**kw, hard_unit_decisions=d)


@pytest.mark.parametrize('q', ['x' * 70000, {}, False], ids=['oversized', 'dict', 'bool'])
def test_proposal_input_shapes_bounded(q):
    r = candidate.propose_typed_repair(question=q, trusted_context=[], chunks=sources())
    assert r['status'] == 'unknown'


def test_repair_cannot_infer_coverage_from_model_request():
    kw = fixture('Phạt bao nhiêu tiền?')
    kw['ledger']['obligations'][0]['request'] = QUERY
    assert not run(kw)['repairs']


def test_two_model_units_cannot_block_independent_complete_query_proof():
    kw = fixture()
    origin = kw['question'].split(', và ')
    kw['ledger'] = validate_obligations({'obligations': [
        {'id': 'o1', 'kind': 'legal', 'request': origin[0], 'origin_id': 'question', 'origin_quote': origin[0]},
        {'id': 'o2', 'kind': 'legal', 'request': origin[1], 'origin_id': 'question', 'origin_quote': origin[1]}]}, kw['question'], [])
    unit = kw['payload']['units'][0]
    kw['payload']['units'] = [unit, {**deepcopy(unit), 'obligation_id': 'o2'}]
    r = run(kw)
    assert r['repairs'][0]['covered_unit_ids'] == ['o1', 'o2']
    assert '2080' not in r['display_answer']
    assert not r['legacy']['accepted_units'] and r['candidate_disposition'] == 'source_relative_repaired'


def test_ambiguous_document_acronym_is_not_a_full_question_certificate():
    kw = fixture('Thời điểm có hiệu lực chung của Luật ATĐB 2024 và thời điểm riêng của khoản 3 Điều 10 quy định ra sao?')
    assert not run(kw)['repairs']
