from traffic_rag.query_understanding.parser_v2 import normalize_text


def test_normalization_folds_accents_case_and_whitespace_with_original_offsets():
    original = "  TÔI\tchạy  70 km/h  "

    normalized = normalize_text(original)

    assert normalized.text == "toi chay 70 km/h"
    speed = normalized.text.index("70 km/h")
    span = normalized.original_span(speed, speed + len("70 km/h"))
    assert span.text == "70 km/h"
    assert original[span.start : span.end] == span.text


def test_nfd_trailing_combining_marks_are_included_in_original_span():
    original = "co\u0302\u0300"

    normalized = normalize_text(original)

    assert normalized.text == "co"
    assert normalized.original_span(0, len(normalized.text)).text == original
