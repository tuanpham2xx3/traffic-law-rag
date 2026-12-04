"""Quantity diagnostics must remain scoped, unit-aware, and shadow-only."""

import pytest

from traffic_rag.runtime.scoped_numeric_audit import (
    audit_numeric_bindings,
    comparator,
    normalized_value,
    quantities,
)


@pytest.mark.parametrize(
    ("raw", "unit", "expected"),
    [
        ("2.000.000", "VND", ("scalar", "2000000")),
        ("1.000", "VND", ("scalar", "1000")),
        ("0025", "point", ("scalar", "25")),
        ("0,25", "mg/l", ("scalar", "0.25")),
        ("2,5", "million_VND", ("scalar", "2500000")),
        ("2", "million_VND", ("scalar", "2000000")),
        ("20/25", "point", ("score_fraction", "20", "25")),
        ("020/025", "point", ("score_fraction", "20", "25")),
        ("20/0", "point", None),
        ("20/25", "question", None),
        ("1.000", "point", None),
        ("1.000", "mg/l", None),
        ("1.000,25", "mg/l", None),
        ("not a number", "point", None),
    ],
)
def test_normalized_value_keeps_units_and_ambiguous_formats(raw, unit, expected):
    assert normalized_value(raw, unit) == expected


@pytest.mark.parametrize(
    ("text", "unit", "value"),
    [
        ("Phạt 2.000.000 đồng.", "VND", ("scalar", "2000000")),
        ("Phạt 2 triệu đồng.", "VND", ("scalar", "2000000")),
        ("Phạt 2,5 triệu đồng.", "VND", ("scalar", "2500000")),
        ("Đạt 025 điểm.", "point", ("scalar", "25")),
        ("Nồng độ 0,25 mg/l.", "mg/l", ("scalar", "0.25")),
        ("Nồng độ 0,25 miligam/lít.", "mg/l", ("scalar", "0.25")),
        ("Đạt 20/25 điểm.", "point", ("score_fraction", "20", "25")),
        ("Chạy 50 KM/H.", "km/h", ("scalar", "50")),
    ],
)
def test_quantities_preserves_original_quote_and_offsets(text, unit, value):
    result = quantities(text)
    assert len(result["mentions"]) == 1
    mention = result["mentions"][0]
    assert mention["unit"] == unit
    assert mention["value"] == value
    assert mention["certain"] is True
    assert text[mention["start"]:mention["end"]] == mention["quote"]
    assert result["unmapped_digits"] == []


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("trên 25 điểm", "gt"),
        ("dưới 25 điểm", "lt"),
        ("không quá 25 điểm", "le"),
        ("không vượt quá 25 điểm", "le"),
        ("tối đa 25 điểm", "le"),
        ("không dưới 25 điểm", "ge"),
        ("ít nhất 25 điểm", "ge"),
        ("tối thiểu 25 điểm", "ge"),
        ("đủ 25 điểm", "ge"),
        ("từ 25 điểm", "ge"),
        ("25 điểm trở lên", "ge"),
        ("25 điểm trở xuống", "le"),
        ("từ 25 điểm trở lên", "ge"),
        ("trên 25 điểm trở xuống", "ambiguous"),
        ("đến 25 điểm", "range_endpoint"),
        ("25 điểm", "exact_or_unspecified"),
    ],
)
def test_comparator_preserves_boundary_operator(text, expected):
    start = text.index("25")
    end = start + len("25 điểm")
    assert comparator(text, start, end) == expected
    assert quantities(text)["mentions"][0]["comparator"] == expected


@pytest.mark.parametrize(
    ("draft", "source"),
    [
        ("25 điểm", "25 đồng"),
        ("25 đồng", "25 điểm"),
        ("25 phút", "25 giây"),
        ("25 ngày", "25 tháng"),
        ("25 tuổi", "25 năm"),
        ("25 điểm", "20/25 điểm"),
        ("20/25 điểm", "25 điểm"),
        ("20/25 điểm", "4/5 điểm"),
    ],
)
def test_equal_digits_cannot_substitute_units_or_fraction_components(draft, source):
    result = audit_numeric_bindings(draft, [source])
    assert result["diagnostics"][0]["status"] == "no_same_value_unit_in_bound_quotes"
    assert result["requires_review"] is True
    assert result["may_override_guard"] is False


@pytest.mark.parametrize(
    ("draft", "source"),
    [
        ("trên 25 điểm", "từ 25 điểm trở lên"),
        ("dưới 25 điểm", "không quá 25 điểm"),
        ("25 điểm", "ít nhất 25 điểm"),
        ("ít nhất 25 điểm", "đến 25 điểm"),
    ],
)
def test_operator_mismatch_requires_review_even_with_same_quantity(draft, source):
    result = audit_numeric_bindings(draft, [source])
    assert result["diagnostics"][0]["status"] == "operator_or_scope_review_required"
    assert result["requires_review"] is True


@pytest.mark.parametrize(
    ("draft", "source"),
    [
        ("Phạt 2 triệu đồng", "Phạt 2.000.000 đồng"),
        ("Đạt 025 điểm", "Đạt 25 điểm"),
        ("Nồng độ 0,25 mg/l", "Nồng độ 0.25 mg/l"),
        ("ít nhất 25 điểm", "tối thiểu 25 điểm"),
        ("Ô tô phạt 25 đồng", "Xe máy phạt 25 đồng"),
    ],
)
def test_lexical_matches_never_verify_semantic_role_or_override_guard(draft, source):
    result = audit_numeric_bindings(draft, [source])
    assert result["diagnostics"][0]["status"] == "lexical_match_not_entailment"
    assert result["shadow_only"] is True
    assert result["semantic_role_unverified"] is True
    assert result["may_override_guard"] is False


def test_fraction_denominator_remains_inside_one_score_mention():
    result = quantities("Đạt 20/25 điểm")
    assert [m["value"] for m in result["mentions"]] == [("score_fraction", "20", "25")]
    assert result["unmapped_digits"] == []


def test_unknown_unit_is_explicit_unmapped_raw_digits():
    text = "Khối lượng 25 kg; mã 007; tốc độ 50 km/h"
    result = quantities(text)
    assert [d["quote"] for d in result["unmapped_digits"]] == ["25", "007"]
    for digit in result["unmapped_digits"]:
        assert text[digit["start"]:digit["end"]] == digit["quote"]
    audit = audit_numeric_bindings(text, [text])
    assert audit["unmapped_draft_digits"] == result["unmapped_digits"]
    assert audit["requires_review"] is True


@pytest.mark.parametrize("text", ["1.000 điểm", "trên 25 điểm trở xuống", "đến 25 điểm"])
def test_ambiguous_format_or_operator_is_explicit_even_with_identical_source(text):
    result = audit_numeric_bindings(text, [text])
    assert result["diagnostics"][0]["certain"] is False
    assert result["diagnostics"][0]["status"] == "unresolved_format_or_operator"
    assert result["requires_review"] is True


def test_only_bound_quotes_can_supply_numeric_matches():
    result = audit_numeric_bindings("25 điểm", ["20 điểm", "30 điểm"])
    assert result["diagnostics"][0]["status"] == "no_same_value_unit_in_bound_quotes"


def test_match_can_come_from_any_supplied_bound_quote():
    result = audit_numeric_bindings("25 điểm", ["20 điểm", "25 điểm"])
    assert result["diagnostics"][0]["status"] == "lexical_match_not_entailment"


def test_empty_source_list_does_not_support_a_quantity():
    result = audit_numeric_bindings("25 điểm", [])
    assert result["diagnostics"][0]["status"] == "no_same_value_unit_in_bound_quotes"


@pytest.mark.parametrize("text", [None, 25, ["25 điểm"], "x" * 20001])
def test_quantities_rejects_invalid_type_and_overlong_text(text):
    with pytest.raises(ValueError, match="numeric_text_budget"):
        quantities(text)


def test_text_budget_accepts_exact_limit():
    assert quantities("x" * 20000) == {"mentions": [], "unmapped_digits": []}


@pytest.mark.parametrize("sources", [None, "25 điểm", ("25 điểm",), ["25 điểm"] * 9])
def test_binding_budget_rejects_nonlist_and_over_cap(sources):
    with pytest.raises(ValueError, match="numeric_binding_budget"):
        audit_numeric_bindings("25 điểm", sources)


def test_binding_budget_accepts_eight_sources():
    result = audit_numeric_bindings("25 điểm", ["25 điểm"] * 8)
    assert result["diagnostics"][0]["status"] == "lexical_match_not_entailment"


@pytest.mark.parametrize("draft,sources", [("x" * 20001, []), ("25 điểm", ["x" * 20001]), ("25 điểm", [None])])
def test_audit_enforces_text_budget_on_draft_and_each_source(draft, sources):
    with pytest.raises(ValueError, match="numeric_text_budget"):
        audit_numeric_bindings(draft, sources)
@pytest.mark.parametrize('draft', ['-25 điểm', '+25 điểm'])
def test_signed_quantities_do_not_silently_drop_sign(draft):
    value = quantities(draft)['mentions'][0]['value']
    assert value == ('scalar', '-25' if draft.startswith('-') else '25')


@pytest.mark.parametrize('draft', ['không đủ 25 điểm', 'chưa đủ 25 điểm', 'chẳng đủ 25 điểm'])
def test_negated_operator_requires_review(draft):
    result = audit_numeric_bindings(draft, ['đủ 25 điểm'])
    assert result['requires_review']
    assert result['diagnostics'][0]['status'] == 'unresolved_format_or_operator'


def test_malformed_fraction_is_uncertain():
    assert normalized_value('1/2/3', 'point') is None


@pytest.mark.parametrize('text,unit,value', [
    ('150 m', 'metre', ('scalar', '150')),
    ('150 mét', 'metre', ('scalar', '150')),
    ('300 M', 'metre', ('scalar', '300')),
    ('1250 m²', 'square_metre', ('scalar', '1250')),
    ('1250 m2', 'square_metre', ('scalar', '1250')),
    ('1250 mét vuông', 'square_metre', ('scalar', '1250')),
    ('25 cm²', 'square_centimetre', ('scalar', '25')),
    ('25 cm2', 'square_centimetre', ('scalar', '25')),
    ('25 centimét vuông', 'square_centimetre', ('scalar', '25')),
    ('02 ngày làm việc', 'working_day', ('scalar', '2')),
    ('2 ngày theo lịch', 'calendar_day', ('scalar', '2')),
    ('2 ngày dương lịch', 'calendar_day', ('scalar', '2')),
    ('2 ngày lịch', 'calendar_day', ('scalar', '2')),
    ('2 ngày', 'day', ('scalar', '2')),
    ('2 NGÀY\nLÀM   VIỆC', 'working_day', ('scalar', '2')),
])
def test_extended_quantity_units_preserve_exact_offsets(text, unit, value):
    result = quantities(text)
    assert len(result['mentions']) == 1
    mention = result['mentions'][0]
    assert mention['unit'] == unit
    assert mention['value'] == value
    assert text[mention['start']:mention['end']] == mention['quote']
    assert result['unmapped_digits'] == []


@pytest.mark.parametrize('draft,source', [
    ('1250 m²', '1250 cm²'),
    ('1250 mét vuông', '1250 centimét vuông'),
    ('1250 cm2', '1250 m2'),
    ('25 m', '25 m²'),
    ('25 m2', '25 m'),
    ('02 ngày làm việc', '2 ngày theo lịch'),
    ('2 ngày lịch', '2 ngày làm việc'),
    ('2 ngày', '2 ngày làm việc'),
    ('2 ngày làm việc', '2 ngày'),
    ('2 ngày', '2 ngày theo lịch'),
])
def test_new_units_and_day_scopes_are_not_interchangeable(draft, source):
    result = audit_numeric_bindings(draft, [source])
    assert result['diagnostics'][0]['status'] == 'no_same_value_unit_in_bound_quotes'
    assert result['requires_review'] is True
    assert result['may_override_guard'] is False


@pytest.mark.parametrize('draft,source', [
    ('1250 m²', '1250 m2'),
    ('1250 m2', '1250 mét vuông'),
    ('300 m', '300 mét'),
    ('25 cm2', '25 cm²'),
    ('25 cm2', '25 centimét vuông'),
    ('2 ngày theo lịch', '2 ngày dương lịch'),
    ('02 ngày làm việc', '2 NGÀY\nLÀM VIỆC'),
])
def test_explicit_unit_aliases_match_only_lexically(draft, source):
    result = audit_numeric_bindings(draft, [source])
    assert result['diagnostics'][0]['status'] == 'lexical_match_not_entailment'
    assert result['semantic_role_unverified'] is True
    assert result['shadow_only'] is True
    assert result['may_override_guard'] is False


@pytest.mark.parametrize('text', ['1.250 m²', '1.250 cm2', '1.250 m'])
def test_thousands_separator_ambiguity_is_not_resolved_by_unit(text):
    result = audit_numeric_bindings(text, [text])
    assert result['diagnostics'][0]['status'] == 'unresolved_format_or_operator'
    assert result['requires_review'] is True


@pytest.mark.parametrize('text,quotes,kind', [
    ('Điều 18', ['18'], 'reference_candidate'),
    ('khoản 1 Điều 38', ['1', '38'], 'reference_candidate'),
    ('Phụ lục 02', ['02'], 'reference_candidate'),
    ('Mẫu số 08', ['08'], 'reference_candidate'),
    ('trang 76', ['76'], 'reference_candidate'),
    ('35/2024/QH15', ['35/2024', '15'], 'legal_symbol_candidate'),
    ('47/2024/TT-BGTVT', ['47/2024'], 'legal_symbol_candidate'),
    ('165/2024/NĐ-CP', ['165/2024'], 'legal_symbol_candidate'),
    ('1. Đăng ký xe', ['1'], 'presentation_ordinal_candidate'),
    ('## 2) Hồ sơ', ['2'], 'presentation_ordinal_candidate'),
])
def test_reference_and_presentation_candidates_remain_visible(text, quotes, kind):
    result = quantities(text)
    assert [d['quote'] for d in result['unmapped_digits']] == quotes
    for digit in result['unmapped_digits']:
        assert digit['classification']['kind'] == kind
        assert text[digit['start']:digit['end']] == digit['quote']
        assert digit['classification']['context_quote'] in text
    audit = audit_numeric_bindings(text, [text])
    assert audit['unmapped_draft_digits'] == result['unmapped_digits']
    # Classification does not establish reference identity, source validity,
    # correct amendment scope, or a legal entitlement.
    assert audit['requires_review'] is True
    assert audit['may_override_guard'] is False


@pytest.mark.parametrize('text', [
    '76', 'Có 5', 'Khối lượng 25 kg', 'Mã 007', '71. Dữ liệu',
    'Hồ sơ số 18', 'điều kiện 18', 'mã35/2024/QH15',
])
def test_unexplained_legal_digits_are_not_guessed_as_page_or_reference(text):
    result = quantities(text)
    assert result['unmapped_digits']
    assert audit_numeric_bindings(text, [text])['requires_review'] is True
    if text != '71. Dữ liệu':
        assert all(d['classification']['kind'] == 'unexplained_digit' for d in result['unmapped_digits'])
    else:
        # A suspicious OCR list number is retained, not renumbered/dropped.
        assert result['unmapped_digits'][0]['quote'] == '71'


def test_unit_name_digits_do_not_become_unmapped_reference_digits():
    result = quantities('1250 m2; 25 cm2; Điều 2')
    assert [d['quote'] for d in result['unmapped_digits']] == ['2']
    assert len(result['mentions']) == 2


@pytest.mark.parametrize('text', ['25 m3', '25 mm', '25 cm', '25 m²abc'])
def test_unsupported_unit_suffix_is_not_partially_parsed_as_metres(text):
    result = quantities(text)
    assert result['mentions'] == []
    assert result['unmapped_digits']


def test_numeric_roles_remain_unverified_even_for_new_length_units():
    result = audit_numeric_bindings('Khoảng cách xe máy ít nhất 150 m',
                                    ['Khoảng cách cầu đường sắt ít nhất 150 m'])
    assert result['diagnostics'][0]['status'] == 'lexical_match_not_entailment'
    assert result['semantic_role_unverified'] is True
    assert result['may_override_guard'] is False
