"""Label-free exact max-window cosine parent retrieval, never source admission."""
from __future__ import annotations

from dataclasses import dataclass
import numpy as np

GOLD_FIELDS = {"expected_answer", "expected_citations", "relevant_chunk_ids", "required_facts",
               "expected_supported", "expected_complete", "labels", "forbidden_claims"}


@dataclass(frozen=True)
class ParentWindowIndex:
    parent_ids: tuple[str, ...]
    window_parent_ids: tuple[str, ...]
    window_ordinals: tuple[int, ...]
    vector_count: int
    dimension: int


def validate_parent_windows(vectors: np.ndarray, window_rows: list[dict],
                            parent_ids: list[str], dimension: int = 768) -> ParentWindowIndex:
    """Validate once per frozen cache; every source parent needs 1..64 windows."""
    if (not parent_ids or len(set(parent_ids)) != len(parent_ids)
            or any(not isinstance(cid, str) or not cid for cid in parent_ids)):
        raise ValueError("invalid_parent_inventory")
    if vectors.dtype != np.float32 or vectors.shape != (len(window_rows), dimension) or not np.isfinite(vectors).all():
        raise ValueError("nonfinite_or_wrong_window_matrix")
    if not np.allclose(np.linalg.norm(vectors, axis=1), 1., rtol=0, atol=1e-3):
        raise ValueError("nonunit_window_vectors")
    parents = set(parent_ids)
    ordinals = {cid: [] for cid in parent_ids}
    for index, row in enumerate(window_rows):
        if GOLD_FIELDS.intersection(row):
            raise ValueError("Gold_fields_not_retrieval_inputs")
        if type(row.get("window_index")) is not int or row["window_index"] != index:
            raise ValueError("window_index_order_drift")
        if row.get("chunk_id") not in parents:
            raise ValueError("unknown_window_parent")
        ordinal = row.get("window_ordinal")
        if type(ordinal) is not int or ordinal < 0:
            raise ValueError("invalid_window_ordinal")
        ordinals[row["chunk_id"]].append(ordinal)
    if any(not values or len(values) > 64 or values != list(range(len(values))) for values in ordinals.values()):
        raise ValueError("missing_duplicate_or_overbudget_parent_windows")
    return ParentWindowIndex(tuple(parent_ids), tuple(r["chunk_id"] for r in window_rows),
                             tuple(r["window_ordinal"] for r in window_rows), len(window_rows), dimension)


def rank_parent_windows(vectors: np.ndarray, query: np.ndarray, index: ParentWindowIndex,
                         k: int = 50) -> list[dict]:
    """Original query only; max normalized cosine, exact parent ID ties.

    Within a parent, equal scores choose the lowest original window index.
    No labels, source lookup, date rewrite, text synthesis, semantic accuracy claim.
    """
    if type(k) is not int or not 1 <= k <= 50:
        raise ValueError("parent_top_k_out_of_budget")
    if vectors.shape != (index.vector_count, index.dimension) or vectors.dtype != np.float32:
        raise ValueError("matrix_index_mismatch")
    if query.dtype != np.float32 or query.shape != (index.dimension,) or not np.isfinite(query).all():
        raise ValueError("invalid_query_vector")
    if abs(float(np.linalg.norm(query)) - 1.) > 1e-3:
        raise ValueError("nonunit_query_vector")
    scores = vectors @ query
    if not np.isfinite(scores).all():
        raise ValueError("nonfinite_window_scores")
    winners = {}
    for window_index, parent in enumerate(index.window_parent_ids):
        score = float(scores[window_index])
        old = winners.get(parent)
        if old is None or score > old["score"]:
            winners[parent] = {"chunk_id": parent, "score": score, "winning_window_index": window_index,
                               "window_ordinal": index.window_ordinals[window_index]}
    ordered = sorted(winners.values(), key=lambda row: (-row["score"], row["chunk_id"], row["winning_window_index"]))[:k]
    return ordered
