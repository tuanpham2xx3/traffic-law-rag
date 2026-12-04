"""Offline weighted-RRF and structural allocation, not semantic evidence admission.

Original query weight=2, up to four aspect channels weight=1, RRF k=60.
B reserves at most ten final pool slots for direct-seed structural neighbours.
Dates/status/source bytes are never rewritten. No Gold, provider or serving API.
"""
from __future__ import annotations

from collections.abc import Mapping, Sequence
import copy
import json
import re

VERSION = "offline-aspect-allocation-v1"
GOLD_FIELDS = {"relevant_chunk_ids", "expected_answer", "expected_citations", "required_facts",
               "expected_supported", "expected_complete", "forbidden_claims", "labels"}


def _record(row: dict) -> dict:
    if not isinstance(row, dict) or not isinstance(row.get("chunk_id"), str) or not isinstance(row.get("text"), str):
        raise ValueError("Full source chunk_id/text record required")
    if GOLD_FIELDS.intersection(row):
        raise ValueError("Gold/evaluation labels are not allocation inputs")
    return row


def _source(row: dict) -> dict:
    return {k: v for k, v in row.items() if k != "allocation_provenance"}


def fuse_channels(channels: Mapping[str, Sequence[dict]], candidate_k: int = 50) -> list[dict]:
    """Fuse original+aspect_1..aspect_4; duplicates earn once/channel at raw rank.

    Stable ties: original rank, ordered channel/rank, exact ID. Nothing matches
    legal-location aliases, and all original ranked input remains a search channel.
    """
    if isinstance(candidate_k, bool) or not isinstance(candidate_k, int) or not 1 <= candidate_k <= 50:
        raise ValueError("candidate_k must be between 1 and 50")
    if not isinstance(channels, Mapping) or "original" not in channels:
        raise ValueError("original channel is mandatory")
    if set(channels) - {"original", "aspect_1", "aspect_2", "aspect_3", "aspect_4"}:
        raise ValueError("Only original and up to four aspect channels are allowed")
    aggregate: dict[str, dict] = {}
    order = ["original", *sorted(k for k in channels if k != "original")]
    for channel_index, name in enumerate(order):
        rows = channels[name]
        if not isinstance(rows, (list, tuple)):
            raise ValueError("Each channel must contain ranked full chunk records")
        seen = set()
        weight = 2 if name == "original" else 1
        for rank, row in enumerate(rows, 1):
            _record(row)
            cid = row["chunk_id"]
            clean = _source(row)
            entry = aggregate.setdefault(cid, {"source": clean, "score": 0., "channels": [],
                                                "original_rank": float("inf"), "first": (channel_index, rank)})
            if entry["source"] != clean:
                raise ValueError("Conflicting bodies/metadata for same exact chunk ID")
            if cid in seen:
                continue
            seen.add(cid)
            entry["score"] += weight / (60 + rank)
            entry["channels"].append({"channel": name, "raw_rank": rank, "weight": weight})
            if name == "original":
                entry["original_rank"] = rank
    ordered = sorted(aggregate, key=lambda cid: (-aggregate[cid]["score"], aggregate[cid]["original_rank"],
                                                aggregate[cid]["first"], cid))[:candidate_k]
    result = []
    for cid in ordered:
        entry = aggregate[cid]
        row = copy.deepcopy(entry["source"])
        row["allocation_provenance"] = {"version": VERSION, "direct_retrieval": True,
            "channels": entry["channels"], "rrf_k": 60, "rrf_score": entry["score"],
            "semantic_relevance_established": False, "current_legal_validity_established": False}
        result.append(row)
    return result


def _location(row: dict) -> tuple[str, str, str | None, str | None] | None:
    parts = row["chunk_id"].split("::")
    if not row.get("doc_id") or parts[0] != row["doc_id"] or len(parts) < 3:
        return None
    atoms = parts[1:-1]
    if any(not x.startswith(("dieu_", "khoan_", "diem_")) for x in atoms):
        return None
    values = []
    for prefix, pattern in (("dieu_", r"\d+[a-z]?"), ("khoan_", r"\d+[a-z]?"), ("diem_", r"(?:[a-zđ]|dd)")):
        found = [x[len(prefix):].casefold() for x in atoms if x.startswith(prefix)]
        if len(found) > 1 or found and not re.fullmatch(pattern, found[0]):
            return None
        values.append(found[0] if found else None)
    article, clause, point = values
    if article is None or point is not None and clause is None:
        return None
    path = row.get("article_path")
    if not isinstance(path, dict):
        return None
    if path.get("article") != "Điều " + article or path.get("clause") != clause:
        return None
    path_point = path.get("point")
    # 'dd' is the serialized Vietnamese đ point; d and dd remain distinct.
    if ("dd" if path_point == "đ" else path_point) != ("dd" if point == "đ" else point):
        return None
    return parts[0], article, clause, point


def _signature(row: dict) -> str:
    keys = {"doc_id", "official_symbol", "source_md", "source_pdf", "effective_date",
            "effective_date_verified", "version_date", "expiry_date", "status_hint", "validity"}
    keys.update(k for k in row if "date" in k.casefold())
    return json.dumps({k: row.get(k) for k in keys},
        sort_keys=True, ensure_ascii=False)


def _relation(seed: dict, neighbour: dict) -> str | None:
    a, b = _location(seed), _location(neighbour)
    if a is None or b is None or a[:2] != b[:2] or _signature(seed) != _signature(neighbour):
        return None
    return _location_relation(a, b)


def _location_relation(a: tuple, b: tuple) -> str | None:
    if a[3] is not None:
        if b[2] == a[2] and b[3] is None:
            return "parent_clause"
        if b[2] == a[2] and b[3] is not None and b[3] != a[3]:
            return "sibling_point"
    elif a[2] is not None:
        if b[2] is None and b[3] is None:
            return "parent_article"
        if b[2] is not None and b[3] is None and b[2] != a[2]:
            return "sibling_clause"
    return None


def expand_neighbors(pool: Sequence[dict], corpus: Sequence[dict], limit: int = 10) -> list[dict]:
    """B: <=50 final, <=10 expansion, <=2/retained direct seed, one hop only.

    Up to `limit` slots are reserved if structural neighbours exist. Expansion
    seeds are conservatively restricted to the pre-reservation prefix (first
    50-limit direct records), even if fewer neighbours are eventually found. Retained
    direct seeds keep original order; added neighbours are round-robin by seed,
    parent before sibling, then exact chunk ID. Never expand expanded nodes or
    a dropped tail seed. Metadata signatures must match exactly, including dates.
    """
    if isinstance(limit, bool) or not isinstance(limit, int) or not 0 <= limit <= 10:
        raise ValueError("limit must be between 0 and 10")
    if len(pool) > 50:
        raise ValueError("Input pool exceeds 50")
    indexed = {}
    grouped = {}
    for row in corpus:
        _record(row)
        cid = row["chunk_id"]
        if cid in indexed:
            raise ValueError("Corpus duplicate exact identity")
        indexed[cid] = row
        location = _location(row)
        if location is not None:
            key = (*location[:2], _signature(row))
            grouped.setdefault(key, []).append((cid, location))
    seen = set()
    for row in pool:
        _record(row)
        cid = row["chunk_id"]
        if cid in seen or cid not in indexed or _source(row) != _source(indexed[cid]):
            raise ValueError("Pool must have unique source-attested corpus records")
        if row.get("allocation_provenance", {}).get("direct_retrieval") is False:
            raise ValueError("Expansion requires directly retrieved seeds")
        seen.add(cid)
    # Reserve bounded slots from the tail, never generating from that dropped tail.
    seed_count = min(len(pool), 50 - limit)
    seeds = list(pool[:seed_count])
    choices = []
    for seed in seeds:
        location = _location(seed)
        neighbours = grouped.get((*location[:2], _signature(seed)), []) if location is not None else []
        matches = [(kind, cid) for cid, neighbour_location in neighbours if cid not in seen
                   and (kind := _location_relation(location, neighbour_location)) is not None]
        choices.append(sorted(matches, key=lambda x: (not x[0].startswith("parent"), x[1])))
    expanded, used = [], set(seen)
    for _ in range(2):
        for i, seed in enumerate(seeds):
            available = next(((kind, cid) for kind, cid in choices[i] if cid not in used), None)
            if available is None or len(expanded) >= limit:
                continue
            kind, cid = available
            used.add(cid)
            row = copy.deepcopy(indexed[cid])
            row["allocation_provenance"] = {"version": VERSION, "direct_retrieval": False,
                "seed_id": seed["chunk_id"], "structural_relation": kind, "hop": 1,
                "semantic_relevance_established": False, "current_legal_validity_established": False}
            expanded.append(row)
    # If expansion used fewer slots, retain additional original tail records.
    retained = list(pool[:50 - len(expanded)])
    return [copy.deepcopy(row) for row in retained] + expanded
