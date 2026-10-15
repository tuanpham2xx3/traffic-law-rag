"""Deterministic guard for explicit legal references in a user query.

The guard does not decide the legal answer.  It only prevents the answer
pipeline from silently replacing a cited, unavailable authority with a
different authority that happens to discuss the same conduct.
"""

from __future__ import annotations

import re
import unicodedata
from collections.abc import Iterable


def _fold(value: str) -> str:
    normalized = unicodedata.normalize("NFD", value.casefold())
    ascii_like = "".join(ch for ch in normalized if unicodedata.category(ch) != "Mn")
    return " ".join(ascii_like.replace("đ", "d").split())


def _available_units(chunk_ids: Iterable[str]) -> tuple[set[str], set[str]]:
    ids = {str(value).upper() for value in chunk_ids if value}
    docs = {value.split("::", 1)[0] for value in ids}
    return ids, docs


def explicit_reference_gap(query: str, chunk_ids: Iterable[str]) -> str | None:
    """Return a stable reason when a specifically cited authority is unavailable."""

    folded = _fold(query)
    ids, docs = _available_units(chunk_ids)

    if "chua cong bo" in folded or "cong van mat" in folded:
        return "unpublished_or_nonpublic_authority"

    document: str | None = None
    formal = re.search(r"\b(nghi dinh|thong tu)\s+(\d{1,3})\s*/\s*(\d{4})", folded)
    if formal:
        prefix = "ND" if formal.group(1) == "nghi dinh" else "TT"
        stem = f"{prefix}-{formal.group(2)}-{formal.group(3)}"
        matches = sorted(doc for doc in docs if doc == stem or doc.startswith(f"{stem}-"))
        if not matches:
            return "unknown_document_reference"
        document = matches[0]
    else:
        short = re.search(r"\b(nghi dinh|thong tu)\s+(\d{1,3})\b", folded)
        if short:
            prefix = "ND" if short.group(1) == "nghi dinh" else "TT"
            stem = f"{prefix}-{short.group(2)}-"
            matches = sorted(doc for doc in docs if doc.startswith(stem))
            if matches:
                document = matches[0]

    if "luat trat tu" in folded and "an toan giao thong duong bo" in folded:
        document = "LAW-TTATGTDB-2024-P1" if "LAW-TTATGTDB-2024-P1" in docs else "LAW-TTATGTDB-2024"
    elif re.search(r"\bluat (?:giao thong|duong bo)", folded):
        law_years = [int(year) for year in re.findall(r"\bluat\b.{0,60}?\b(20\d{2})\b", folded)]
        known_law_years = {
            year
            for year in law_years
            if any(str(year) in doc and doc.startswith("LAW-") for doc in docs)
        }
        transition_question = any(
            marker in folded
            for marker in ("het hieu luc", "bai bo", "thay the", "chuyen tiep")
        )
        for year in law_years:
            if year in known_law_years:
                continue
            # A transition provision in a newer, available law can establish
            # when an older law ceases to apply without requiring the older
            # law itself to be present in the answer corpus.
            if transition_question and any(known_year > year for known_year in known_law_years):
                continue
            return "unknown_law_reference"

    if not document:
        return None

    article = re.search(r"\bdieu\s+(\d{1,3})\b", folded)
    if article:
        canonical_document = re.sub(r"-P\d+$", "", document)
        document_parts = {doc for doc in docs if re.sub(r"-P\d+$", "", doc) == canonical_document}
        article_markers = {f"{doc}::DIEU_{int(article.group(1))}" for doc in document_parts}
        matching_articles = {item for item in ids if any(
            item == marker or item.startswith(marker + "::") for marker in article_markers)}
        if not matching_articles:
            return "unknown_article_reference"
        clause = re.search(r"\bkhoan\s+(\d{1,3})\b", folded)
        if clause and not any(f"::KHOAN_{int(clause.group(1))}" in item for item in matching_articles):
            return "unknown_clause_reference"

    return None
