import copy
import pytest

from traffic_rag.runtime.semantic_coverage import (
    CoverageContractError, assessor_prompt, evidence_payload,
    retrieve_aspects, validate_coverage, validate_plan, repair_plan_prompt, validate_repair_plan,
)

QUESTION = 'Người thuê xe tự lái và bên cho thuê cần điều kiện gì?'
PLAN = {'aspects': [
    {'id': 'a1', 'source_span': 'Người thuê xe tự lái', 'role': 'người thuê', 'query': 'Người thuê xe tự lái cần điều kiện gì?'},
    {'id': 'a2', 'source_span': 'bên cho thuê', 'role': 'bên cho thuê', 'query': 'Bên cho thuê xe tự lái cần điều kiện gì?'},
]}
CHUNKS = [{'chunk_id': 'ND-1::dieu_1', 'text': 'Người thuê xe phải có giấy phép lái xe phù hợp.'}]

def coverage():
    return {'coverage': [
        {'aspect_id': 'a1', 'status': 'supported', 'supports': [{'chunk_id': CHUNKS[0]['chunk_id'], 'quote': CHUNKS[0]['text']}], 'reason': 'Có câu trích nguồn.'},
        {'aspect_id': 'a2', 'status': 'missing', 'supports': [], 'reason': 'Chưa có nguồn.'},
    ]}

def test_valid_plan_and_exact_spans():
    assert validate_plan(PLAN, QUESTION) == PLAN
    result = validate_coverage(coverage(), PLAN, CHUNKS)
    assert result['span_validation_passed'] and result['semantic_vote_advisory']

@pytest.mark.parametrize('field,value', [('query', 'Mức phạt 500000 đồng'), ('query', 'TT-79-2024::dieu_3'), ('source_span', 'không có trong câu')])
def test_planner_rejects_invented_targets(field, value):
    plan = copy.deepcopy(PLAN)
    plan['aspects'][0][field] = value
    with pytest.raises(CoverageContractError):
        validate_plan(plan, QUESTION)

@pytest.mark.parametrize('field,value', [('aspect_id', []), ('status', {}), ('supports', 'invalid'), ('reason', '')])
def test_malformed_fields_fail_controlled(field, value):
    data = coverage()
    data['coverage'][0][field] = value
    with pytest.raises(CoverageContractError):
        validate_coverage(data, PLAN, CHUNKS)

@pytest.mark.parametrize('field,value', [('chunk_id', []), ('chunk_id', 'unknown'), ('quote', 'Người thuê xe không phải có giấy phép lái xe phù hợp.')])
def test_fabricated_support_rejected(field, value):
    data = coverage()
    data['coverage'][0]['supports'][0][field] = value
    with pytest.raises(CoverageContractError):
        validate_coverage(data, PLAN, CHUNKS)

def test_missing_duplicate_and_status_mismatch():
    for data in ({'coverage': coverage()['coverage'][:1]}, {'coverage': [coverage()['coverage'][0]] * 2}):
        with pytest.raises(CoverageContractError):
            validate_coverage(data, PLAN, CHUNKS)
    data = coverage()
    data['coverage'][0]['status'] = 'missing'
    with pytest.raises(CoverageContractError):
        validate_coverage(data, PLAN, CHUNKS)

def test_fair_bounded_merge_retains_original_and_each_role():
    def retrieve(query):
        prefix = 'original' if query == QUESTION else ('renter' if query.startswith('Người') else 'owner')
        return {'candidate_pool_ids': [f'{prefix}-{i}' for i in range(50)]}
    result = retrieve_aspects(QUESTION, PLAN, retrieve, budget=6)
    assert result['candidate_pool_ids'] == ['original-0', 'renter-0', 'owner-0', 'original-1', 'renter-1', 'owner-1']
    assert len(retrieve_aspects(QUESTION, PLAN, retrieve)['candidate_pool_ids']) == 50

@pytest.mark.parametrize('result', [None, {'ok': False}, {'error': 'failed'}, {'candidate_pool_ids': 'bad'}, {'candidate_pool_ids': [[]]}])
def test_retrieval_errors_do_not_disappear(result):
    with pytest.raises(CoverageContractError):
        retrieve_aspects(QUESTION, PLAN, lambda _: result)

def test_context_budget_and_metadata_not_support():
    with pytest.raises(CoverageContractError):
        evidence_payload(CHUNKS * 51)
    data = coverage()
    data['coverage'][0]['supports'][0]['quote'] = 'metadata fabricated quote'
    with pytest.raises(CoverageContractError):
        validate_coverage(data, PLAN, [{**CHUNKS[0], 'metadata': 'metadata fabricated quote'}])
    assert 'SHADOW' in assessor_prompt(QUESTION, PLAN, CHUNKS)

def test_quote_presence_does_not_prove_role():
    # Wrong-role evidence can have a valid span. Never treat this contract as semantic authority.
    data = coverage()
    data['coverage'][1] = {**data['coverage'][0], 'aspect_id': 'a2'}
    assert validate_coverage(data, PLAN, CHUNKS)['semantic_vote_advisory'] is True

@pytest.mark.parametrize('question', [None, [], '', 'x' * 8001])
def test_question_limits(question):
    with pytest.raises(CoverageContractError):
        validate_plan(PLAN, question)

@pytest.mark.parametrize('chunks', [None, {}, [None], [[]]])
def test_evidence_shapes(chunks):
    with pytest.raises(CoverageContractError):
        evidence_payload(chunks)

def test_assessor_explicitly_separates_legal_actions():
    prompt = assessor_prompt(QUESTION, PLAN, CHUNKS)
    assert 'actor AND legal action' in prompt
    assert 'agreement does not by itself prove eligibility' in prompt

def test_bounded_repair_only_changes_missing_query():
    repaired = copy.deepcopy(PLAN)
    repaired['aspects'][1]['query'] = 'Điều kiện kinh doanh cho thuê xe tự lái là gì?'
    assert validate_repair_plan(repaired, QUESTION, PLAN, ['a2']) == repaired
    prompt = repair_plan_prompt(QUESTION, PLAN, ['a2'])
    assert 'ONE bounded' in prompt and 'sources' not in prompt

@pytest.mark.parametrize('field,value', [('role', 'khác'), ('source_span', 'Người thuê xe tự lái'), ('id', 'a3')])
def test_repair_cannot_change_scope(field, value):
    repaired = copy.deepcopy(PLAN)
    repaired['aspects'][1][field] = value
    with pytest.raises(CoverageContractError):
        validate_repair_plan(repaired, QUESTION, PLAN, ['a2'])

def test_repair_cannot_change_supported_query():
    repaired = copy.deepcopy(PLAN)
    repaired['aspects'][0]['query'] = 'Người thuê xe có quyền gì?'
    with pytest.raises(CoverageContractError):
        validate_repair_plan(repaired, QUESTION, PLAN, ['a2'])

@pytest.mark.parametrize('missing', [[], ['unknown'], [['a1']], ['a1', 'a1'], None])
def test_repair_missing_ids_validated(missing):
    with pytest.raises(CoverageContractError):
        repair_plan_prompt(QUESTION, PLAN, missing)
