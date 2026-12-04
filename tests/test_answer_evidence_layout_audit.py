from tools.eval.answer_evidence_layout_audit import without_sequential_layout_ordinals as clean


def test_only_sequential_display_ordinals_removed():
    assert clean('1. Phạt 4 triệu.\n\n2. Điều 12 có hiệu lực 2025.')=='Phạt 4 triệu.\n\nĐiều 12 có hiệu lực 2025.'


def test_money_decimal_and_measurement_not_removed():
    t='5.000.000 đồng.\n0.25 mg/l.';assert clean(t)==t


def test_nonsequential_legal_clauses_kept():
    t='3. Nội dung khoản3.\n5. Nội dung khoản5.';assert clean(t)==t


def test_standalone_number_kept():
    t='1. Chỉ có một khoản.';assert clean(t)==t
