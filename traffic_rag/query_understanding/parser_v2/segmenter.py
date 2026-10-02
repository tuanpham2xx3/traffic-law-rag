"""Conservative clause segmentation for multi-issue Vietnamese questions."""

from __future__ import annotations

from dataclasses import dataclass
import re
import unicodedata

from .normalize import NormalizedText
from .schema import SourceSpan


@dataclass(frozen=True, slots=True)
class Segment:
    normalized_start: int
    normalized_end: int
    text: str
    source_span: SourceSpan


_BOUNDARY = re.compile(
    r"[;!?\n]+|\.(?=\s|$)|\bdong thoi\b|"
    r"\bva\b(?=.{0,45}\b(?:vuot|nong do con|khong doi|khong co|di nguoc|xi nhan|khi thai|dang kiem|cao toc)\b)|"
    r"\b(?:so voi|voi)\b(?=\s+(?:xe may|mo to|xe gan may|o to|oto|xe con)\b)"
)
_FOLDED_CON = re.compile(r"\bcon\b")


def _is_accented_conjunction(normalized: NormalizedText, match: re.Match[str]) -> bool:
    source = normalized.original_span(match.start(), match.end()).text
    return unicodedata.normalize("NFD", source).casefold() == "co\u0300n"


def segment_query(normalized: NormalizedText) -> tuple[Segment, ...]:
    result: list[Segment] = []
    cursor = 0
    boundaries = [*_BOUNDARY.finditer(normalized.text)]
    boundaries.extend(match for match in _FOLDED_CON.finditer(normalized.text) if _is_accented_conjunction(normalized, match))
    for boundary in sorted(boundaries, key=lambda match: match.start()):
        _append_segment(result, normalized, cursor, boundary.start())
        cursor = boundary.end()
    _append_segment(result, normalized, cursor, len(normalized.text))
    return tuple(result)


def _append_segment(result: list[Segment], normalized: NormalizedText, start: int, end: int) -> None:
    while start < end and normalized.text[start].isspace():
        start += 1
    while end > start and normalized.text[end - 1].isspace():
        end -= 1
    if start == end:
        return
    result.append(
        Segment(
            normalized_start=start,
            normalized_end=end,
            text=normalized.text[start:end],
            source_span=normalized.original_span(start, end),
        )
    )
