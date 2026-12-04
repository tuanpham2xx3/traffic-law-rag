from tools.data.missing12_effect_anchor_audit import old_phrases


def test_insert_anchor_not_new_phrase():
    assert old_phrases('Bổ sung cụm từ “mới” vào sau cụm từ “cũ” tại Điều 1.','insert_phrase')==['cũ']


def test_replace_old_and_multiple_remove():
    assert old_phrases('Thay thế cụm từ "cũ" bằng cụm từ "mới".','replace_phrase')==['cũ']
    assert old_phrases('Bỏ cụm từ “A”, cụm từ “B”.','remove_phrase')==['A','B']
