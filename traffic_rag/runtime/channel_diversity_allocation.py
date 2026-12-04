"""Prospective G/H two-channel offline allocation; no serving or Gold routing."""
from collections.abc import Sequence
import copy

VERSION = "channel-diversity-allocation-v1"
GOLD_FIELDS = {"relevant_chunk_ids", "expected_answer", "expected_citations", "required_facts",
               "expected_supported", "expected_complete", "forbidden_claims", "labels"}


def _validate(lexical: Sequence[dict], dense: Sequence[dict]):
    sources, ranks = {}, {"original": {}, "dense": {}}
    for name, rows in (("original", lexical), ("dense", dense)):
        if not isinstance(rows, (list, tuple)) or len(rows) > 50:
            raise ValueError("Channel must be original ranked full records, max50")
        for rank, row in enumerate(rows, 1):
            if (not isinstance(row, dict) or not isinstance(row.get("chunk_id"), str) or not row["chunk_id"]
                    or not isinstance(row.get("text"), str)):
                raise ValueError("Full source identity/body required")
            if GOLD_FIELDS.intersection(row):
                raise ValueError("Gold labels are not routing inputs")
            cid = row["chunk_id"]
            if cid in sources and sources[cid] != row:
                raise ValueError("Conflicting source body/metadata for exact identity")
            sources[cid] = row
            ranks[name].setdefault(cid, rank)
    return sources, ranks


def _decorate(row: dict, proof: dict) -> dict:
    copied = copy.deepcopy(row)
    copied["allocation_provenance"] = {"version": VERSION, **proof,
        "semantic_relevance_established": False, "current_legal_validity_established": False,
        "no_structural_expansion": True}
    return copied


def balanced_rrf(lexical: Sequence[dict], dense: Sequence[dict]) -> list[dict]:
    """G: equal1:1 RRF60, cap50, stable original rank/channel rank/exact ID ties."""
    sources, ranks = _validate(lexical, dense)
    scores = {cid: sum(1 / (60 + ranks[channel][cid]) for channel in ranks if cid in ranks[channel])
              for cid in sources}
    def tie(cid):
        first = (0, ranks["original"][cid]) if cid in ranks["original"] else (1, ranks["dense"][cid])
        return -scores[cid], ranks["original"].get(cid, float("inf")), first, cid
    result = []
    for cid in sorted(sources, key=tie)[:50]:
        proof = {"policy": "balanced_rrf", "rrf_k": 60, "rrf_score": scores[cid],
            "channels": [{"channel": name, "raw_rank": ranks[name][cid], "weight": 1}
                         for name in ("original", "dense") if cid in ranks[name]],
            "dense_only": cid not in ranks["original"]}
        result.append(_decorate(sources[cid], proof))
    return result


def reserve_dense_only(lexical: Sequence[dict], dense: Sequence[dict]) -> list[dict]:
    """H: first40 unique lexical, first10 dense-only absent FULL lexical, lexical fill.

    No extra dense fill; short channels yield a short pool. First occurrence raw
    ranks are preserved in provenance, and every output is from these two channels.
    """
    sources, ranks = _validate(lexical, dense)
    original_ids, dense_ids = list(ranks["original"]), list(ranks["dense"])
    selected = [(cid, "lexical_prefix") for cid in original_ids[:40]]
    novel = [cid for cid in dense_ids if cid not in ranks["original"]][:10]
    selected += [(cid, "dense_only_reserved") for cid in novel]
    used = {cid for cid, _ in selected}
    for cid in original_ids:
        if len(selected) >= 50:
            break
        if cid not in used:
            selected.append((cid, "lexical_fill"))
            used.add(cid)
    return [_decorate(sources[cid], {"policy": "reserve_dense_only", "selection": selection,
        "dense_only": cid not in ranks["original"],
        "channels": [{"channel": name, "raw_rank": ranks[name][cid]} for name in ("original", "dense") if cid in ranks[name]]})
        for cid, selection in selected]
