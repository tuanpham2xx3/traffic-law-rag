"""Small deterministic reranker that preserves top-k membership."""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any

from traffic_corpus.chunking.bm25 import parse_legal_location, strip_vietnamese_accents, tokenize


@dataclass(frozen=True)
class LegalRerankWeights:
    rank: float = 1.0
    lexical: float = 0.15
    phrase: float = 0.25
    location: float = 0.35
    numeric: float = 0.25
    vehicle: float = 0.25


PRESETS = {
    "rank_locked_10": LegalRerankWeights(10.0, 0.15, 0.25, 0.35, 0.25, 0.25),
    "rank_locked_5": LegalRerankWeights(5.0, 0.15, 0.25, 0.35, 0.25, 0.25),
    "rank_locked_3": LegalRerankWeights(3.0, 0.15, 0.25, 0.35, 0.25, 0.25),
    "rank_locked_2": LegalRerankWeights(2.0, 0.15, 0.25, 0.35, 0.25, 0.25),
    "conservative": LegalRerankWeights(),
    "balanced": LegalRerankWeights(0.65, 0.2, 0.4, 0.5, 0.35, 0.35),
    "semantic": LegalRerankWeights(0.4, 0.25, 0.55, 0.65, 0.45, 0.45),
}


def _body(row: dict[str, Any]) -> str:
    return str(row.get("text") or row.get("body") or row.get("enriched_text") or "")


def _ngrams(values: list[str], size: int) -> set[tuple[str, ...]]:
    return {tuple(values[index : index + size]) for index in range(len(values) - size + 1)}


def _lexical(query: str, body: str) -> float:
    query_tokens = set(tokenize(query))
    if not query_tokens:
        return 0.0
    return len(query_tokens & set(tokenize(body))) / len(query_tokens)


def _phrase(query: str, body: str) -> float:
    query_tokens = tokenize(query)
    body_tokens = tokenize(body)
    values = []
    for size in (2, 3):
        query_ngrams = _ngrams(query_tokens, size)
        values.append(
            len(query_ngrams & _ngrams(body_tokens, size)) / len(query_ngrams)
            if query_ngrams
            else 0.0
        )
    return sum(values) / len(values)


def _location(query: str, row: dict[str, Any]) -> float:
    parsed = (parse_legal_location(query).get("parsed_location") or {})
    fields = (("doc_id", "doc_id"), ("article", "article"), ("clause", "clause"), ("point", "point"))
    expected = [(row_key, str(parsed[key])) for key, row_key in fields if parsed.get(key) is not None]
    if not expected:
        return 0.0
    return sum(str(row.get(row_key) or "") == value for row_key, value in expected) / len(expected)


def _numeric(query: str, body: str) -> float:
    numbers = set(re.findall(r"(?<!\w)\d+(?:[.,]\d+)?", strip_vietnamese_accents(query)))
    if not numbers:
        return 0.0
    body_numbers = set(re.findall(r"(?<!\w)\d+(?:[.,]\d+)?", strip_vietnamese_accents(body)))
    return len(numbers & body_numbers) / len(numbers)


def _vehicle(query: str, body: str) -> float:
    folded_query = strip_vietnamese_accents(query).lower()
    folded_body = strip_vietnamese_accents(body).lower()
    groups = (
        ("xe may", "mo to", "xe gan may"),
        ("o to", "xe con"),
        ("xe dap", "xe dap may"),
        ("xe tai",),
        ("xe khach",),
    )
    selected = [group for group in groups if any(term in folded_query for term in group)]
    if not selected:
        return 0.0
    return max(float(any(term in folded_body for term in group)) for group in selected)


def rerank_top_k(
    query: str,
    rows: list[dict[str, Any]],
    *,
    preset: str = "conservative",
) -> list[dict[str, Any]]:
    """Reorder rows only; never add or remove a top-k member."""
    weights = PRESETS[preset]
    scored = []
    for rank, row in enumerate(rows, start=1):
        body = _body(row)
        features = {
            "rank": 1.0 / rank,
            "lexical": _lexical(query, body),
            "phrase": _phrase(query, body),
            "location": _location(query, row),
            "numeric": _numeric(query, body),
            "vehicle": _vehicle(query, body),
        }
        score = sum(features[name] * getattr(weights, name) for name in features)
        scored.append(
            {
                **row,
                "rerank_score": score,
                "rerank_original_rank": rank,
                "rerank_features": features,
            }
        )
    scored.sort(
        key=lambda row: (
            -float(row["rerank_score"]),
            int(row["rerank_original_rank"]),
            str(row.get("chunk_id") or ""),
        )
    )
    return scored
