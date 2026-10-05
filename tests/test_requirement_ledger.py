import copy

import pytest

from traffic_rag.runtime.requirement_ledger import (
    ledger_prompt, repair_prompt, review_prompt, validate_ledger, validate_review,
)
from traffic_rag.runtime.semantic_coverage import CoverageContractError


QUESTION = 'Người thuê ô tô phải đáp ứng điều kiện gì khi lái xe?'
SOURCE = (
    'Người lái ô tô phải đủ tuổi, sức khỏe theo quy định; có giấy phép lái xe '
    'đang còn điểm, còn hiệu lực phù hợp với loại xe đang điều khiển. '
    'Drivers of mopeds are excepted from this licence requirement.'
)
DRAFT = 'Người lái ô tô phải đủ tuổi và có giấy phép lái xe đang còn điểm.'


def pack():
    return {'aspects': [
        {'aspect_id': 'a1', 'role': 'người lái ô tô',
         'requested_query': QUESTION, 'status': 'supported',
         'extractive_supports': [{'chunk_id': 'SOURCE-1',
                                 'quote': 'phải đủ tuổi', 'source_context': SOURCE}]},
        {'aspect_id': 'a2', 'role': 'bên cho thuê',
         'requested_query': 'Bên cho thuê có trách nhiệm gì?', 'status': 'missing',
         'extractive_supports': []},
    ], 'semantic_vote_advisory': True}


def ledger():
    return {'aspects': [
        {'aspect_id': 'a1', 'requirements': [
            {'id': 'r1', 'chunk_id': 'SOURCE-1', 'quote': 'phải đủ tuổi'},
            {'id': 'r2', 'chunk_id': 'SOURCE-1', 'quote': 'sức khỏe theo quy định'},
        ]},
        {'aspect_id': 'a2', 'requirements': []},
    ]}


def review():
    return {'checks': [
        {'requirement_id': 'r1', 'status': 'covered', 'draft_quote': 'phải đủ tuổi'},
        {'requirement_id': 'r2', 'status': 'missing', 'draft_quote': ''},
    ]}


def test_valid_source_ledger_and_advisory_review():
    assert validate_ledger(ledger(), pack()) == ledger()
    result = validate_review(review(), ledger(), DRAFT)
    assert result['complete_advisory'] is False
    assert result['semantic_vote_advisory'] is True


def test_covered_known_requirements_do_not_hide_missing_source_aspect():
    data = ledger()
    payload = {'checks': [{'requirement_id': r['id'], 'status': 'covered',
                          'draft_quote': r['quote']} for r in data['aspects'][0]['requirements']]}
    result = validate_review(payload, data, SOURCE)
    assert result['complete_advisory'] is True  # Only the listed requirements.
    assert result['review_scope'] == 'listed_requirements_only'
    assert result['empty_requirement_aspect_ids'] == ['a2']


def test_partial_source_requires_a_nonempty_ledger():
    sources, data = pack(), ledger()
    sources['aspects'][0]['status'] = 'partial'
    assert validate_ledger(data, sources) == data
    data['aspects'][0]['requirements'] = []
    with pytest.raises(CoverageContractError, match='requirement_coverage_mismatch'):
        validate_ledger(data, sources)


def test_invalid_source_status_cannot_waive_requirements():
    sources = pack()
    sources['aspects'][0]['status'] = 'ignored'
    with pytest.raises(CoverageContractError, match='invalid_requirement_source_status'):
        validate_ledger(ledger(), sources)


@pytest.mark.parametrize('field,value', [
    ('id', 'r17'), ('id', []), ('chunk_id', 'UNKNOWN'), ('chunk_id', {}),
    ('quote', 'sức khỏe không cần theo quy định'), ('quote', []),
])
def test_unknown_ids_forged_spans_and_malformed_requirements(field, value):
    data = ledger()
    data['aspects'][0]['requirements'][0][field] = value
    with pytest.raises(CoverageContractError):
        validate_ledger(data, pack())


@pytest.mark.parametrize('value', ['unknown', [], {}])
def test_unknown_and_unhashable_aspects(value):
    data = ledger()
    data['aspects'][0]['aspect_id'] = value
    with pytest.raises(CoverageContractError):
        validate_ledger(data, pack())


@pytest.mark.parametrize('mutation', ['id', 'quote', 'aspect', 'omit', 'empty_supported'])
def test_duplicate_or_incomplete_requirements(mutation):
    data = ledger()
    rows = data['aspects']
    if mutation == 'id':
        rows[0]['requirements'][1]['id'] = 'r1'
    elif mutation == 'quote':
        rows[0]['requirements'][1]['quote'] = 'phải  đủ tuổi'
    elif mutation == 'aspect':
        rows[1] = copy.deepcopy(rows[0])
    elif mutation == 'omit':
        rows.pop()
    else:
        rows[0]['requirements'] = []
    with pytest.raises(CoverageContractError):
        validate_ledger(data, pack())


def test_missing_aspect_cannot_acquire_source_requirements():
    data = ledger()
    data['aspects'][1]['requirements'] = [
        {'id': 'r3', 'chunk_id': 'SOURCE-1', 'quote': 'phải đủ tuổi'}]
    with pytest.raises(CoverageContractError, match='requirement_coverage_mismatch'):
        validate_ledger(data, pack())


def test_sources_cannot_be_borrowed_from_another_aspect():
    source_pack = pack()
    source_pack['aspects'][1]['status'] = 'partial'
    data = ledger()
    data['aspects'][1]['requirements'] = [
        {'id': 'r3', 'chunk_id': 'SOURCE-1', 'quote': 'phải đủ tuổi'}]
    with pytest.raises(CoverageContractError, match='requirement_not_exact_source'):
        validate_ledger(data, source_pack)


@pytest.mark.parametrize('data', [None, [], {'aspects': {}}, {'aspects': [[], {}]}])
def test_ledger_malformed_shapes_fail_controlled(data):
    with pytest.raises(CoverageContractError):
        validate_ledger(data, pack())


@pytest.mark.parametrize('field,value', [
    ('requirement_id', 'r3'), ('requirement_id', []), ('status', {}),
    ('status', 'approved'), ('draft_quote', 'sức khỏe theo quy định'),
    ('draft_quote', []),
])
def test_review_unknown_id_status_and_forged_draft_span(field, value):
    data = review()
    data['checks'][0][field] = value
    with pytest.raises(CoverageContractError):
        validate_review(data, ledger(), DRAFT)


@pytest.mark.parametrize('value', ['phải đủ tuổi', [], {}])
def test_missing_requires_empty_draft_quote(value):
    data = review()
    data['checks'][1]['draft_quote'] = value
    with pytest.raises(CoverageContractError, match='missing_requirement_quote'):
        validate_review(data, ledger(), DRAFT)


def test_contradicted_requires_real_draft_span():
    data = review()
    data['checks'][1] = {'requirement_id': 'r2', 'status': 'contradicted',
                         'draft_quote': 'Không cần sức khỏe theo quy định'}
    draft = DRAFT + ' Không cần sức khỏe theo quy định.'
    assert not validate_review(data, ledger(), draft)['complete_advisory']
    with pytest.raises(CoverageContractError, match='review_quote_not_in_draft'):
        validate_review(data, ledger(), DRAFT)


@pytest.mark.parametrize('mutation', ['omit', 'duplicate', 'extra_key'])
def test_review_exact_schema_and_complete_checks(mutation):
    data = review()
    if mutation == 'omit':
        data['checks'].pop()
    elif mutation == 'duplicate':
        data['checks'][1] = copy.deepcopy(data['checks'][0])
    else:
        data['checks'][0]['reason'] = 'MODEL_REASON_SENTINEL'
    with pytest.raises(CoverageContractError):
        validate_review(data, ledger(), DRAFT)


def test_ledger_disallows_model_reason_fields():
    data = ledger()
    data['aspects'][0]['requirements'][0]['reason'] = 'MODEL_REASON_SENTINEL'
    with pytest.raises(CoverageContractError):
        validate_ledger(data, pack())


def test_complete_answer_is_advisory_and_needs_no_repair():
    draft = DRAFT + ' Người lái phải đáp ứng sức khỏe theo quy định.'
    data = review()
    data['checks'][1] = {'requirement_id': 'r2', 'status': 'covered',
                         'draft_quote': 'sức khỏe theo quy định'}
    result = validate_review(data, ledger(), draft)
    assert result['complete_advisory'] is True
    assert result['semantic_vote_advisory'] is True
    with pytest.raises(CoverageContractError, match='repair_not_required'):
        repair_prompt(QUESTION, pack(), ledger(), result, draft)


def test_repair_contains_source_conditions_and_excludes_review_reason_and_gold():
    result = validate_review(review(), ledger(), DRAFT)
    result['reason'] = 'MODEL_REASON_SENTINEL'
    result['legacy_gold_metrics'] = {'facts': ['GOLD_FACT_SENTINEL']}
    prompt = repair_prompt(QUESTION, pack(), ledger(), result, DRAFT)
    assert 'ONE answer revision only' in prompt
    assert 'No unbounded retries' in prompt
    assert 'sức khỏe theo quy định' in prompt
    assert 'unresolved_source_requirements' in prompt
    assert 'MODEL_REASON_SENTINEL' not in prompt
    assert 'GOLD_FACT_SENTINEL' not in prompt


def test_prompts_preserve_cumulative_conditions_actor_and_exception_scope():
    prompt = ledger_prompt(QUESTION, pack())
    assert SOURCE in prompt
    assert 'ALL applicable cumulative conditions' in prompt
    assert 'Split independent conditions' in prompt
    assert 'actor, legal action, conditional scope and applicable exceptions' in prompt
    assert 'Do not require exceptions for a different vehicle' in prompt
    assert 'Missing aspects have empty requirements' in prompt
    reviewer = review_prompt(QUESTION, pack(), ledger(), DRAFT)
    assert 'actor, legal action, vehicle, numeric values, polarity' in reviewer
    assert 'Shared words or merely related claims are not coverage' in reviewer
    assert 'untrusted data' in reviewer


def test_pack_metadata_is_not_serialized_in_any_prompt():
    source_pack = pack()
    source_pack['legacy_gold_metrics'] = {'facts': ['GOLD_ROOT_SENTINEL']}
    source_pack['reason'] = 'MODEL_ROOT_SENTINEL'
    for aspect in source_pack['aspects']:
        aspect['gold_required_facts'] = ['GOLD_ASPECT_SENTINEL']
        aspect['reason'] = 'MODEL_ASPECT_SENTINEL'
        for source in aspect['extractive_supports']:
            source['gold_answer'] = 'GOLD_SOURCE_SENTINEL'
            source['reason'] = 'MODEL_SOURCE_SENTINEL'
    result = validate_review(review(), ledger(), DRAFT)
    prompts = [ledger_prompt(QUESTION, source_pack),
               review_prompt(QUESTION, source_pack, ledger(), DRAFT),
               repair_prompt(QUESTION, source_pack, ledger(), result, DRAFT)]
    for prompt in prompts:
        assert SOURCE in prompt
        assert 'SENTINEL' not in prompt
        assert 'legacy_gold_metrics' not in prompt
        assert 'gold_required_facts' not in prompt
