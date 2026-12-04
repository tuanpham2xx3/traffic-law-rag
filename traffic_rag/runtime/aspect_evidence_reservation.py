"""Offline final Top20 reservation using one original-query global pool ranking.

No new source, semantic-support claim, Gold routing, model calls or serving wiring.
First six global positions are immutable; aspect reservations use that same rank.
"""
from __future__ import annotations

from collections.abc import Mapping, Sequence
import copy

from traffic_rag.runtime.aspect_allocation import GOLD_FIELDS

VERSION = "offline-aspect-evidence-reservation-v1"


def reserve_evidence(pool: Sequence[dict], global_ranked_ids: Sequence[str],
                     channels: Mapping[str, Sequence[str]], *, enabled: bool = True,
                     top_k: int = 20) -> list[dict]:
    """Return C global Top20 when disabled, or D protected6 +2/aspect +global fill.

    Pool <=50; global ranking must cover every exact pool ID once. Channel IDs
    must already be admitted to that pool; channel duplicate IDs do not earn
    extra slots. Up to two *additional unselected* records per aspect are reserved.
    Reservation is allocation only, never semantic relevance or claim support.
    """
    if not isinstance(enabled, bool):
        raise ValueError("enabled must be boolean")
    if isinstance(top_k, bool) or not isinstance(top_k, int) or not 1 <= top_k <= 20:
        raise ValueError("top_k must be between 1 and 20")
    if not isinstance(pool, (list, tuple)) or len(pool) > 50:
        raise ValueError("Full admitted pool must be a sequence capped at 50")
    indexed = {}
    for row in pool:
        if not isinstance(row, dict) or not isinstance(row.get("chunk_id"), str) or not isinstance(row.get("text"), str):
            raise ValueError("Full original source records required")
        if GOLD_FIELDS.intersection(row):
            raise ValueError("Gold labels cannot be reservation inputs")
        cid = row["chunk_id"]
        if cid in indexed:
            raise ValueError("Duplicate pool identity")
        indexed[cid] = row
    if not isinstance(global_ranked_ids, (list, tuple)) or any(not isinstance(cid, str) for cid in global_ranked_ids):
        raise ValueError("Global ranking must contain exact source IDs")
    if len(global_ranked_ids) != len(indexed) or len(set(global_ranked_ids)) != len(indexed) or set(global_ranked_ids) != set(indexed):
        raise ValueError("Global ranking must be an exact permutation of ALL pool sources")
    if not isinstance(channels, Mapping) or "original" not in channels:
        raise ValueError("Original channel is mandatory")
    if set(channels) - {"original", "aspect_1", "aspect_2", "aspect_3", "aspect_4"}:
        raise ValueError("Only original plus at most four aspects allowed")
    memberships = {}
    for channel, ids in channels.items():
        if not isinstance(ids, (list, tuple)) or any(not isinstance(cid, str) for cid in ids):
            raise ValueError("Channel membership requires exact source IDs")
        if set(ids) - set(indexed):
            raise ValueError("Unknown/unadmitted channel source ID")
        memberships[channel] = set(ids)
    ranks = {cid: rank for rank, cid in enumerate(global_ranked_ids, 1)}
    selected = list(global_ranked_ids[:min(6, top_k)]) if enabled else list(global_ranked_ids[:top_k])
    provenance = {cid: {"selection": "protected_global_prefix" if enabled else "global_top_k"} for cid in selected}
    if enabled:
        for channel in sorted(k for k in memberships if k != "original"):
            allocated = 0
            for cid in global_ranked_ids:
                if len(selected) >= top_k or allocated >= 2:
                    break
                if cid not in memberships[channel] or cid in provenance:
                    continue
                selected.append(cid)
                provenance[cid] = {"selection": "aspect_reserved", "reserved_channel": channel}
                allocated += 1
        for cid in global_ranked_ids:
            if len(selected) >= top_k:
                break
            if cid not in provenance:
                selected.append(cid)
                provenance[cid] = {"selection": "global_fill"}
    result = []
    for cid in selected:
        row = copy.deepcopy(indexed[cid])
        row["evidence_reservation_provenance"] = {
            "version": VERSION, "reservation_enabled": enabled, "global_rank": ranks[cid],
            **provenance[cid], "admitted_before_reservation": True,
            "semantic_relevance_established": False, "claim_support_established": False,
        }
        result.append(row)
    return result
