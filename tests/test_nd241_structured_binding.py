import pytest
from tools.eval.bind_nd241_structured import build_events


def test_non_literal_fragment_cannot_be_bound():
    data = {'quote_pool':[{'quote_id':'q','source_quote':'original quote'}],
            'candidates':[{'source_quote_id':'q','source_quote_fragment':'invented quote'}]}
    with pytest.raises(ValueError, match='fragment'):
        build_events(data)
