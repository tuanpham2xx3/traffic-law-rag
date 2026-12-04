import copy
from dataclasses import replace
import pytest
from traffic_rag.runtime.bounded_response_policy_v2 import verify_units, compose_response
from traffic_rag.runtime.answer_completeness import validate_obligations
from traffic_rag.runtime.semantic_coverage import CoverageContractError


def fixture():
    q = 'Nếu kiểm tra lý thuyết không đạt thì được kiểm tra mô phỏng không?'
    text = 'Người có kết quả kiểm tra lý thuyết kiến thức pháp luật không đạt yêu cầu thì không được kiểm tra kiến thức pháp luật theo mô phỏng.'
    c = {'chunk_id': 'TT-65-2024-BCA::dieu_6::khoan_5::diem_b::0029',
         'doc_id': 'TT-65-2024-BCA', 'official_symbol': '65/2024/TT-BCA', 'content_hash': 'fixture-hash',
         'text': text, 'heading_chain': ['GPLX ô tô'], 'validity': {'status_hint': 'unverified'}}
    ledger = validate_obligations({'obligations': [{'id': 'o1', 'kind': 'legal', 'request': q,
                                                  'origin_id': 'question', 'origin_quote': q}]}, q, [])
    return dict(question=q, trusted_context=[], chunks=[c], ledger=ledger,
                payload={'units': [{'obligation_id': 'o1', 'status': 'answered', 'text': text,
                                    'bindings': [{'chunk_id': c['chunk_id'], 'source_quote': text}]}]})


def test_real_hard_decision_renders_and_inversion_rejects():
    kw = fixture()
    decisions, reports = verify_units(**kw)
    assert decisions[0].verdict == 'passed'
    assert compose_response(**kw, hard_unit_decisions=decisions)['disposition'] == 'answered'
    kw['payload']['units'][0]['text'] = kw['payload']['units'][0]['text'].replace('thì không được', 'thì được')
    rejected, reports = verify_units(**kw)
    assert rejected[0].verdict == 'rejected'
    assert compose_response(**kw, hard_unit_decisions=rejected)['disposition'] == 'evidence_gap'
    assert any(i['code'] == 'legal_candidate_exact_condition_contradicted' for i in reports[0]['report']['issues'])


@pytest.mark.parametrize('key,value', [
    ('heading_chain', ['GPLX xe máy']), ('official_symbol', '99/1999/TT-BCA'),
    ('doc_id', 'TT-99-1999-BCA'), ('article_path', {'article': 'Điều 99'}),
    ('effective_date', '2030-01-01'), ('effective_date_verified', False),
    ('validity', {'status_hint': 'repealed'}), ('content_hash', 'changed'),
    ('text', 'Nguồn đã thay đổi.'),
])
def test_source_scope_metadata_body_change_rejects_cached_decision(key, value):
    kw = fixture()
    decisions, _ = verify_units(**kw)
    kw['chunks'][0][key] = value
    with pytest.raises(CoverageContractError):
        compose_response(**kw, hard_unit_decisions=decisions)


def test_frontend_or_model_dict_is_not_hard_decision():
    from dataclasses import asdict
    kw = fixture()
    decisions, _ = verify_units(**kw)
    with pytest.raises(CoverageContractError, match='server_decision_type'):
        compose_response(**kw, hard_unit_decisions=[asdict(decisions[0])])


def test_forged_verdict_or_check_hash_is_recomputed():
    kw = fixture()
    decisions, _ = verify_units(**kw)
    for changed in (replace(decisions[0], verdict='rejected'), replace(decisions[0], report_sha256='fake')):
        with pytest.raises(CoverageContractError, match='server_decision_check_drift'):
            compose_response(**kw, hard_unit_decisions=[changed])


def test_stale_version_and_duplicate_records_rejected():
    kw = fixture()
    decisions, _ = verify_units(**kw)
    with pytest.raises(CoverageContractError, match='server_decision_scope_drift'):
        compose_response(**kw, hard_unit_decisions=[replace(decisions[0], rules_sha256='old')])
    with pytest.raises(CoverageContractError, match='server_decision_type'):
        compose_response(**kw, hard_unit_decisions=decisions+decisions)


def test_missing_decision_is_gap_not_approval():
    assert compose_response(**fixture(), hard_unit_decisions=[])['disposition'] == 'evidence_gap'
