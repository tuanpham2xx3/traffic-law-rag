"""Synthetic contracts, without corpus or evaluation data."""
import copy
import pytest
from traffic_rag.runtime.answer_completeness import validate_obligations
from traffic_rag.runtime.query_intent_audit import validate_intents
from traffic_rag.runtime.semantic_coverage import CoverageContractError

QUESTION = 'Compare bicycle and scooter.'

def intent(iid, quote):
    return {'id': iid, 'request': quote, 'origin_id': 'raw_question', 'origin_quote': quote,
            'interpretations': {f: {'value': None, 'basis': 'unknown', 'origin_id': None,
                                   'origin_quote': None} for f in ('actor', 'action', 'class', 'purpose', 'target')},
            'user_facts': [], 'assistant_references': [], 'unknowns': ['unspecified'], 'corrections': []}

def ledgers():
    primary = validate_obligations({'obligations': [{'id': 'o1', 'kind': 'legal',
        'request': 'bicycle', 'origin_id': 'question', 'origin_quote': 'bicycle'}]}, QUESTION, [])
    independent = validate_intents({'intents': [intent('i1', 'bicycle'), intent('i2', 'scooter')]}, QUESTION, [])
    return primary, independent

def test_two_vehicles_preserve_omission_and_native_origins():
    from traffic_rag.runtime.intent_origin_correspondence import compare_native_ledgers
    primary, independent = ledgers()
    result = compare_native_ledgers(primary, independent, QUESTION, [])
    assert result['obligations'] == primary
    assert result['independent_intents'] == independent
    assert result['proposed_correspondence'][0]['primary_ids'] == ['o1']
    assert result['proposed_correspondence'][0]['independent_ids'] == ['i1']
    assert result['proposed_correspondence'][0]['semantic_equivalence_verified'] is False
    assert result['independent_only_ids'] == ['i2']
    assert result['disputed'] is True

def test_decomposition_remains_disputed():
    from traffic_rag.runtime.intent_origin_correspondence import compare_native_ledgers
    primary, independent = ledgers()
    independent = validate_intents({'intents': [intent('i1', 'bicycle'), intent('i2', 'bicycle')]}, QUESTION, [])
    result = compare_native_ledgers(primary, independent, QUESTION, [])
    assert result['discrepancies'][0]['reason'] == 'unequal_decomposition'

def handling(status='addressed'):
    return {'intent_id': 'i1', 'status': status, 'draft_quote': 'Bicycle answer.',
            'bindings': [{'chunk_id': 's1', 'source_quote': 'Bicycle source.'}],
            'limitation_code': None, 'reason_provenance': []}

def test_handling_requires_every_intent_without_positive_acceptance():
    from traffic_rag.runtime.intent_origin_correspondence import validate_intent_handling
    _, independent = ledgers()
    missing = {**handling('missing'), 'intent_id': 'i2', 'draft_quote': '', 'bindings': []}
    result = validate_intent_handling({'checks': [handling(), missing]}, independent,
                                     'Bicycle answer.', {'s1': 'Bicycle source.'})
    assert result['unresolved_intent_ids'] == ['i2']
    assert result['semantic_votes_advisory'] is True
    assert result['may_override_guard'] is False
    for rows in ([handling()], [handling(), handling()], [handling(), {**missing, 'intent_id': 'i3'}]):
        with pytest.raises(CoverageContractError):
            validate_intent_handling({'checks': rows}, independent, 'Bicycle answer.', {'s1': 'Bicycle source.'})

def test_altered_spans_and_fixed_limitation():
    from traffic_rag.runtime.intent_origin_correspondence import validate_intent_handling, LIMITATIONS
    independent = validate_intents({'intents': [intent('i1', 'bicycle')]}, QUESTION, [])
    limited = {**handling('limited'), 'draft_quote': LIMITATIONS['insufficient_evidence'],
        'bindings': [], 'limitation_code': 'insufficient_evidence',
        'reason_provenance': [{'origin_id': 'raw_question', 'origin_quote': 'bicycle'}]}
    validate_intent_handling({'checks': [limited]}, independent, limited['draft_quote'], {})
    for key, value in [('draft_quote', 'The user owns a bicycle.'), ('limitation_code', 'invented'),
                       ('reason_provenance', [{'origin_id': 'assistant', 'origin_quote': 'bicycle'}])]:
        bad = {**limited, key: value}
        with pytest.raises(CoverageContractError):
            validate_intent_handling({'checks': [bad]}, independent, bad['draft_quote'], {})
    for key, value in [('draft_quote', 'changed'), ('bindings', [{'chunk_id': 's1', 'source_quote': 'changed'}])]:
        with pytest.raises(CoverageContractError):
            validate_intent_handling({'checks': [{**handling(), key: value}]}, independent,
                                    'Bicycle answer.', {'s1': 'Bicycle source.'})

def test_native_schema_drift_and_assistant_fact_rejected():
    from traffic_rag.runtime.intent_origin_correspondence import compare_native_ledgers
    primary, independent = ledgers()
    bad = copy.deepcopy(independent)
    bad['intents'][0]['user_facts'] = [{'origin_id': 'a1', 'origin_quote': 'bicycle'}]
    with pytest.raises(CoverageContractError):
        compare_native_ledgers(primary, bad, QUESTION, [{'id': 'a1', 'role': 'assistant_reference', 'text': 'bicycle'}])
    primary['version'] = 'altered'
    with pytest.raises(CoverageContractError):
        compare_native_ledgers(primary, independent, QUESTION, [])

def test_unknown_has_no_answer_span_and_extra_acceptance_flags_rejected():
    from traffic_rag.runtime.intent_origin_correspondence import validate_intent_handling
    independent = validate_intents({'intents': [intent('i1', 'bicycle')]}, QUESTION, [])
    unknown = {**handling('unknown'), 'draft_quote': '', 'bindings': []}
    result = validate_intent_handling({'checks': [unknown]}, independent, 'Pending.', {})
    assert result['unresolved_intent_ids'] == ['i1']
    assert not {'accepted', 'complete_advisory', 'all_requests_answered'} & result.keys()
    for row in ({**unknown, 'draft_quote': 'Pending.'}, {**unknown, 'accepted': True}):
        with pytest.raises(CoverageContractError):
            validate_intent_handling({'checks': [row]}, independent, 'Pending.', {})

def test_native_semantic_dimensions_and_context_are_not_normalized():
    from traffic_rag.runtime.intent_origin_correspondence import compare_native_ledgers
    turns = [{'id': 't1', 'role': 'user', 'text': 'bicycle'}]
    row = intent('i1', 'bicycle')
    row['origin_id'] = 't1'
    row['interpretations']['actor'] = {'value': 'proposed actor', 'basis': 'interpretation',
        'origin_id': 't1', 'origin_quote': 'bicycle'}
    independent = validate_intents({'intents': [row]}, QUESTION, turns)
    primary = validate_obligations({'obligations': [{'id': 'o1', 'kind': 'legal',
        'request': 'another reading', 'origin_id': 't1', 'origin_quote': 'bicycle'}]}, QUESTION,
        [{'id': 't1', 'text': 'bicycle'}])
    result = compare_native_ledgers(primary, independent, QUESTION, turns)
    assert result['proposed_correspondence'][0]['origin_id'] == 't1'
    assert result['proposed_correspondence'][0]['status'] == 'disputed'
    assert result['independent_intents']['intents'][0]['interpretations'] == row['interpretations']
    result['independent_intents']['intents'][0]['unknowns'].clear()
    assert independent['intents'][0]['unknowns']

@pytest.mark.parametrize('foreign_question,foreign_turns', [
    ('Describe bicycle.', []),
    (QUESTION, [{'id': 'foreign_t1', 'role': 'user', 'text': 'Foreign context.'}]),
])
def test_foreign_self_consistent_ledger_requires_external_query_context_binding(
        foreign_question, foreign_turns):
    from traffic_rag.runtime.intent_origin_correspondence import (
        compare_native_ledgers, validate_intent_handling)
    primary, _ = ledgers()
    foreign = validate_intents({'intents': [intent('i1', 'bicycle')]},
                               foreign_question, foreign_turns)
    # The handling-only API lacks actual question/context. Its validation of
    # internally consistent embedded inputs must never be treated as binding.
    result = validate_intent_handling({'checks': [handling()]}, foreign,
                                     'Bicycle answer.', {'s1': 'Bicycle source.'})
    assert result['independent_intents'] == foreign
    assert result['semantic_votes_advisory'] is True
    assert result['shadow_only'] is True
    assert result['may_override_guard'] is False
    assert result['formal_proof'] is False
    assert not {'accepted', 'complete_advisory', 'all_requests_answered'} & result.keys()
    with pytest.raises(CoverageContractError, match='intent_query_drift'):
        compare_native_ledgers(primary, foreign, QUESTION, [])
