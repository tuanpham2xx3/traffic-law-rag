"""Context-bound legal quantity extraction for Parser V2."""

from __future__ import annotations

import re

from .normalize import NormalizedText, normalize_text
from .schema import QuantityKind, QuantityV2, SourceSpan


_NUM = r"(?:\d+(?:[,.]\d+)?|mot|hai|ba|bon|tu|nam|sau|bay|tam|chin|muoi)"
_WORD_NUMBERS = {
    "mot": 1.0,
    "hai": 2.0,
    "ba": 3.0,
    "bon": 4.0,
    "tu": 4.0,
    "nam": 5.0,
    "sau": 6.0,
    "bay": 7.0,
    "tam": 8.0,
    "chin": 9.0,
    "muoi": 10.0,
}
_SPEED_UNIT = r"km\s*/?\s*(?:h|gio)"
_ALCOHOL_UNIT = r"mg\s*/\s*(?:l|lit|100\s*m[lL])"


def _number(raw: str) -> float:
    token = raw.casefold().strip()
    return _WORD_NUMBERS.get(token, float(token.replace(",", ".")) if token[0].isdigit() else 0.0)


def _span(normalized: NormalizedText, match: re.Match[str]) -> SourceSpan:
    return normalized.original_span(match.start(), match.end())


def _overlaps(span: SourceSpan, occupied: list[tuple[int, int]]) -> bool:
    return any(span.start < end and start < span.end for start, end in occupied)


def _alcohol_unit(raw: str, nearby: str) -> str:
    compact = re.sub(r"\s+", "", raw.casefold())
    if "100ml" in compact or "mau" in nearby:
        return "mg/100mL_blood"
    return "mg/L_breath"


def extract_quantities(value: str | NormalizedText) -> tuple[QuantityV2, ...]:
    normalized = value if isinstance(value, NormalizedText) else normalize_text(value)
    text = normalized.text
    found: list[QuantityV2] = []
    occupied: list[tuple[int, int]] = []

    # Legal document identifiers are never measurement candidates.
    protected = [match.span() for match in re.finditer(r"\b\d{1,4}\s*/\s*\d{4}\b", text)]

    interval_re = re.compile(
        rf"\b(?P<lower_word>tren|hon|tu)\s+(?P<lower>{_NUM})\s*(?:{_SPEED_UNIT}\s*)?(?:den|toi|-)\s+(?P<upper>{_NUM})\s*(?P<unit>{_SPEED_UNIT})\b"
    )
    for match in interval_re.finditer(text):
        source = _span(normalized, match)
        found.append(
            QuantityV2(
                kind=QuantityKind.SPEED_EXCESS,
                lower=_number(match.group("lower")),
                upper=_number(match.group("upper")),
                lower_inclusive=match.group("lower_word") == "tu",
                upper_inclusive=True,
                unit="km/h",
                source_span=source,
            )
        )
        occupied.append((source.start, source.end))

    open_lower_re = re.compile(
        rf"(?:qua|vuot)\s+toc\s+do(?:\s+quy\s+dinh)?\s+(?P<lower_word>tren|hon)\s+(?P<lower>{_NUM})\s*(?P<unit>{_SPEED_UNIT})\b"
    )
    for match in open_lower_re.finditer(text):
        source = _span(normalized, match)
        if _overlaps(source, occupied):
            continue
        found.append(
            QuantityV2(
                kind=QuantityKind.SPEED_EXCESS,
                lower=_number(match.group("lower")),
                upper=None,
                lower_inclusive=False,
                upper_inclusive=None,
                unit="km/h",
                source_span=source,
            )
        )
        occupied.append((source.start, source.end))

    speed_re = re.compile(rf"(?P<num>{_NUM})\s*(?P<unit>{_SPEED_UNIT})\b")
    speed_matches: list[tuple[re.Match[str], QuantityKind]] = []
    for match in speed_re.finditer(text):
        source = _span(normalized, match)
        if _overlaps(source, occupied):
            continue
        prefix = text[max(0, match.start() - 28) : match.start()]
        if re.search(r"(?:gioi han|toc do cho phep|duoc phep)\s*$", prefix):
            kind = QuantityKind.SPEED_LIMIT
        elif re.search(r"(?:vuot|qua)\s*(?:toc do\s*)?(?:dung\s*)?$", prefix):
            kind = QuantityKind.SPEED_EXCESS
        elif re.search(r"(?:chay|di|toc do thuc te)\s*$", prefix):
            kind = QuantityKind.SPEED_ACTUAL
        else:
            kind = QuantityKind.OTHER
        speed_matches.append((match, kind))
        found.append(QuantityV2(kind=kind, value=_number(match.group("num")), unit="km/h", source_span=source))
        occupied.append((source.start, source.end))

    actual = [(m, q) for (m, kind), q in zip(speed_matches, [q for q in found if q.unit == "km/h" and q.value is not None]) if kind == QuantityKind.SPEED_ACTUAL]
    limits = [(m, q) for (m, kind), q in zip(speed_matches, [q for q in found if q.unit == "km/h" and q.value is not None]) if kind == QuantityKind.SPEED_LIMIT]
    if len(actual) == 1 and len(limits) == 1:
        actual_q, limit_q = actual[0][1], limits[0][1]
        excess = max(0.0, float(actual_q.value) - float(limit_q.value))
        start = min(actual_q.source_span.start, limit_q.source_span.start)
        end = max(actual_q.source_span.end, limit_q.source_span.end)
        found.append(
            QuantityV2(
                kind=QuantityKind.SPEED_EXCESS,
                value=excess,
                unit="km/h",
                source_span=SourceSpan.from_text(normalized.original, start, end),
                derived_from=(actual_q.source_span, limit_q.source_span),
            )
        )

    alcohol_re = re.compile(rf"(?P<num>{_NUM})\s*(?P<unit>{_ALCOHOL_UNIT})\b", re.IGNORECASE)
    for match in alcohol_re.finditer(text):
        source = _span(normalized, match)
        if _overlaps(source, occupied) or any(match.start() < end and start < match.end() for start, end in protected):
            continue
        nearby = text[max(0, match.start() - 30) : min(len(text), match.end() + 30)]
        found.append(
            QuantityV2(
                kind=QuantityKind.ALCOHOL,
                value=_number(match.group("num")),
                unit=_alcohol_unit(match.group("unit"), nearby),
                source_span=source,
            )
        )
        occupied.append((source.start, source.end))

    count_patterns = (
        (QuantityKind.CONSUMPTION_COUNT, re.compile(rf"(?P<num>{_NUM})\s*(?:lon|chai|coc)\s*(?:bia|ruou)\b"), "item"),
        (QuantityKind.PASSENGER_COUNT, re.compile(rf"\bcho\s+(?P<num>{_NUM})\s*(?:nguoi|khach)\b"), "person"),
        (
            QuantityKind.VEHICLE_AGE,
            re.compile(rf"(?P<num>{_NUM})\s*nam\b(?=.{{0,25}}(?:su dung|tuoi xe|khi thai|kiem dinh))|(?:xe|su dung).{{0,25}}?(?P<num2>{_NUM})\s*nam\b"),
            "year",
        ),
    )
    for kind, pattern, unit in count_patterns:
        for match in pattern.finditer(text):
            source = _span(normalized, match)
            if _overlaps(source, occupied):
                continue
            raw_num = match.groupdict().get("num") or match.groupdict().get("num2")
            found.append(QuantityV2(kind=kind, value=_number(str(raw_num)), unit=unit, source_span=source))
            occupied.append((source.start, source.end))

    return tuple(sorted(found, key=lambda quantity: (quantity.source_span.start, quantity.kind.value)))
