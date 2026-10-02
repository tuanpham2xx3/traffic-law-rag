"""Deterministic post-OCR fixes for high-confidence Vietnamese legal text errors."""

from __future__ import annotations

import re
from dataclasses import dataclass


@dataclass(frozen=True)
class OcrFix:
    fix_id: str
    original: str
    corrected: str
    count: int


_LITERAL_FIXES: list[tuple[str, str, str]] = [
    ("dieu_wrong_tone_lower", "Điêu", "Điều"),
    ("dieu_wrong_tone_upper", "ĐIÊU", "ĐIỀU"),
    ("diem_wrong_tone_lower", "điêm", "điểm"),
    ("diem_wrong_tone_title", "Điêm", "Điểm"),
    ("diem_wrong_tone_upper", "ĐIÊM", "ĐIỂM"),
    ("diem_wrong_vowel_lower", "điệm", "điểm"),
    ("diem_wrong_vowel_title", "Điệm", "Điểm"),
    ("phuong_wrong_vowel", "phưong", "phương"),
    ("thong_wrong_vowel", "thòng", "thông"),
    ("bo_sung_wrong_tone", "bô sung", "bổ sung"),
    ("bo_sung_wrong_tone_2", "bỗ sung", "bổ sung"),
    ("bo_sung_wrong_tone_3", "bồ sung", "bổ sung"),
    ("sua_doi_wrong_tone", "sửa đỗi", "sửa đổi"),
    ("sua_doi_wrong_tone_title", "Sửa đỗi", "Sửa đổi"),
    ("ho_so_wrong_tone", "hô sơ", "hồ sơ"),
    ("ho_so_wrong_tone_2", "hỗ sơ", "hồ sơ"),
    ("ho_so_wrong_tone_3", "hề sơ", "hồ sơ"),
    ("bien_so_wrong_tone", "biên số", "biển số"),
    ("bien_so_wrong_tone_2", "biền số", "biển số"),
    ("quoc_wrong_tone", "quôc", "quốc"),
    ("cap_wrong_tone", "câp", "cấp"),
    ("tham_quyen_wrong_tone", "thâm quyền", "thẩm quyền"),
    ("to_chuc_wrong_tone", "tô chức", "tổ chức"),
    ("hanh_vi_wrong_tone", "hành vị", "hành vi"),
    ("ket_cau_wrong_tone", "kêt câu", "kết cấu"),
    ("ha_tang_wrong_tone", "hạ tâng", "hạ tầng"),
]

_PHRASE_FIXES: list[tuple[str, re.Pattern[str], str]] = [
    ("point_i_inverted_bang", re.compile(r"\bđiểm\s+¡(?:\s+¡)?(?=\s|[,;.])", re.I), "điểm i"),
    ("giay_khai_wrong_tone", re.compile(r"\bgiây\s+khai\b", re.I), "giấy khai"),
    ("giay_to_wrong_tone", re.compile(r"\bgiây\s+tờ\b", re.I), "giấy tờ"),
    ("giay_phep_wrong_tone", re.compile(r"\bgiây\s+phép\b", re.I), "giấy phép"),
    ("giay_hen_wrong_tone", re.compile(r"\bgiây\s+hẹn\b", re.I), "giấy hẹn"),
    ("giay_chung_wrong_tone", re.compile(r"\bgiây\s+chứng\b", re.I), "giấy chứng"),
]

_LINE_FIXES: list[tuple[str, re.Pattern[str], str]] = [
    ("point_marker_i_inverted_bang", re.compile(r"^(\s*)¡\)\s+", re.M), r"\1i) "),
    ("point_marker_A_to_a", re.compile(r"^(\s*)A\)\s+", re.M), r"\1a) "),
    ("point_marker_leading_comma_to_plain", re.compile(r"^(\s*),([a-zđ])\)\s+", re.M), r"\1\2) "),
    ("point_marker_dot_to_paren", re.compile(r"^(\s*)([a-zđ])\.\s+", re.M), r"\1\2) "),
    ("clause_marker_roman_i_sua_doi_to_1", re.compile(r"^(\s*)I\.\s+(Sửa)\b", re.M), r"\g<1>1. \2"),
    ("point_marker_8_to_g_van_chuyen_hanh_khach", re.compile(r"^(\s*)8\)\s+(Điều khiển xe vận)", re.M), r"\1g) \2"),
]


def apply_safe_ocr_fixes(text: str) -> tuple[str, list[OcrFix]]:
    """Apply conservative OCR fixes and return an audit list.

    These rules intentionally avoid ambiguous number/letter fixes such as
    ``Điều §`` or ``khoản I`` because those can change legal citations.
    """
    fixed = text
    audit: list[OcrFix] = []
    for fix_id, original, corrected in _LITERAL_FIXES:
        fixed, count = _replace_literal(fixed, original, corrected)
        if count:
            audit.append(OcrFix(fix_id=fix_id, original=original, corrected=corrected, count=count))
    for fix_id, pattern, replacement in _PHRASE_FIXES:
        fixed, count = _replace_pattern(fixed, pattern, replacement)
        if count:
            audit.append(OcrFix(fix_id=fix_id, original=pattern.pattern, corrected=replacement, count=count))
    for fix_id, pattern, replacement in _LINE_FIXES:
        fixed, count = _replace_pattern(fixed, pattern, replacement)
        if count:
            audit.append(OcrFix(fix_id=fix_id, original=pattern.pattern, corrected=replacement, count=count))
    return fixed, audit


def _replace_literal(text: str, original: str, corrected: str) -> tuple[str, int]:
    count = text.count(original)
    if count <= 0:
        return text, 0
    return text.replace(original, corrected), count


def _replace_pattern(text: str, pattern: re.Pattern[str], replacement: str) -> tuple[str, int]:
    fixed, count = pattern.subn(replacement, text)
    return fixed, count
