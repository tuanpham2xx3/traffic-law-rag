import pytest
from tools.data.missing12_effect_items import numbered_items


def test_item_boundaries_ignore_quoted_number_and_preserve_crlf():
    text='Điều 1. sửa\r\n1. Nội dung\r\n“8. Trích dẫn”\r\n2. Bãi bỏ\r\n'
    rows=numbered_items(text,2)
    assert [r[0] for r in rows]==['1','2']
    assert all(text[start:end]==quote for _,start,end,quote in rows)
    assert '“8.' in rows[0][3]


def test_missing_or_duplicate_item_rejected():
    with pytest.raises(ValueError):
        numbered_items('1. một\n3. ba\n',3)
    with pytest.raises(ValueError):
        numbered_items('1. một\n1. lặp\n',1)
