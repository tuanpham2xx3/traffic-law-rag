from tools.data.build_dd_only_review import is_locator_dd


def test_point_identifier_stays_human_but_ordinary_word_does_not():
    base = {'ocr': 'đ', 'tvpl': 'd', 'ocr_display': ['điểm b, điểm ', 'đ', ' khoản 5']}
    assert is_locator_dd(base)
    assert not is_locator_dd({**base, 'ocr_display': ['kinh doanh ', 'đ', 'ịch vụ']})


def test_other_letters_and_numbers_are_not_sent_to_dd_only_ui():
    assert not is_locator_dd({'ocr': '100', 'tvpl': '200', 'ocr_display': ['điểm ', '100', '']})
