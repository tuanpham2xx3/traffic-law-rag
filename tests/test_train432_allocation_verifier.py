import importlib


def test_evidence_digest_lengths_alone_cannot_pass():
    m=importlib.import_module('tools.data.verify_train432_allocation')
    packet={'scope_id':'s','scope_digest':'scope',
        'nearest_train_facts':[{'fact_digest':str(i)} for i in range(5)],
        'nearest_consumed_passages':[{'candidate_sha256':str(i)} for i in range(3)]}
    receipt={'scope_id':'s','scope_digest':'scope','nearest_fact_digests_read':['fake']*5,
        'consumed_passage_digests_read':['fake']*3}
    errors=m.validate_evidence_receipt(packet,receipt)
    assert 'nearest_fact_receipts_stale:s' in errors
    assert 'consumed_exposure_receipts_stale:s' in errors


def test_exact_digest_receipt_matches_and_scope_mismatch_fails():
    m=importlib.import_module('tools.data.verify_train432_allocation')
    p={'scope_id':'s','scope_digest':'scope','nearest_train_facts':[{'fact_digest':'f'}],
       'nearest_consumed_passages':[{'candidate_sha256':'c'}]}
    r={'scope_id':'s','scope_digest':'scope','nearest_fact_digests_read':['f'],
       'consumed_passage_digests_read':['c']}
    assert m.validate_evidence_receipt(p,r)==[]
    r['scope_digest']='other'
    assert 'scope_review_stale:s' in m.validate_evidence_receipt(p,r)
