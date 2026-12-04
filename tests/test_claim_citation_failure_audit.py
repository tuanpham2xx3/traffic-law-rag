from traffic_rag.runtime.legal_claims import build_evidence_claim_plan
from tools.eval.claim_citation_failure_audit import diagnose


def chunk(cid, text):
    return {'chunk_id': cid, 'doc_id': cid.split('::')[0], 'text': text,
            'official_symbol': '79/2024/TT-BCA', 'content_hash': 'fixture-hash'}


def test_diagnosis_is_non_authorizing_and_input_unchanged():
    import copy
    c = chunk('TT-79-2024-BCA::dieu_2::0001', 'Chủ xe thực hiện thủ tục đăng ký xe và biển số.')
    contract = {'id': 'control', 'question': 'Chủ xe phải làm thủ tục đăng ký xe thế nào?', 'admitted_chunks': [c]}
    draft = {'answer': 'Chủ xe đăng ký.', 'citations': [c['chunk_id']]}
    report = {'verdict': 'rejected', 'issues': [{'code': 'legal_candidate_claim_citation_missing',
                                               'message': 'required claim claim_1 has no cited evidence'}]}
    before = copy.deepcopy((contract, draft, report))
    r = diagnose(contract, draft, report)
    assert (contract, draft, report) == before
    assert r['guard_verdict'] == 'rejected' and not r['may_override_guard']
    assert all(not x['may_override_guard'] and not x['semantic_support_verified'] for x in r['claims'])


def test_outside_citation_fails_closed():
    import pytest
    with pytest.raises(ValueError, match='citation_outside_admission'):
        diagnose({'id': 'x', 'question': 'Thủ tục đăng ký xe?', 'admitted_chunks': []},
                 {'answer': 'x', 'citations': ['outside']}, {'issues': []})
