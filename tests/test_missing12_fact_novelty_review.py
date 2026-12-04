import pytest
from tools.data.missing12_fact_novelty_review import span


def test_focus_span_keeps_exact_text_and_rejects_ambiguous_anchor():
    text='trước\r\nđiểm bắt đầu\r\ngiữ nguyên; phần sau'
    lo,hi,quote=span(text,'điểm bắt đầu','; phần sau')
    assert quote==text[lo:hi]=='điểm bắt đầu\r\ngiữ nguyên'
    with pytest.raises(ValueError):span('lặp lặp','lặp',None)
