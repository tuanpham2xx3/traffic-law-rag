from tools.data.admit_all33_r26_next50 import validate_reviews, digest
from tools.data.all33_answer_units import sha_bytes


def test_missing_reviews_and_forged_self_review_do_not_admit():
    q={'id':'q1'}
    errors=validate_reviews([q],[],[],[])
    assert 'question_review_set_mismatch' in errors
    review={'query_id':'q1','verdict':'PASS','reason':'read evidence','question_sha256':digest(q),'reviewer_agent':'/root'}
    assert 'question_review_not_independent:q1' in validate_reviews([q],[],[review],[])


def test_content_changed_after_review_is_rejected():
    q={'id':'q1','query':'old'}
    review={'query_id':'q1','verdict':'PASS','reason':'read evidence','question_sha256':digest(q),'reviewer_agent':'/root/reviewer'}
    q['query']='changed'
    assert 'stale_question_review:q1' in validate_reviews([q],[],[review],[])


def test_complete_independent_receipts_pass_but_partial_support_negative_fails():
    q={'id':'q1','query':'question'}
    qr={'query_id':'q1','verdict':'PASS','reason':'source read','question_sha256':digest(q),'reviewer_agent':'/root/reviewer'}
    n={'query_id':'q1','candidate_unit_id':'u2','candidate_passage':'different rule'}
    nr={'query_id':'q1','candidate_unit_id':'u2','verdict':'PASS_ZERO_FACT_NEGATIVE','reason':'different legal fact',
        'candidate_passage_sha256':sha_bytes(b'different rule'),'reviewer_agent':'/root/reviewer','supported_fact_indexes':[]}
    assert validate_reviews([q],[n],[qr],[nr])==[]
    nr['supported_fact_indexes']=[0]
    assert 'negative_semantic_hold:q1:u2' in validate_reviews([q],[n],[qr],[nr])
