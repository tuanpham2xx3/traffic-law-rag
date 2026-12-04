from copy import deepcopy
import pytest
from tools.eval.per_claim_calibration import controls, audit


def sources():
    a='TT-65-2024-BCA::dieu_6::khoan_3::diem_a::0022'
    b='TT-65-2024-BCA::dieu_6::khoan_5::diem_b::0029'
    other='TT-65-2024-BCA::dieu_1::0002'
    return {a:{'chunk_id':a,'text':'a) Người dự kiểm tra hạng A1 làm 19 phút, 25 câu hỏi, từ 21/25 trở lên; sai câu liệt thì không đạt yêu cầu'},
            b:{'chunk_id':b,'text':'Người có kết quả kiểm tra lý thuyết kiến thức pháp luật không đạt yêu cầu thì không được kiểm tra kiến thức pháp luật theo mô phỏng.'},
            other:{'chunk_id':other,'text':'Phạm vi'}}


def test_controls_have_explicit_source_relative_labels_and_no_source_mutation():
    s=sources(); old=deepcopy(s); result=controls(s)
    assert s==old
    rows=result['cases']; assert len(rows)==16
    assert sum(r['expected_supported'] for r in rows)==5
    assert all(not r['current_legal_validity_verified'] for r in rows)
    assert all(r['label_basis'] for r in rows)


def test_missing_anchor_fails_not_silently_positive():
    s=sources(); s[next(iter(s))]['text']='a) Người dự kiểm tra hạng A1'
    with pytest.raises(ValueError,match='control_anchor_missing'): controls(s)


def test_audit_keeps_duplicate_issue_occurrences_and_unknown_diagnosis():
    r={'rows':[{'id':'c','draft':{'answer':'abc','citations':['s']},
               'hard_verifier':{'issues':[{'code':'x'},{'code':'x'}]}}]}
    c=[{'id':'c','question':'q','admitted_chunks':[{'chunk_id':'s','text':'source'}]}]
    result=audit(r,c)
    assert result['affected_cases']==1 and result['issue_occurrences']==2
    assert result['by_code']=={'x':2}
    assert all(x['diagnosis']=='unresolved' for x in result['rows'])
    assert result['rows'][0]['cited_sources'][0]['text']=='source'


def test_unknown_case_rejected():
    with pytest.raises(ValueError,match='unknown_case'):
        audit({'rows':[{'id':'unknown'}]},[])
