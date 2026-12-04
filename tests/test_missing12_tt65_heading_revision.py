import pytest
from tools.data.missing12_tt65_heading_revision import restore


def test_inserts_only_missing_clause_heading():
    old = 'trước\r\nThời gian kiểm tra không quá 10 phút. phần sau'
    new, offset, heading = restore(old)
    assert new[:offset] + new[offset+len(heading):] == old
    assert heading.startswith('4. Thời gian, kết cấu')
    with pytest.raises(ValueError):
        restore(new)


def test_ambiguous_anchor_rejected():
    with pytest.raises(ValueError):
        restore('Thời gian kiểm tra không quá 10 phút.' * 2)
