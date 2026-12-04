import copy

import pytest

from tools.eval.preflight_body_window_union import (
    text_sha, union_upper_bound, verify_query_row, verify_window_sources,
)


def source_fixture():
    body = " abc def "
    corpus = [{"chunk_id": "doc::dieu_1::0001", "text": body}]
    windows = []
    for i, (start, end) in enumerate([(1, 5), (5, 8)]):
        windows.append({"window_index": i, "chunk_id": corpus[0]["chunk_id"],
                        "window_ordinal": i, "start": start, "end": end,
                        "body_sha256": text_sha(body), "window_sha256": text_sha(body[start:end]),
                        "input_sha256": text_sha("passage: " + body[start:end]),
                        "body_token_count": 2, "formatted_token_count": 4})
    parents = [{"chunk_id": corpus[0]["chunk_id"], "body_sha256": text_sha(body),
                "window_indices": [0, 1], "nonwhite_character_coverage": 1.0}]
    return corpus, {"window_rows": windows, "parent_rows": parents}, {
        "version": "body-window-parent-index-v1", "parents": copy.deepcopy(parents)}


def test_exact_slices_nonwhite_coverage_and_hashes():
    corpus, pre, index = source_fixture()
    verify_window_sources(pre, corpus, index)


@pytest.mark.parametrize("change", ["body", "slice", "input", "span", "tokens", "parent", "inventory"])
def test_source_tampering_rejected(change):
    corpus, pre, index = source_fixture()
    if change == "body": corpus[0]["text"] += "X"
    elif change == "slice": pre["window_rows"][0]["window_sha256"] = "x"
    elif change == "input": pre["window_rows"][0]["input_sha256"] = "x"
    elif change == "span": pre["window_rows"][0]["start"] = True
    elif change == "tokens": pre["window_rows"][0]["body_token_count"] = 385
    elif change == "parent": index["parents"][0]["window_indices"] = [1, 0]
    else: corpus.append(copy.deepcopy(corpus[0]))
    with pytest.raises(ValueError): verify_window_sources(pre, corpus, index)


def test_coverage_gap_rejected_even_with_correct_slice_hash():
    corpus, pre, index = source_fixture()
    window = pre["window_rows"][0]
    window["start"] = 2
    piece = corpus[0]["text"][2:5]
    window["window_sha256"] = text_sha(piece)
    window["input_sha256"] = text_sha("passage: " + piece)
    with pytest.raises(ValueError, match="uncovered"):
        verify_window_sources(pre, corpus, index)


def test_canonical_union_macro_denominator_refusals_excluded():
    a, b = "doc::dieu_1::0001", "doc::dieu_2::0001"
    cases = [{"id": "a", "answerable": True, "relevant_chunk_ids": [a, b]},
             {"id": "b", "answerable": True, "relevant_chunk_ids": [a]},
             {"id": "r", "answerable": False, "relevant_chunk_ids": []}]
    ranks = [{"id": "a", "full_lexical_ids": [a, a], "window_dense_top50": []},
             {"id": "b", "full_lexical_ids": [], "window_dense_top50": [{"chunk_id": "doc::dieu_1::0999"}]},
             {"id": "r", "full_lexical_ids": [], "window_dense_top50": []}]
    result = union_upper_bound(cases, ranks)
    assert result["answerable_denominator"] == 2
    assert result["canonical_recall_upper_bound"] == .75
    assert not result["passes_necessary_union_gate"]
    assert result["not_sufficient_for_retrieval_acceptance"]
    with pytest.raises(ValueError): union_upper_bound(cases, ranks[:-1])
    with pytest.raises(ValueError): union_upper_bound(cases, ranks + [ranks[0]])


def query_fixture():
    case = {"id": "q", "question": "original", "as_of_date": "2026-06-24"}
    row = {**case, "question_sha256": text_sha("original"), "input_sha256": text_sha("query: original")}
    prior = {**case, "retrieval": {"query_date": case["as_of_date"]}}
    return case, row, prior


def test_query_exact_text_date_hash_and_identity():
    verify_query_row(*query_fixture())


@pytest.mark.parametrize("field", ["question", "question_sha256", "input_sha256", "id", "as_of_date", "prior_date"])
def test_query_drift_rejected(field):
    case, row, prior = query_fixture()
    if field == "prior_date": prior["retrieval"]["query_date"] = "2025-01-01"
    else: row[field] = "changed"
    with pytest.raises(ValueError, match="query"):
        verify_query_row(case, row, prior)
