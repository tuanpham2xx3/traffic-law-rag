import copy
import pytest
from traffic_rag.runtime.bounded_response_policy import compose_response, unit_digest, GAP, CONVERSATION
from traffic_rag.runtime.evidence_bound_answer import validate_answer
from traffic_rag.runtime.answer_completeness import validate_obligations
from traffic_rag.runtime.semantic_coverage import CoverageContractError


def fixture():
    question = 'Thủ tục đăng ký xe và phí sử dụng đường bộ?'
    context = []
    ledger = validate_obligations({'obligations': [
        {'id': 'o1', 'kind': 'legal', 'request': 'Thủ tục đăng ký xe', 'origin_id': 'question', 'origin_quote': 'Thủ tục đăng ký xe'},
        {'id': 'o2', 'kind': 'legal', 'request': 'phí sử dụng đường bộ', 'origin_id': 'question', 'origin_quote': 'phí sử dụng đường bộ'},
    ]}, question, context)
    chunks = [{'chunk_id': 'TT-79-2024-BCA::dieu_26::0001', 'text': 'Chủ xe kê khai đăng ký xe.'}]
    payload = {'units': [
        {'obligation_id': 'o1', 'status': 'answered', 'text': 'Chủ xe kê khai đăng ký xe.',
         'bindings': [{'chunk_id': chunks[0]['chunk_id'], 'source_quote': chunks[0]['text']}]},
        {'obligation_id': 'o2', 'status': 'limitation', 'text': 'Phí năm 2026 là 999 triệu đồng.', 'bindings': []},
    ]}
    kwargs = dict(question=question, trusted_context=context, chunks=chunks, ledger=ledger, payload=payload)
    draft = validate_answer(**kwargs)
    decision = {'unit_id': 'o1', 'unit_sha256': unit_digest(draft['units'][0]),
                'query_sha256': draft['query_sha256'], 'verdict': 'passed', 'authority': 'hard_verifier'}
    return kwargs, decision


def test_partial_keeps_verified_part_but_never_model_limitation_prose():
    kwargs, d = fixture()
    before = copy.deepcopy(kwargs)
    result = compose_response(**kwargs, hard_unit_decisions=[d])
    assert result['disposition'] == 'partial'
    assert '999' not in result['answer'] and '2026' not in result['answer']
    assert result['answer'].endswith(GAP) and result['citations'] == [kwargs['chunks'][0]['chunk_id']]
    assert result['accepted_units'] == ['o1'] and result['gap_units'] == ['o2']
    assert not result['end_session'] and kwargs == before


@pytest.mark.parametrize('verdict', ['rejected', 'unknown'])
def test_no_verified_fact_is_gap_not_legal_refusal(verdict):
    kwargs, d = fixture()
    d['verdict'] = verdict
    result = compose_response(**kwargs, hard_unit_decisions=[d])
    assert result['disposition'] == 'evidence_gap' and result['answer'] == GAP
    assert result['citations'] == [] and not result['end_session']


def test_absent_decisions_fail_closed_to_gap():
    kwargs, _ = fixture()
    assert compose_response(**kwargs, hard_unit_decisions=[])['disposition'] == 'evidence_gap'


@pytest.mark.parametrize('field,value', [('query_sha256', 'wrong'), ('unit_sha256', 'wrong'),
                                       ('authority', 'gemini_advisory'), ('unit_id', 'other')])
def test_cross_query_unit_or_advisory_votes_cannot_grant_acceptance(field, value):
    kwargs, d = fixture()
    d[field] = value
    with pytest.raises(CoverageContractError):
        compose_response(**kwargs, hard_unit_decisions=[d])


def test_duplicate_decisions_rejected():
    kwargs, d = fixture()
    with pytest.raises(CoverageContractError):
        compose_response(**kwargs, hard_unit_decisions=[d, d])


def test_conversation_never_renders_model_legal_assertions():
    q = 'hỏi thêm được ko'
    ledger = validate_obligations({'obligations': [{'id': 'o1', 'kind': 'conversational', 'request': q, 'origin_id': 'question', 'origin_quote': q}]}, q, [])
    result = compose_response(question=q, trusted_context=[], chunks=[], ledger=ledger,
                              payload={'units': [{'obligation_id': 'o1', 'status': 'conversational',
                                                  'text': 'Lái xe say rượu luôn được miễn phạt.', 'bindings': []}]},
                              hard_unit_decisions=[])
    assert result['disposition'] == 'conversational' and result['answer'] == CONVERSATION
    assert not result['end_session'] and result['citations'] == []


def test_complete_verified_answer_has_no_gap_template():
    kwargs, d = fixture()
    kwargs['payload']['units'][1] = copy.deepcopy(kwargs['payload']['units'][0])
    kwargs['payload']['units'][1]['obligation_id'] = 'o2'
    draft = validate_answer(**kwargs)
    d2 = {**d, 'unit_id': 'o2', 'unit_sha256': unit_digest(draft['units'][1])}
    result = compose_response(**kwargs, hard_unit_decisions=[d, d2])
    assert result['disposition'] == 'answered' and GAP not in result['answer']
    assert len(result['citations']) == 1


def test_changed_text_cannot_reuse_passed_decision():
    kwargs, d = fixture()
    kwargs['payload']['units'][0]['text'] = 'Xe luôn được miễn phí.'
    with pytest.raises(CoverageContractError, match='hard_decision_drift'):
        compose_response(**kwargs, hard_unit_decisions=[d])


def test_context_change_cannot_reuse_decision():
    kwargs, d = fixture()
    kwargs['trusted_context'] = [{'id': 'turn1', 'text': 'Tôi hỏi về xe máy.'}]
    kwargs['ledger'] = validate_obligations({'obligations': kwargs['ledger']['obligations']},
                                          kwargs['question'], kwargs['trusted_context'])
    with pytest.raises(CoverageContractError, match='hard_decision_drift'):
        compose_response(**kwargs, hard_unit_decisions=[d])


def test_wrong_binding_cannot_reuse_approval():
    kwargs, d = fixture()
    kwargs['payload']['units'][0]['bindings'][0]['chunk_id'] = 'outside'
    with pytest.raises(CoverageContractError, match='unit_source_provenance'):
        compose_response(**kwargs, hard_unit_decisions=[d])
