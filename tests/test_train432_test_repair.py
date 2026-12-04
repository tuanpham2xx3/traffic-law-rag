import importlib


def test_test_repair_receipts_bind_immutable_final_questions_and_exact_quotes():
    m=importlib.import_module('tools.data.repair_train432_test_review_holds')
    rows,receipts=m.build()
    assert len(rows)==len(receipts)==100
    by_id={r['id']:r for r in rows}
    for receipt in receipts:
        assert receipt['question_sha256']==m.digest(by_id[receipt['id']])
        assert receipt['verdict']=='PASS'
        assert receipt['actual_content_read'] is True
    assert sum(r.get('post_repair_review') is True for r in receipts)==16
