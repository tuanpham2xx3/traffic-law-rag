import pytest
from tools.data.missing12_nd238_clause2_revision import restore


def test_restore_keeps_old_body_exact():
    old='trước\r\n"l) Buộc cung cấp, cập nhật, truyền dẫn, lưu trữ, quản lý thông tin sau'
    new,pos,insert=restore(old)
    assert new[:pos]+new[pos+len(insert):]==old
    assert insert.startswith('2. Sửa đổi')
    with pytest.raises(ValueError):restore(new)
