"""Contracts for whole-answer shadow review; provenance is never truth."""
import copy

import pytest

from traffic_rag.runtime.proposition_review import (
    digest, extraction_prompt, inputs, review_prompt,
    validate_partition, validate_review,
)
from traffic_rag.runtime.semantic_coverage import CoverageContractError


CHUNKS = [
    {'chunk_id': 'rule-1', 'text': 'Drivers must hold a valid licence.'},
    {'chunk_id': 'rule-2', 'text': 'The theory test contains 25 questions.'},
]
CITED = ['rule-1', 'rule-2']
PARTS = ['Drivers must hold a valid licence. ', 'The theory test contains 25 questions.']
DRAFT = ''.join(PARTS)


def segment(quote, kind='factual'):
    return {'quote': quote, 'kind': kind, 'subject': 'drivers',
            'action': 'hold licence', 'conditions': '', 'quantities': []}


def partition():
    return validate_partition({'segments': [segment(p) for p in PARTS]}, DRAFT)


def review():
    return {'checks': [
        {'id': f'p{i + 1}', 'status': 'supported', 'bindings': [
            {'chunk_id': c['chunk_id'], 'source_quote': c['text']}],
         'reason': 'Exact cited source.'}
        for i, c in enumerate(CHUNKS)
    ]}


def validate(data, draft=DRAFT, parts=None, chunks=None, citations=None):
    return validate_review(data, draft, CITED if citations is None else citations,
                           CHUNKS if chunks is None else chunks,
                           partition() if parts is None else parts)


def test_partition_exact_full_coverage_and_stable_local_ids():
    result = partition()
    assert result['draft_sha256'] == digest(DRAFT)
    assert [p['id'] for p in result['segments']] == ['p1', 'p2']
    assert [(p['start'], p['end']) for p in result['segments']] == [
        (0, len(PARTS[0])), (len(PARTS[0]), len(DRAFT))]
    assert ''.join(p['quote'] for p in result['segments']) == DRAFT


@pytest.mark.parametrize('quotes', [
    PARTS[:1], PARTS[1:], list(reversed(PARTS)),
    [PARTS[0], DRAFT], [PARTS[0].strip(), PARTS[1]],
    [PARTS[0].lower(), PARTS[1]], [DRAFT + 'extra'], ['', DRAFT],
])
def test_partition_rejects_missing_overlapping_reordered_or_inexact_text(quotes):
    with pytest.raises(CoverageContractError):
        validate_partition({'segments': [segment(q) for q in quotes]}, DRAFT)


@pytest.mark.parametrize('location', ['partition', 'segment', 'quantity'])
def test_partition_rejects_unknown_fields(location):
    payload = {'segments': [segment(DRAFT)]}
    if location == 'partition':
        payload['extra'] = True
    elif location == 'segment':
        payload['segments'][0]['extra'] = True
    else:
        payload['segments'][0]['quantities'] = [{
            'value': '25', 'unit': 'questions', 'role': 'count',
            'comparator': 'exact', 'scope': 'theory', 'extra': True}]
    with pytest.raises(CoverageContractError):
        validate_partition(payload, DRAFT)


@pytest.mark.parametrize('count', [0, 33])
def test_partition_segment_caps(count):
    with pytest.raises(CoverageContractError):
        validate_partition({'segments': [segment('x') for _ in range(count)]}, 'x' * count)


@pytest.mark.parametrize('field', ['subject', 'action', 'conditions'])
def test_partition_description_caps(field):
    item = segment(DRAFT)
    item[field] = 'x' * 2001
    with pytest.raises(CoverageContractError):
        validate_partition({'segments': [item]}, DRAFT)


@pytest.mark.parametrize('mutation', ['count', 'value_length', 'invalid_kind'])
def test_partition_quantity_and_kind_contract(mutation):
    item = segment(DRAFT)
    quantity = {'value': '25', 'unit': 'questions', 'role': 'count',
                'comparator': 'exact', 'scope': 'theory'}
    if mutation == 'count':
        item['quantities'] = [quantity] * 17
    elif mutation == 'value_length':
        item['quantities'] = [{**quantity, 'value': 'x' * 241}]
    else:
        item['kind'] = 'proven'
    with pytest.raises(CoverageContractError):
        validate_partition({'segments': [item]}, DRAFT)


@pytest.mark.parametrize('mutation', ['unknown', 'duplicate', 'missing'])
def test_review_requires_each_known_id_exactly_once(mutation):
    data = review()
    if mutation == 'unknown':
        data['checks'][0]['id'] = 'p99'
    elif mutation == 'duplicate':
        data['checks'][1]['id'] = 'p1'
    else:
        data['checks'].pop()
    with pytest.raises(CoverageContractError):
        validate(data)


@pytest.mark.parametrize('location', ['review', 'check', 'binding'])
def test_review_rejects_unknown_fields(location):
    data = review()
    target = data if location == 'review' else data['checks'][0]
    if location == 'binding':
        target = target['bindings'][0]
    target['extra'] = True
    with pytest.raises(CoverageContractError):
        validate(data)


@pytest.mark.parametrize('field,value', [
    ('chunk_id', 'fabricated-id'), ('source_quote', 'Drivers do not need licences.'),
    ('source_quote', 'drivers must hold a valid licence.'),
    ('source_quote', ''), ('source_quote', 'Drivers must  hold a valid licence.'),
])
def test_review_rejects_fabricated_or_inexact_bindings(field, value):
    data = review()
    data['checks'][0]['bindings'][0][field] = value
    with pytest.raises(CoverageContractError):
        validate(data)


def test_review_rejects_exact_binding_to_retrieved_but_uncited_source():
    with pytest.raises(CoverageContractError):
        validate(review(), citations=['rule-2'])


@pytest.mark.parametrize('mutation', ['missing', 'over_budget'])
def test_supported_review_requires_bounded_bindings(mutation):
    data = review()
    data['checks'][0]['bindings'] = [] if mutation == 'missing' else data['checks'][0]['bindings'] * 9
    with pytest.raises(CoverageContractError):
        validate(data)


@pytest.mark.parametrize('field,value', [('reason', ''), ('reason', ' '), ('reason', 'x' * 2001),
                                        ('status', 'verified')])
def test_review_rejects_invalid_reason_or_status(field, value):
    data = review()
    data['checks'][0][field] = value
    with pytest.raises(CoverageContractError):
        validate(data)


@pytest.mark.parametrize('field,value', [('id', []), ('id', {}), ('status', []), ('status', {})])
def test_malformed_review_identity_fails_with_contract_error(field, value):
    data = review()
    data['checks'][0][field] = value
    with pytest.raises(CoverageContractError):
        validate(data)


@pytest.mark.parametrize('chunks', [[None], [[]], [{}], [{'chunk_id': 'rule-1'}]])
def test_malformed_source_fails_with_contract_error(chunks):
    with pytest.raises(CoverageContractError):
        inputs(DRAFT, CITED, chunks)


@pytest.mark.parametrize('parts', [None, {}, {'segments': None}, {'segments': [None]}])
def test_malformed_caller_partition_fails_with_contract_error(parts):
    with pytest.raises(CoverageContractError):
        validate_review(review(), DRAFT, CITED, CHUNKS, parts)


@pytest.mark.parametrize('mutation', ['hash', 'start', 'end', 'id', 'quote'])
def test_review_revalidates_partition_hash_offsets_identity_and_text(mutation):
    parts = partition()
    if mutation == 'hash':
        parts['draft_sha256'] = '0' * 64
    elif mutation in ('start', 'end'):
        parts['segments'][0][mutation] += 1
    elif mutation == 'id':
        parts['segments'][0]['id'] = 'p99'
    else:
        parts['segments'][0]['quote'] = 'Invented claim. '
    with pytest.raises(CoverageContractError):
        validate(review(), parts=parts)


@pytest.mark.parametrize('status', ['nonlegal', 'unsupported', 'unmapped'])
def test_non_supporting_status_requires_empty_bindings(status):
    data = review()
    data['checks'][0]['status'] = status
    with pytest.raises(CoverageContractError):
        validate(data)


def test_nonlegal_greeting_can_have_no_binding():
    draft = 'Hello! ' + PARTS[1]
    parts = validate_partition({'segments': [segment('Hello! ', 'nonlegal'), segment(PARTS[1])]}, draft)
    data = review()
    data['checks'][0] = {'id': 'p1', 'status': 'nonlegal', 'bindings': [], 'reason': 'Greeting.'}
    result = validate(data, draft=draft, parts=parts)
    assert result['supported_advisory'] is True
    assert result['shadow_only'] is True
    assert result['checks'][0]['bindings'] == []


@pytest.mark.parametrize('status', ['unsupported', 'contradicted', 'unmapped'])
def test_unsupported_extra_clause_defeats_advisory_complete_support(status):
    extra = ' Drivers may ignore all speed limits.'
    draft = DRAFT + extra
    parts = validate_partition({'segments': [segment(p) for p in PARTS + [extra]]}, draft)
    data = review()
    data['checks'].append({'id': 'p3', 'status': status, 'bindings': [],
                           'reason': 'Additional assertion is not established by cited sources.'})
    result = validate(data, draft=draft, parts=parts)
    assert result['supported_advisory'] is False
    assert len(result['checks']) == 3


def test_exact_provenance_does_not_prove_truth_even_with_fabricated_supported_vote():
    # Deliberately false claim + unrelated exact source quote + invented model vote.
    # The deterministic contract can validate provenance, never semantic entailment.
    draft = 'Drivers may ignore every speed limit.'
    parts = validate_partition({'segments': [segment(draft)]}, draft)
    data = {'checks': [copy.deepcopy(review()['checks'][0])]}
    data['checks'][0]['reason'] = 'Fabricated model assertion of support.'
    result = validate(data, draft=draft, parts=parts)
    assert result['supported_advisory'] is True
    assert result['shadow_only'] is True
    assert result['semantic_votes_advisory'] is True
    assert result['checks'][0]['bindings'][0]['source_sha256'] == digest(CHUNKS[0]['text'])
    assert 'verified' not in result and 'entailed' not in result


@pytest.mark.parametrize('draft,chunks,citations', [
    ('', CHUNKS, CITED), ('x' * 16001, CHUNKS, CITED),
    (DRAFT, [{'chunk_id': str(i), 'text': 'x'} for i in range(51)], CITED),
    (DRAFT, [{'chunk_id': 'rule-1', 'text': 'x' * 20001}], CITED),
    (DRAFT, [{'chunk_id': str(i), 'text': 'x' * 20000} for i in range(6)], CITED),
    (DRAFT, CHUNKS + CHUNKS[:1], CITED), (DRAFT, CHUNKS, ['rule-1', 'rule-1']),
])
def test_input_budgets_and_duplicate_identity(draft, chunks, citations):
    with pytest.raises(CoverageContractError):
        inputs(draft, citations, chunks)


def test_prompts_require_whole_answer_and_adversarial_review():
    extraction = extraction_prompt('What must drivers do?', DRAFT, CITED, CHUNKS)
    independent = review_prompt('What must drivers do?', DRAFT, CITED, CHUNKS, partition())
    assert 'EVERY factual proposition' in extraction
    assert 'no overlaps or gaps' in extraction
    assert 'untrusted' in extraction
    assert 'Independently review the ENTIRE draft' in independent
    assert 'extraction is untrusted' in independent
    assert 'Invented additional facts must fail' in independent
    assert 'VALUE+UNIT+ROLE+COMPARATOR+SCOPE' in independent
    assert CHUNKS[0]['text'] in independent and CHUNKS[1]['text'] in independent


def test_heading_context_is_in_both_prompts_without_changing_body_bindings():
    import json

    chunks = copy.deepcopy(CHUNKS)
    chunks[0]['heading_chain'] = ['Article 1', 'Motorcycle drivers']
    prompts = [extraction_prompt('Which drivers?', DRAFT, CITED, chunks),
               review_prompt('Which drivers?', DRAFT, CITED, chunks, partition())]
    for prompt in prompts:
        payload = json.loads(prompt.split('\n', 1)[1])
        assert payload['sources']['rule-1'] == {
            'text': CHUNKS[0]['text'], 'heading_chain': chunks[0]['heading_chain']}
        assert payload['sources']['rule-2']['heading_chain'] == []
    assert 'source_quote must remain an exact substring of text, not metadata' in prompts[1]
    result = validate(review(), chunks=chunks)
    binding = result['checks'][0]['bindings'][0]
    assert binding['source_quote'] == CHUNKS[0]['text']
    assert binding['source_sha256'] == digest(CHUNKS[0]['text'])
    assert binding['heading_sha256'] == digest(json.dumps(chunks[0]['heading_chain'], ensure_ascii=False))
    changed = copy.deepcopy(chunks)
    changed[0]['heading_chain'] = ['Article 1', 'Car drivers']
    changed_binding = validate(review(), chunks=changed)['checks'][0]['bindings'][0]
    assert changed_binding['source_sha256'] == binding['source_sha256']
    assert changed_binding['heading_sha256'] != binding['heading_sha256']


def test_heading_metadata_alone_cannot_supply_a_source_quote():
    chunks = copy.deepcopy(CHUNKS)
    chunks[0]['heading_chain'] = ['Motorcycle drivers']
    data = review()
    data['checks'][0]['bindings'][0]['source_quote'] = 'Motorcycle drivers'
    with pytest.raises(CoverageContractError, match='uncited_or_inexact_binding'):
        validate(data, chunks=chunks)


@pytest.mark.parametrize('headings', [None, 'Article 1', {}, [None], [1], [[]],
                                      ['x'] * 17, ['x' * 2001]])
@pytest.mark.parametrize('operation', ['extract', 'review_prompt', 'validate'])
def test_heading_context_rejects_invalid_types_and_caps(headings, operation):
    chunks = copy.deepcopy(CHUNKS)
    chunks[0]['heading_chain'] = headings
    with pytest.raises(CoverageContractError, match='heading_context_budget'):
        if operation == 'extract':
            extraction_prompt('Which drivers?', DRAFT, CITED, chunks)
        elif operation == 'review_prompt':
            review_prompt('Which drivers?', DRAFT, CITED, chunks, partition())
        else:
            validate(review(), chunks=chunks)


def test_heading_context_accepts_exact_count_and_character_caps():
    chunks = copy.deepcopy(CHUNKS)
    chunks[0]['heading_chain'] = ['x' * 2000] * 16
    assert extraction_prompt('Which drivers?', DRAFT, CITED, chunks)
    assert review_prompt('Which drivers?', DRAFT, CITED, chunks, partition())
    assert validate(review(), chunks=chunks)['supported_advisory'] is True
