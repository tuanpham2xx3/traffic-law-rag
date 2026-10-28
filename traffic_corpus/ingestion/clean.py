"""Normalize Unicode, strip PDF noise, merge broken lines, format headings."""

from __future__ import annotations

import re
import unicodedata

# Vietnamese literals as Unicode escapes so file stays valid UTF-8 on all editors.
_THU_VIEN = "Th\u01b0 vi\u1ec7n ph\u1eadp lu\u1eadt"
_MA_TRA_CUU = "M\xe3 tra c\u1eedu"
_CAN_DIEN = "[C\u1ea7n \u0111i\u1ec1n th\xf4ng tin]"
_LUA_CHON = "[L\u1ef1a ch\u1ecdn]"

RE_HEADER_NOISE = re.compile(
    r"^\d{1,2}/\d{1,2}/\d{2,4},.*about:blank\s*$",
    re.IGNORECASE | re.MULTILINE,
)
RE_FOOTER_NOISE = re.compile(
    r"about:blank\s+\d+/\d+|"
    + re.escape(_THU_VIEN)
    + "|"
    + re.escape(_MA_TRA_CUU),
    re.IGNORECASE | re.MULTILINE,
)
RE_PAGE_NUM = re.compile(r"^(Trang\s+)?\d+(\s*/\s*\d+)?\s*$", re.MULTILINE)
# OCR/page margin: a line that is only a small signed integer (e.g. "-21", "7").
RE_STANDALONE_MARGIN_NUM = re.compile(r"^-?\d{1,3}\s*$")
RE_DOTS = re.compile(r"\.{5,}")
RE_DATE_LINE = re.compile(
    r"(?:\*\*)*(ng\xe0y\s+\d+\s+th\xe1ng\s+\d+\s+n\u0103m\s+\d{4})(?:\*\*)*",
    re.IGNORECASE,
)
RE_CHECKBOX = re.compile(r"[\u2610\u2611\u25A1\u25A0]")

_RE_HEAD_CHUONG = re.compile(r"^(Ch\u01b0\u01a1ng\s+[IVXLCDM0-9]+)", re.I)
_RE_HEAD_PHAN = re.compile(r"^(Ph\u1ea7n\s+[IVXLCDM0-9]+)", re.I)
_RE_DIEU_WORD = r"(?:\u0110i\u1ec1u|\u0110iu|\u00d0iu|Diu)"
# Require a dot after the article number so "?i?u 11 Th?ng t?" (citation) is not a heading.
_RE_HEAD_DIEU = re.compile(rf"^({_RE_DIEU_WORD}\s+\d+)\.\s+\S", re.I)
_RE_HEAD_MUC = re.compile(r"^(M\u1ee5c\s+\d+)", re.I)
_RE_MERGE_BLOCK = re.compile(
    rf"^(Ch\u01b0\u01a1ng|Ph\u1ea7n|{_RE_DIEU_WORD}|M\u1ee5c)\b",
    re.I,
)
_RE_MERGE_KHOAN = re.compile(r"^\d+[\.\)]\s+[A-Z\u0110]")
_RE_MERGE_DIEM = re.compile(r"^[a-z\u0111]\)\s", re.I)

# OCR: bullet "a)" misread as "8)" after underscore/dot noise (common in TT scans).
_RE_OCR_LEADING_8_AS_A = re.compile(r"^\s*[_\.\s]+\s*8\s*\)\s*", re.I)
# Stray ". " before a numbered clause (e.g. ". 2. Trách nhiệm").
_RE_OCR_LEADING_DOT_BEFORE_NUMBER = re.compile(r"^\.\s+(\d+\.\s+)")
# Heading line with a leading underscore before "Điều".
_RE_OCR_UNDERBAR_BEFORE_DIEU = re.compile(
    rf"^\s*_\s+({_RE_DIEU_WORD}\s+)", re.I
)
# "Mục 7 | TITLE" — pipe used as separator in OCR instead of punctuation.
_RE_OCR_MUC_PIPE = re.compile(r"^(M\u1ee5c\s+\d+)\s*\|\s*", re.I)


def _ocr_clean_line(s: str) -> str:
    """Fix common OCR artifacts on a single line (paragraph / heading, not tables)."""
    t = s
    t = _RE_OCR_LEADING_8_AS_A.sub("a) ", t)
    t = _RE_OCR_LEADING_DOT_BEFORE_NUMBER.sub(r"\1", t)
    t = _RE_OCR_UNDERBAR_BEFORE_DIEU.sub(r"\1", t)
    t = _RE_OCR_MUC_PIPE.sub(r"\1. ", t)
    # Trailing table-column pipe leaked into body text (line does not start a MD table row).
    if not t.lstrip().startswith("|"):
        t = re.sub(r"\s+\|\s*$", "", t)
    # Orphan ": " after ")." at end of line (e.g. OCR "... xe). :")
    t = re.sub(r"\)\s*\.\s*:\s*$", ").", t)
    # Trailing underscore fragment (OCR noise after a word).
    t = re.sub(r"\s+_\s*$", "", t)
    return t


def clean_text(raw: str) -> str:
    text = unicodedata.normalize("NFC", raw)
    text = RE_HEADER_NOISE.sub("", text)
    text = RE_FOOTER_NOISE.sub("", text)
    lines = text.splitlines()
    kept: list[str] = []
    for line in lines:
        st = line.strip()
        if RE_PAGE_NUM.match(st):
            continue
        if RE_STANDALONE_MARGIN_NUM.match(st):
            continue
        s = line.rstrip()
        s = _ocr_clean_line(s)
        s = RE_DOTS.sub(_CAN_DIEN, s)
        s = RE_CHECKBOX.sub(_LUA_CHON, s)
        s = RE_DATE_LINE.sub(lambda m: f"**{m.group(1)}**", s)
        kept.append(s)
    text = "\n".join(kept)
    text = merge_lines(text)
    text = re.sub(r"\n{3,}", "\n\n", text).strip()
    return text


def merge_lines(text: str) -> str:
    """Join soft line breaks inside paragraphs (heuristic)."""
    lines = text.splitlines()
    if not lines:
        return ""
    out: list[str] = []
    buf = lines[0].rstrip()
    for line in lines[1:]:
        s = line.rstrip()
        if not s:
            out.append(buf)
            buf = ""
            continue
        if not buf:
            buf = s
            continue
        if _should_merge(buf, s):
            sep = "" if buf.endswith("-") else " "
            buf = buf.rstrip() + sep + s.lstrip()
        else:
            out.append(buf)
            buf = s
    if buf:
        out.append(buf)
    return "\n".join(out)


def _should_merge(prev: str, nxt: str) -> bool:
    if _RE_MERGE_BLOCK.match(nxt):
        return False
    if _RE_MERGE_KHOAN.match(nxt):
        return False
    if _RE_MERGE_DIEM.match(nxt):
        return False
    # Markdown table rows / separator lines / blockquotes must stand alone.
    if nxt.startswith(("|", ">", "**")):
        return False
    # A bolded caption ("**B\u1ea3ng 1**") should not be glued onto the
    # following table row even though it is short.
    if prev.endswith("**"):
        return False
    # Avoid joining "... ?i?u 8 v?" + "?i?u 11 Th?ng t? n?y" into one line.
    if re.search(r"\b(v\xe0|ho\u1eb7c)\s*$", prev.rstrip(), re.I):
        return False
    if prev.endswith((".", "?", "!", ":", ";")):
        return False
    if len(prev) < 12:
        return True
    return nxt[:1].islower() or (nxt and nxt[0] in "0123456789\"'(")


def format_headings(text: str) -> str:
    """Promote Ch\u01b0\u01a1ng / Ph\u1ea7n / \u0110i\u1ec1u / M\u1ee5c lines to ATX headings."""
    lines = text.splitlines()
    out: list[str] = []
    for line in lines:
        s = line.strip()
        if _RE_HEAD_CHUONG.match(s):
            out.append("# " + s)
        elif _RE_HEAD_PHAN.match(s):
            out.append("# " + s)
        elif _RE_HEAD_DIEU.match(s):
            out.append("## " + s)
        elif _RE_HEAD_MUC.match(s):
            out.append("### " + s)
        else:
            out.append(line)
    return "\n".join(out)
