import pytest
from tools.data.missing12_nd238_punctuation_revision import correct


def test_one_punctuation_only_and_reject_repeat():
    old='trước "điểm e, điểm g khoản 7," sau'
    new,start,old_phrase,new_phrase=correct(old)
    assert len(new)==len(old)
    assert sum(a!=b for a,b in zip(new,old))==1
    assert new.replace(new_phrase,old_phrase)==old
    with pytest.raises(ValueError):correct(new)
