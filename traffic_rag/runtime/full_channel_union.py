"""Label-free union INVENTORY; no relevance score, final selection or date rules.

Keep first unique lexical IDs in raw channel order, then dense-only IDs in raw
dense order. At most50 records/channel,100 distinct exact IDs; no aliases.
"""
from __future__ import annotations

import copy
import hashlib
import json

VERSION = "full-channel-union-inventory-v1"
GOLD_FIELDS = frozenset({"relevant_chunk_ids", "expected_answer", "expected_citations",
    "required_facts", "expected_supported", "expected_complete", "forbidden_claims", "labels"})


def _reject_labels(value) -> None:
    if isinstance(value, dict):
        if GOLD_FIELDS.intersection(value):
            raise ValueError("Gold_fields_not_inventory_inputs")
        for nested in value.values(): _reject_labels(nested)
    elif isinstance(value, (list, tuple)):
        for nested in value: _reject_labels(nested)


def source_record_hash(row: dict) -> str:
    """Hash original JSON source record including all metadata, before annotation."""
    try:
        encoded = json.dumps(row, ensure_ascii=False, sort_keys=True, separators=(",", ":"),
                             allow_nan=False).encode("utf-8")
    except (TypeError, ValueError) as exc:
        raise ValueError("source_record_must_be_finite_JSON") from exc
    return hashlib.sha256(encoded).hexdigest()


def build_full_channel_union(lexical: list[dict], dense: list[dict]) -> list[dict]:
    """Return full records with auditable exact membership, NEVER a Top20 ranking.

    Identical repeated IDs earn one inventory position; raw occurrence ranks are
    retained. Conflict means different original JSON bytes under canonical key
    ordering, including numeric types and all source metadata. Inputs unchanged.
    """
    records, hashes = {}, {}
    ranks = {"original": {}, "dense": {}}
    for channel, rows in (("original", lexical), ("dense", dense)):
        if not isinstance(rows, (list, tuple)) or len(rows) > 50:
            raise ValueError("channel_inventory_max50_full_records")
        for rank, row in enumerate(rows, 1):
            if (not isinstance(row, dict) or not isinstance(row.get("chunk_id"), str)
                    or not row["chunk_id"] or not isinstance(row.get("text"), str)):
                raise ValueError("full_source_identity_and_body_required")
            if "union_provenance" in row:
                raise ValueError("reserved_union_provenance_collision")
            _reject_labels(row)
            cid = row["chunk_id"]
            pin = source_record_hash(row)
            if cid in hashes and hashes[cid] != pin:
                raise ValueError("conflicting_exact_source_body_or_metadata")
            records.setdefault(cid, row)
            hashes[cid] = pin
            ranks[channel].setdefault(cid, []).append(rank)
    ids = list(ranks["original"]) + [cid for cid in ranks["dense"] if cid not in ranks["original"]]
    if len(ids) > 100: raise ValueError("union_inventory_max100")
    result = []
    for inventory_rank, cid in enumerate(ids, 1):
        record = copy.deepcopy(records[cid])
        record["union_provenance"] = {
            "version": VERSION, "policy": "lexical_full_then_dense_only_inventory",
            "inventory_position": inventory_rank, "inventory_position_is_relevance_rank": False,
            "channels": [{"channel": name, "raw_rank": ranks[name][cid][0],
                          "raw_occurrence_ranks": list(ranks[name][cid])}
                         for name in ("original", "dense") if cid in ranks[name]],
            "dense_only": cid not in ranks["original"],
            "source_body_sha256": hashlib.sha256(records[cid]["text"].encode("utf-8")).hexdigest(),
            "source_record_sha256": hashes[cid], "membership_only": True,
            "semantic_relevance_established": False, "current_legal_validity_established": False,
            "source_expansion_performed": False,
        }
        result.append(record)
    return result
