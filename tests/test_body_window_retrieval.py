import copy

import numpy as np
import pytest

from tools.eval.body_window_retrieval import rank_parent_windows, validate_parent_windows


def fixture():
    vectors = np.array([[0, 1], [1, 0], [1, 0], [1, 0], [-1, 0]], dtype=np.float32)
    rows = [{"window_index": 0, "chunk_id": "z", "window_ordinal": 0},
            {"window_index": 1, "chunk_id": "z", "window_ordinal": 1},
            {"window_index": 2, "chunk_id": "a", "window_ordinal": 0},
            {"window_index": 3, "chunk_id": "a", "window_ordinal": 1},
            {"window_index": 4, "chunk_id": "b", "window_ordinal": 0}]
    return vectors, rows, ["z", "a", "b"]


def test_max_parent_and_exact_tie_and_winning_window_index():
    vectors, rows, parents = fixture()
    index = validate_parent_windows(vectors, rows, parents, 2)
    result = rank_parent_windows(vectors, np.array([1, 0], dtype=np.float32), index)
    assert result == [{"chunk_id": "a", "score": 1., "winning_window_index": 2, "window_ordinal": 0},
                      {"chunk_id": "z", "score": 1., "winning_window_index": 1, "window_ordinal": 1},
                      {"chunk_id": "b", "score": -1., "winning_window_index": 4, "window_ordinal": 0}]


@pytest.mark.parametrize("mutation", ["nan", "dtype", "shape", "norm", "unknown", "missing", "duplicate_parent",
                                       "ordinal", "index", "Gold"])
def test_bad_matrix_and_parent_mapping_fail_closed(mutation):
    vectors, rows, parents = fixture()
    if mutation == "nan":
        vectors[0, 0] = np.nan
    elif mutation == "dtype":
        vectors = vectors.astype(np.float64)
    elif mutation == "shape":
        vectors = vectors[:1]
    elif mutation == "norm":
        vectors[0, 1] = 2
    elif mutation == "unknown":
        rows[0]["chunk_id"] = "unknown"
    elif mutation == "missing":
        parents.append("missing")
    elif mutation == "duplicate_parent":
        parents.append("a")
    elif mutation == "ordinal":
        rows[1]["window_ordinal"] = 0
    elif mutation == "index":
        rows[0]["window_index"] = 2
    else:
        rows[0]["expected_answer"] = "Gold leak"
    with pytest.raises(ValueError):
        validate_parent_windows(vectors, rows, parents, 2)


def test_window_cap_cannot_discard_tail():
    vectors = np.array([[1, 0]] * 65, dtype=np.float32)
    rows = [{"window_index": i, "chunk_id": "a", "window_ordinal": i} for i in range(65)]
    with pytest.raises(ValueError, match="overbudget"):
        validate_parent_windows(vectors, rows, ["a"], 2)


@pytest.mark.parametrize("query", [np.array([np.nan, 0], dtype=np.float32), np.array([2, 0], dtype=np.float32),
                                  np.array([1, 0], dtype=np.float64), np.array([1], dtype=np.float32)])
def test_bad_query_rejected(query):
    vectors, rows, parents = fixture()
    index = validate_parent_windows(vectors, rows, parents, 2)
    with pytest.raises(ValueError):
        rank_parent_windows(vectors, query, index)


def test_exact_top_k_and_sources_unchanged():
    vectors, rows, parents = fixture()
    original_vectors, original_rows = vectors.copy(), copy.deepcopy(rows)
    index = validate_parent_windows(vectors, rows, parents, 2)
    assert len(rank_parent_windows(vectors, np.array([1, 0], dtype=np.float32), index, 1)) == 1
    assert rows == original_rows and np.array_equal(vectors, original_vectors)
    with pytest.raises(ValueError):
        rank_parent_windows(vectors, np.array([1, 0], dtype=np.float32), index, 51)
