from tools.data.amendment_content_diff import content_diff
from tools.data.amendment_content_diff import basic_resolution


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


def test_long_parent_context_does_not_swamp_target_comparison():
    prefix = 'Điều khoản khác không thuộc phạm vi so sánh. ' * 60
    suffix = 'Nội dung khoản tiếp theo. ' * 60
    result = content_diff(prefix + 'Chủ xe nộp hồ sơ với mức phí 100 đồng tại cơ quan đăng ký.' + suffix,
                          'Chủ xe nộp hồ sơ với mức phí 200 đồng tại cơ quan đăng ký.',
                          aligned=True, allow_context=True)
    assert result['status'] == 'content_difference_candidates'
    assert any(h['ocr'] == '1' and h['tvpl'] == '2' for h in result['hunks'])


def test_readable_display_keeps_word_boundaries():
    result = content_diff('mức phí 100 đồng tại cơ quan', 'mức phí 200 đồng tại cơ quan', aligned=True)
    assert 'mức phí ' in result['hunks'][0]['ocr_display'][0]


def test_markdown_column_syntax_is_formatting_but_numbers_remain_separate():
    assert not content_diff('| Mức phí | 100 đồng |\n| --- | --- |\n', 'Mức phí 100 đồng', aligned=True)['hunks']
    assert content_diff('| 1 | 2 |', '12', aligned=True)['status'] != 'equivalent_in_compared_scope'
    assert not content_diff('Mức phí: | 100 | đồng | |---|---|', 'Mức phí: 100 đồng', aligned=True)['hunks']


def test_d_crossed_d_locator_always_stays_manual():
    result = content_diff('điểm đ khoản 5', 'điểm d khoản 5', aligned=True)
    assert result['hunks'] and all(basic_resolution(h) is None for h in result['hunks'])


def test_only_explicit_lexical_context_is_auto_reviewed():
    result = content_diff('thanh toán chỉ phí y tế hợp lệ', 'thanh toán chi phí y tế hợp lệ', aligned=True)
    assert basic_resolution(result['hunks'][0])['corrected_phrase'] == 'chi phí'
