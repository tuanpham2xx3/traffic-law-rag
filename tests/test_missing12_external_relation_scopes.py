import pytest
from tools.data.missing12_external_relation_scopes import lettered_items


def test_lettered_scope_exact_and_exhaustive():
    text='1. Quy định\r\na) A\r\nb) B\r\nđ) D\r\n2. Tiếp theo'
    rows=lettered_items(text,['a','b','đ'])
    assert [r[0] for r in rows]==['a','b','đ']
    assert all(text[a:b]==q for _,a,b,q in rows)
    assert '2. Tiếp' not in rows[-1][3]
    with pytest.raises(ValueError):
        lettered_items(text,['a','b'])
