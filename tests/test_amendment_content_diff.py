from tools.data.amendment_content_diff import content_diff


def test_line_breaks_quotes_tone_style_are_not_content_differences():
    result = content_diff('Điều 18. Hàng hoá “được phép”.', 'Điều\n18. Hàng hóa được\nphép.', aligned=True)
    assert result['hunks'] == []


def test_numbers_negation_and_operators_stay_visible():
    for left, right in [('Mức phạt 100 đồng', 'Mức phạt 200 đồng'),
                        ('Xe không được đi', 'Xe được đi'), ('Giá trị >= 5', 'Giá trị > 5')]:
        assert content_diff(left, right, aligned=True)['hunks']


def test_no_diff_is_claimed_for_unmatched_appendix():
    assert content_diff('OCR', 'TVPL')['status'] == 'unaligned'


def test_target_segment_does_not_require_whole_article_equality():
    result = content_diff('Điều 1. khoản khác. mức phạt 100 đồng. đoạn sau.',
                          'mức phạt 100 đồng.', aligned=True, allow_context=True)
    assert result['hunks'] == []


def test_digit_separators_are_not_removed_to_hide_number_change():
    assert content_diff('Mức 1 2 đồng', 'Mức 12 đồng', aligned=True)['hunks']
