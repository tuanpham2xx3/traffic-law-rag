from copy import deepcopy
import pytest
from traffic_rag.runtime.role_aware_numeric_guard import reference_audit,apply_numeric_roles,NUMBER_CODE
from traffic_rag.runtime.legal_candidate_gate import verify_legal_candidate_answer


def chunk():
    return {'chunk_id':'LAW-DUONGBO-2024::dieu_2::0001','doc_id':'LAW-DUONGBO-2024',
            'official_symbol':'35/2024/QH15','title':'Luật Đường bộ',
            'text':'Công trình đường bộ bao gồm đường bộ và trạm thu phí.'}


def test_exact_name_year_is_reference_not_fine():
    r=reference_audit('Theo Luật Đường bộ 2024, công trình đường bộ bao gồm đường bộ.',[chunk()])
    assert r['legacy_unsupported']==['2024'] and not r['role_aware_unsupported']
    assert r['reference_masks'][0]['role']=='cited_law_name_year'


@pytest.mark.parametrize('answer',[
    'Theo Luật Đường bộ 2024, phạt 2024 đồng.',
    'Luật Đường bộ 2024 đồng.',
    'Luật Đường bộ 2024 có hiệu lực từ năm 2030.',
    'Luật Đường bộ 2023.', 'Luật Trật tự an toàn giao thông 2024.',
])
def test_equal_value_in_fine_wrong_date_or_wrong_title_not_exempt(answer):
    assert reference_audit(answer,[chunk()])['role_aware_unsupported']


@pytest.mark.parametrize('field,value',[('doc_id','LAW-DUONGBO-2025'),
    ('official_symbol','35/2025/QH15'),('title','Luật'),('doc_id','ND-165-2024')])
def test_metadata_mismatch_cannot_exempt(field,value):
    c=chunk();c[field]=value
    assert reference_audit('Theo Luật Đường bộ 2024.',[c])['role_aware_unsupported']==['2024']


def test_split_document_suffix_is_not_substantive():
    c=chunk();c['doc_id']='LAW-DUONGBO-2024-P2';c['title']='Luật Đường bộ - phần 2'
    assert not reference_audit('Luật Đường bộ 2024.',[c])['role_aware_unsupported']


def test_numeric_only_rejection_corrected_without_mutating_original():
    c=chunk();answer='Theo Luật Đường bộ 2024, công trình đường bộ bao gồm đường bộ và trạm thu phí.'
    original=verify_legal_candidate_answer(answer=answer,citations=[c['chunk_id']],admitted_chunks=[c])
    old=deepcopy(original)
    result=apply_numeric_roles(original,answer=answer,citations=[c['chunk_id']],admitted_chunks=[c])
    assert original==old and original['verdict']=='rejected' and result['verdict']=='passed'


def test_other_guard_issue_never_overridden():
    c=chunk();answer='Theo Luật Đường bộ 2024, công trình đường bộ không được sử dụng.'
    original=verify_legal_candidate_answer(answer=answer,citations=[c['chunk_id']],admitted_chunks=[c])
    result=apply_numeric_roles(original,answer=answer,citations=[c['chunk_id']],admitted_chunks=[c])
    assert result['verdict']=='rejected'
    assert all(i in result['issues'] for i in original['issues'] if i['code']!=NUMBER_CODE)


def test_parity_drift_cannot_remove_numeric_issue():
    c=chunk();original={'verdict':'rejected','issues':[{'code':NUMBER_CODE}],
                      'metrics':{'legal_candidate_unsupported_number_count':999}}
    result=apply_numeric_roles(original,answer='Luật Đường bộ 2024.',citations=[c['chunk_id']],admitted_chunks=[c])
    assert result['verdict']=='rejected' and result['issues']==original['issues']


def test_no_citation_no_exemption():
    c=chunk();original=verify_legal_candidate_answer(answer='Luật Đường bộ 2024.',citations=[],admitted_chunks=[c])
    result=apply_numeric_roles(original,answer='Luật Đường bộ 2024.',citations=[],admitted_chunks=[c])
    assert result['verdict']=='rejected' and not result['numeric_role_audit']['reference_masks']


def test_flag_default_off_and_explicit_rollback(monkeypatch):
    from traffic_rag.query_understanding.rf15_flags import RF15Flags
    monkeypatch.delenv('TRAFFIC_RAG_ROLE_AWARE_NUMERIC_GUARD',raising=False)
    assert not RF15Flags.from_env().role_aware_numeric_guard
    monkeypatch.setenv('TRAFFIC_RAG_ROLE_AWARE_NUMERIC_GUARD','true')
    assert RF15Flags.from_env().role_aware_numeric_guard
    monkeypatch.setenv('TRAFFIC_RAG_ROLE_AWARE_NUMERIC_GUARD','false')
    assert not RF15Flags.from_env().role_aware_numeric_guard


def test_v2_corrected_counters_without_changing_v1_or_original():
    from traffic_rag.runtime.role_aware_numeric_guard_v2 import apply_numeric_roles as apply_v2
    c=chunk();answer='Theo Luật Đường bộ 2024, công trình đường bộ bao gồm đường bộ và trạm thu phí.'
    original=verify_legal_candidate_answer(answer=answer,citations=[c['chunk_id']],admitted_chunks=[c])
    old=deepcopy(original)
    result=apply_v2(original,answer=answer,citations=[c['chunk_id']],admitted_chunks=[c])
    assert original==old and original['metrics']['unsupported_claim_count']==1
    assert result['verdict']=='passed'
    assert result['metrics']['unsupported_claim_count']==result['metrics']['unverified_required_claim_count']==0
