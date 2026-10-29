from tools.data.triage_amendment_targets import cosmetic_key,nonarticle_presence


def test_cosmetic_key_preserves_legal_signals():
    assert cosmetic_key('hoá t à ng “Nếu”')==cosmetic_key('hóa tàng Nếu')
    assert cosmetic_key('1 2')!=cosmetic_key('12')
    assert cosmetic_key('0,25')!=cosmetic_key('0.25')
    assert cosmetic_key('không được')!=cosmetic_key('được')
    assert cosmetic_key('25%')!=cosmetic_key('26%')


def test_same_form_number_in_wrong_appendix_does_not_match():
    raw='<div><p>PHỤ LỤC I</p><p>Mẫu số 01</p><p>PHỤ LỤC II</p><p>Mẫu số 02</p></div>'
    assert len(nonarticle_presence('Mẫu số 01 Phụ lục I',raw))==1
    assert nonarticle_presence('Mẫu số 01 Phụ lục II',raw)==[]


def test_roman_appendix_prefix_does_not_match_longer_roman_number():
    raw='<div><p>PHỤ LỤC III</p><p>PHỤ LỤC II</p></div>'
    result=nonarticle_presence('Phụ lục II',raw)
    assert len(result)==1 and result[0]['quote']=='PHỤ LỤC II'
