import pytest
from tools.ops.ocr_review_budget import reserve_call, settle_call


def test_prior_charge_and_above_reservation_usage_are_carried():
    state=dict(reserved_requests=45,reserved_tokens=440000,request_limit=300,token_reservation_limit=3000000,reported_new_tokens=0)
    for _ in range(95):
        reserve_call(state)
        settle_call(state,27000)
    assert state['reserved_tokens']==3005000
    with pytest.raises(ValueError,match='budget'):
        reserve_call(state)


def test_pending_and_unknown_calls_keep_reservations():
    state=dict(reserved_requests=0,reserved_tokens=440000,request_limit=300,token_reservation_limit=480000,reported_new_tokens=0)
    for _ in range(3):
        reserve_call(state)
    settle_call(state,None)
    settle_call(state,5000)
    settle_call(state,15000)
    assert state['reserved_tokens']==475000
    # A restart restores the same counter, including unknown/pending usage.
    restored=dict(state)
    with pytest.raises(ValueError,match='budget'):
        reserve_call(restored)
