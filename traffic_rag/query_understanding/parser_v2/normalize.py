"""Unicode normalization with a lossless map back to the original query."""

from __future__ import annotations

from dataclasses import dataclass
import unicodedata

from .schema import SourceSpan


@dataclass(frozen=True, slots=True)
class NormalizedText:
    original: str
    text: str
    # For every normalized character, the corresponding original character offset.
    offset_map: tuple[int, ...]
    # Exclusive original end offsets; needed when a folded character consumes
    # trailing NFD combining marks that emit no normalized character.
    end_offset_map: tuple[int, ...] = ()

    def original_span(self, start: int, end: int) -> SourceSpan:
        if start < 0 or end < start or end > len(self.text):
            raise ValueError("normalized span is out of bounds")
        if start == end:
            offset = self.offset_map[start] if start < len(self.offset_map) else len(self.original)
            return SourceSpan.from_text(self.original, offset, offset)
        original_start = self.offset_map[start]
        original_end = self.end_offset_map[end - 1] if self.end_offset_map else self.offset_map[end - 1] + 1
        return SourceSpan.from_text(self.original, original_start, original_end)


def normalize_text(value: str) -> NormalizedText:
    """Fold accents/case and whitespace while retaining character provenance."""

    original = str(value or "")
    chars: list[str] = []
    offsets: list[int] = []
    end_offsets: list[int] = []
    pending_space_at: int | None = None

    for original_index, original_char in enumerate(original):
        folded = "d" if original_char in "đĐ" else "".join(
            char for char in unicodedata.normalize("NFD", original_char) if not unicodedata.combining(char)
        ).casefold()
        if not folded:
            if end_offsets:
                end_offsets[-1] = original_index + 1
            continue
        for char in folded:
            if char.isspace():
                if chars and chars[-1] != " ":
                    pending_space_at = original_index
                continue
            if pending_space_at is not None:
                chars.append(" ")
                offsets.append(pending_space_at)
                end_offsets.append(pending_space_at + 1)
                pending_space_at = None
            # Typographic punctuation is normalized without changing length.
            char = {"–": "-", "—": "-", "“": '"', "”": '"', "’": "'"}.get(char, char)
            chars.append(char)
            offsets.append(original_index)
            end_offsets.append(original_index + 1)

    return NormalizedText(
        original=original,
        text="".join(chars),
        offset_map=tuple(offsets),
        end_offset_map=tuple(end_offsets),
    )
