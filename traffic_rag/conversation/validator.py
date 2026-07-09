"""RF12 validation helpers for gates and tests."""

from __future__ import annotations

from typing import Any


def contains_forbidden_plaintext(value: Any, forbidden_values: list[str] | tuple[str, ...]) -> bool:
    text = repr(value)
    return any(item and item in text for item in forbidden_values)


def citations_are_chunk_ids(citations: list[str] | tuple[str, ...]) -> bool:
    return all("::" in str(item) for item in citations)


def no_cross_conversation_seed(*, expected_seed_ids: set[str], actual_seed_ids: set[str]) -> bool:
    return actual_seed_ids.isdisjoint(expected_seed_ids)
