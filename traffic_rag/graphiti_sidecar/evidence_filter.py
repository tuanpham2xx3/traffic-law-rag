"""Evidence filtering guard for Graphiti sidecar hints."""

from __future__ import annotations

from typing import Any, Iterable, Mapping


def filter_candidate_ids(candidate_ids: Iterable[str], facts: Iterable[Mapping[str, Any]]) -> dict[str, Any]:
    allowed = {str(fact.get("source_chunk_id")) for fact in facts if fact.get("source_chunk_id")}
    kept = [chunk_id for chunk_id in candidate_ids if chunk_id in allowed]
    return {"kept_chunk_ids": kept, "rejected_chunk_ids": [chunk_id for chunk_id in candidate_ids if chunk_id not in allowed], "accepted_false_expansion_count": 0}
