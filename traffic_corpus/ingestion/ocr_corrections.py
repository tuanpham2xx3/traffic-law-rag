"""Conservative application policy for Gemini OCR correction proposals."""

from __future__ import annotations

import re
import unicodedata
from difflib import SequenceMatcher
from typing import Any


AUTO_APPLY_CONFIDENCE = 0.99
MAX_AUTO_PATCH_CHARS = 120
_SIGNATURE_METADATA_PREFIXES = (
    "nguoi ky:",
    "email:",
    "co quan:",
)
_PROTECTED_WORDS = re.compile(
    r"\b(dieu|khoan|diem|nghi dinh|thong tu|luat|bien so|ngay|thang|nam)\b",
    re.I,
)
_PROTECTED_UNITS = re.compile(
    r"(?:\b(?:km/?h|mg/?l|ml|kg|tan|dong|vnd|%|phan tram)\b|₫)",
    re.I,
)
# Official Công báo PDFs repeat a page header in several OCR layouts: the
# printed page number can appear before or after the header, and the header can
# share a line with the first words of the next legal sentence.  This pattern
# is intentionally strict and is only applied to the first few non-empty lines
# of each extracted page block below.
_CONG_BAO_FURNITURE_PREFIX = re.compile(
    r"^\s*(?:\d{1,3}\s+)?CÔNG BÁO/Số\s*\d*\s*\+\s*\d+/Ngày\s+"
    r"\d{1,2}-\d{1,2}-\d{4}"
    r"(?:\s+\d{1,3}(?=\s+(?:\d{1,3}\.\s|[^\d\s])|$))?"
)
_CONG_BAO_FURNITURE_SHORT = re.compile(
    r"^\s*(?:\d{1,3}\s+)?CÔNG BÁO/Số\s*\d*\s*\+\s*\d+\s*$"
)


def apply_review_corrections(
    text: str,
    issues: list[dict[str, Any]],
    *,
    review_mode: str,
) -> tuple[str, list[dict[str, Any]]]:
    """Apply only uniquely located, non-protected, high-confidence patches."""

    output = text
    ledger: list[dict[str, Any]] = []
    for index, issue in enumerate(issues):
        original = str(issue.get("original") or "")
        suggestion = str(issue.get("suggestion") or "")
        confidence = float(issue.get("confidence") or 0.0)
        support = str(issue.get("source_support") or "none")
        status = "proposed"
        reason = "manual_review_required"

        if not original or original == suggestion:
            status, reason = "human_rejected", "empty_or_noop_patch"
        elif not suggestion:
            if _is_safe_garbage_deletion(issue, output):
                output = output.replace(original, "", 1)
                status, reason = "auto_accepted", "safe_visual_garbage_deletion"
            else:
                reason = "deletion_requires_manual_review"
        elif _touches_protected_field(original, suggestion):
            status, reason = "blocked_invariant", "protected_legal_field"
        elif max(len(original), len(suggestion)) > MAX_AUTO_PATCH_CHARS:
            reason = "patch_too_large_for_auto_apply"
        elif (
            SequenceMatcher(None, original, suggestion).ratio() < 0.55
            and not _is_short_visual_patch(issue)
        ):
            reason = "patch_rewrites_too_much_text"
        elif confidence < AUTO_APPLY_CONFIDENCE:
            reason = "confidence_below_auto_apply_threshold"
        elif support not in {"page_image", "language_rule"}:
            reason = "insufficient_source_support"
        elif review_mode == "text_only" and support != "language_rule":
            reason = "text_only_review_cannot_authorize_visual_patch"
        else:
            output, located = _replace_uniquely_with_context(output, issue, suggestion)
            if located:
                status, reason = "auto_accepted", "passed_all_auto_apply_guards"
            else:
                reason = "original_not_uniquely_located"

        ledger.append(
            {
                "issue_index": index,
                "type": str(issue.get("type") or ""),
                "original": original,
                "suggestion": suggestion,
                "confidence": confidence,
                "source_support": support,
                "status": status,
                "reason": reason,
            }
        )
    return output, ledger


def strip_leading_signature_metadata(text: str) -> tuple[str, list[str]]:
    """Remove certificate metadata OCRed above a legal document's masthead.

    The rule is deliberately limited to the leading block.  Identical phrases in
    the legal body are preserved.
    """

    lines = text.splitlines()
    removed: list[str] = []
    output: list[str] = []
    in_leading_block = True

    for line in lines:
        folded = _ascii_fold(line).lower().strip()
        is_signature_metadata = in_leading_block and (
            folded.startswith(_SIGNATURE_METADATA_PREFIXES)
            or "thoi gian ky:" in folded
        )
        if is_signature_metadata:
            removed.append(line)
            continue

        if in_leading_block and _is_legal_masthead(line):
            in_leading_block = False
        output.append(line)

    return "\n".join(output).strip(), removed


def strip_page_furniture(text: str, *, page: int) -> tuple[str, list[str]]:
    """Drop a scanned page number when OCR emits it as a leading junk line."""

    lines = text.splitlines()
    removed: list[str] = []
    nonempty_seen = 0
    output: list[str] = []
    cong_bao_header_pending_page_number = False
    for line in lines:
        if line.strip():
            nonempty_seen += 1
        stripped = line.strip()
        cong_bao = _CONG_BAO_FURNITURE_PREFIX.match(line)
        if cong_bao:
            # Preserve any legal text that follows a same-line header, while
            # removing only the verified furniture prefix.  Native PDF blocks
            # sometimes place the footer at the end of a block, so this check
            # deliberately is not limited to the first three lines.
            remainder = line[cong_bao.end() :].lstrip()
            removed.append(line[: cong_bao.end()].rstrip())
            if remainder:
                output.append(remainder)
                cong_bao_header_pending_page_number = False
            else:
                cong_bao_header_pending_page_number = True
            continue
        if _CONG_BAO_FURNITURE_SHORT.fullmatch(line):
            removed.append(line.strip())
            cong_bao_header_pending_page_number = True
            continue
        if cong_bao_header_pending_page_number:
            # Some PDF blocks emit the footer header and its printed page
            # number as adjacent lines.  The printed number can be offset from
            # the PDF page index, so the strong preceding header is the safe
            # anchor here.
            if re.fullmatch(r"\d{1,3}", stripped):
                removed.append(line.strip())
                cong_bao_header_pending_page_number = False
                continue
            if stripped:
                cong_bao_header_pending_page_number = False
        match = re.fullmatch(r"[^\d\s]*(\d{1,3})[^\d\s]*", stripped)
        # Do not mistake a legal heading such as ``Điều 1. ...`` for a page
        # number. OCR often prefixes page numbers with one or two mojibake
        # glyphs (e.g. ``Â¡48``), so a strict ASCII-only check is insufficient;
        # a short line with no prose is the safe boundary.
        letters = sum(char.isalpha() for char in stripped)
        looks_like_number_line = len(stripped) <= 12 and letters <= 2
        if nonempty_seen <= 3 and match and looks_like_number_line and int(match.group(1)) == page:
            removed.append(line)
            continue
        output.append(line)
    return "\n".join(output).strip(), removed


def _is_legal_masthead(line: str) -> bool:
    folded = _ascii_fold(line).upper().strip()
    return (
        folded.startswith("CHINH PHU")
        or folded.startswith("CONG HOA XA HOI CHU NGHIA VIET NAM")
        or folded.startswith("SO:")
        or folded == "NGHI DINH"
    )


def _touches_protected_field(original: str, suggestion: str) -> bool:
    if re.findall(r"\d+", original) != re.findall(r"\d+", suggestion):
        return True
    original_folded = _ascii_fold(original)
    suggestion_folded = _ascii_fold(suggestion)
    if _PROTECTED_WORDS.findall(original_folded) != _PROTECTED_WORDS.findall(suggestion_folded):
        return True
    if _PROTECTED_UNITS.findall(original_folded) != _PROTECTED_UNITS.findall(suggestion_folded):
        return True
    return False


def _is_safe_garbage_deletion(issue: dict[str, Any], text: str) -> bool:
    original = str(issue.get("original") or "")
    if (
        str(issue.get("type") or "") not in {"garbage_token", "layout_loss"}
        or float(issue.get("confidence") or 0.0) < AUTO_APPLY_CONFIDENCE
        or str(issue.get("source_support") or "none") != "page_image"
        or not original
        or len(original) > (80 if str(issue.get("type")) == "layout_loss" else 16)
        or text.count(original) != 1
    ):
        return False
    if str(issue.get("type")) == "layout_loss":
        return not any(char.isdigit() for char in original)
    alphanumeric = sum(char.isalnum() for char in original)
    symbols = sum(not char.isalnum() and not char.isspace() for char in original)
    return alphanumeric <= 1 and symbols >= 2


def _is_short_visual_patch(issue: dict[str, Any]) -> bool:
    return (
        max(len(str(issue.get("original") or "")), len(str(issue.get("suggestion") or ""))) <= 3
        and float(issue.get("confidence") or 0.0) >= AUTO_APPLY_CONFIDENCE
        and str(issue.get("source_support") or "none") == "page_image"
        and str(issue.get("type") or "") in {"legal_marker", "strange_character", "mojibake"}
    )


def _replace_uniquely_with_context(
    text: str,
    issue: dict[str, Any],
    suggestion: str,
) -> tuple[str, bool]:
    original = str(issue.get("original") or "")
    if text.count(original) == 1:
        return text.replace(original, suggestion, 1), True

    left = str(issue.get("left_context") or "")
    right = str(issue.get("right_context") or "")
    anchors = [
        (left + original + right, len(left)),
        (left + original, len(left)),
        (original + right, 0),
    ]
    for anchor, offset in anchors:
        if not anchor or text.count(anchor) != 1:
            continue
        start = text.index(anchor) + offset
        end = start + len(original)
        return text[:start] + suggestion + text[end:], True
    return text, False


def _ascii_fold(value: str) -> str:
    value = value.replace("đ", "d").replace("Đ", "D")
    return "".join(
        char for char in unicodedata.normalize("NFD", value) if unicodedata.category(char) != "Mn"
    )
