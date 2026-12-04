"""Zero-call exact-text partition for advisory whole-draft review.

This replaces mechanical extraction only, not semantic decomposition. Empty
actor/action/condition/quantity fields mean unknown, never verified absence.
Every segment is conservatively factual so no apparent greeting, disclaimer,
citation or heading can hide unreviewed text. The reviewer must recheck all text.
"""
from __future__ import annotations

import re

from traffic_rag.runtime.proposition_review import validate_partition
from traffic_rag.runtime.semantic_coverage import CoverageContractError

MAX_DRAFT_CHARS = 16000
MAX_SEGMENTS = 32
DEFAULT_SEGMENT_CHARS = 1000
VERSION = 'deterministic-exact-draft-partition-v1'

# Whitespace belongs to the preceding segment and is never stripped. These are
# presentation boundaries only: a decimal, abbreviation or numbered item may
# still be cut. This is not a claim that one segment equals one legal proposition.
BOUNDARY = re.compile(r'(?:\r?\n[ \t]*\r?\n|[.!?。！？](?:[ \t]+|\r?\n))')


def partition_payload(draft, *, max_segment_chars=DEFAULT_SEGMENT_CHARS, max_segments=MAX_SEGMENTS):
    """Return the existing raw partition schema, preserving every code point.

    Prefer paragraph/sentence-like boundaries within a bounded window. Reserve
    enough remaining segment capacity so presentation preferences cannot silently
    drop a suffix. Otherwise cut mechanically at a code-point boundary. Reject
    impossible caller budgets; never enlarge budgets or truncate the draft.
    """
    if not isinstance(draft, str) or not 1 <= len(draft) <= MAX_DRAFT_CHARS:
        raise CoverageContractError('draft_budget')
    if (type(max_segment_chars) is not int or not 1 <= max_segment_chars <= MAX_DRAFT_CHARS
            or type(max_segments) is not int or not 1 <= max_segments <= MAX_SEGMENTS):
        raise CoverageContractError('deterministic_partition_settings')
    if len(draft) > max_segment_chars * max_segments:
        raise CoverageContractError('deterministic_partition_budget')
    boundaries = [match.end() for match in BOUNDARY.finditer(draft)]
    quotes, cursor = [], 0
    while cursor < len(draft):
        end = min(cursor + max_segment_chars, len(draft))
        if end < len(draft):
            remaining_slots = max_segments - len(quotes) - 1
            minimum_end = max(cursor + 1, len(draft) - remaining_slots * max_segment_chars)
            preferred_minimum = max(minimum_end, cursor + max(1, max_segment_chars // 2))
            candidates = [boundary for boundary in boundaries if preferred_minimum <= boundary <= end]
            if candidates:
                end = candidates[-1]
        quotes.append(draft[cursor:end])
        cursor = end
    if len(quotes) > max_segments or ''.join(quotes) != draft:
        raise CoverageContractError('deterministic_partition_invariant')
    payload = {'segments': [
        {'quote': quote, 'kind': 'factual', 'subject': '', 'action': '', 'conditions': '', 'quantities': []}
        for quote in quotes
    ]}
    validate_partition(payload, draft)
    return payload


def partition(draft, *, max_segment_chars=DEFAULT_SEGMENT_CHARS, max_segments=MAX_SEGMENTS):
    """Return the existing validated partition with IDs, offsets and draft hash.

    Structural success does not establish support, obligations, semantic units,
    legal correctness or query completeness. No model, source or user-role inference.
    """
    return validate_partition(partition_payload(draft, max_segment_chars=max_segment_chars, max_segments=max_segments), draft)
