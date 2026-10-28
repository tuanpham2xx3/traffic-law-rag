"""Monotonic accounting: prior charges, pending calls and unknown usage persist."""


def reserve_call(state: dict, reservation: int = 10000) -> None:
    if (state['reserved_requests']+1>state['request_limit']
            or state['reserved_tokens']+reservation>state['token_reservation_limit']):
        state['budget_exhausted']=True
        raise ValueError('persistent OCR review budget exhausted')
    state['reserved_requests']+=1
    state['reserved_tokens']+=reservation


def settle_call(state: dict, reported_tokens, reservation: int = 10000) -> None:
    if type(reported_tokens) is not int or reported_tokens<0:
        state['unknown_usage_requests']=state.get('unknown_usage_requests',0)+1
        return
    state['reported_new_tokens']+=reported_tokens
    # Never refund a reservation: it also covers missing/unknown provider usage.
    state['reserved_tokens']+=max(0,reported_tokens-reservation)
    if state['reserved_tokens']>state['token_reservation_limit']:
        state['budget_overrun']=True
        state['budget_exhausted']=True
