from tools.data.unified37_bca_quote_rebind import key_offsets


def test_rebind_preserves_legal_symbols_numbers_units_and_negation():
    key = lambda text: key_offsets(text)[0]
    assert key('**Điều 1.** “7\\. Không được chở 5 người.”') == key('Điều 1. "7. Không được chở 5 người."')
    for different in ('Điều 1. "7. Được chở 5 người."', 'Điều 1. "7. Không được chở 6 người."'):
        assert key(different) != key('Điều 1. "7. Không được chở 5 người."')
    assert key('điểm d khoản 1') != key('điểm đ khoản 1')
    assert key('1.000 đồng') != key('1000 đồng')
    assert key('0,4 mg/l') != key('0,4 g/l')
