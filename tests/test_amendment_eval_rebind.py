import json
from pathlib import Path

import pytest

from tools.data.amendment_eval_rebind import audit_eval_rebind, rebind_relevant_ids, run_eval_rebind


def fixtures():
    chunks = [
        {"chunk_id": "VAL::dieu_1::khoan_1::0001", "doc_id": "VAL",
         "text": "Người lái xe phải thực hiện quy tắc A.", "enriched_text": "Điều 1\nNgười lái xe phải thực hiện quy tắc A."},
        {"chunk_id": "TRAIN::dieu_1::0001", "doc_id": "TRAIN", "text": "Nội dung train", "enriched_text": "Nội dung train"},
    ]
    split = [
        {"chunk_id": "VAL::dieu_1::khoan_1::0001", "canonical_family": "VAL::dieu_1", "split": "validation"},
        {"chunk_id": "TRAIN::dieu_1::0001", "canonical_family": "TRAIN::dieu_1", "split": "train"},
    ]
    cases = [{
        "id": "v1", "split": "validation", "status": "human_approved",
        "question": "Phải làm gì?", "expected_doc_ids": ["VAL"],
        "required_facts": [{"text": "Phải thực hiện quy tắc A.",
                            "quote": "Người lái xe phải thực hiện quy tắc A.",
                            "supported_by": ["VAL::dieu_1::khoan_1::0001"]}],
        "relevant_chunk_ids": ["VAL::dieu_1::khoan_1::0001"],
        "reranker_candidates": [
            {"chunk_id": "VAL::dieu_1::khoan_1::0001", "label": "positive",
             "supported_fact_indexes": [0], "verified": True},
            {"chunk_id": "N1", "label": "negative", "supported_fact_indexes": [], "verified": True,
             "passage": "khác 1", "reason": "supports zero facts"},
            {"chunk_id": "N2", "label": "negative", "supported_fact_indexes": [], "verified": True,
             "passage": "khác 2", "reason": "supports zero facts"},
        ],
    }]
    return cases, chunks, split


def test_complete_explicit_case_rebinds_to_non_train_family():
    cases, chunks, split = fixtures()
    result = audit_eval_rebind(cases, chunks, split, expected_split="validation")
    assert result["gate"] == "PASS_EVAL_REBIND"
    assert result["resolved_case_ids"] == ["v1"]
    assert result["rows"][0]["positive_chunk_ids"] == ["VAL::dieu_1::khoan_1::0001"]
    assert result["rows"][0]["canonical_families"] == ["VAL::dieu_1"]


def test_source_document_absent_from_target_edition_is_exact_blocker():
    cases, chunks, split = fixtures()
    cases[0]["expected_doc_ids"] = ["MISSING"]
    cases[0]["relevant_chunk_ids"] = ["MISSING::dieu_1::0001"]
    cases[0]["required_facts"][0]["supported_by"] = ["MISSING::dieu_1::0001"]
    result = audit_eval_rebind(cases, chunks, split, expected_split="validation")
    assert result["gate"] == "STOP_NOT_MET_EVAL_REBIND"
    assert result["unresolved"][0]["reasons"] == ["expected_document_absent_from_target_edition", "relevant_chunks_absent_from_target_edition"]


def test_train_family_is_never_used_for_validation():
    cases, chunks, split = fixtures()
    cases[0]["expected_doc_ids"] = ["TRAIN"]
    cases[0]["relevant_chunk_ids"] = ["TRAIN::dieu_1::0001"]
    cases[0]["required_facts"][0].update(
        quote="Nội dung train", supported_by=["TRAIN::dieu_1::0001"])
    cases[0]["reranker_candidates"][0]["chunk_id"] = "TRAIN::dieu_1::0001"
    result = audit_eval_rebind(cases, chunks, split, expected_split="validation")
    assert "candidate_family_is_train" in result["unresolved"][0]["reasons"]


def test_missing_exact_quote_and_negatives_are_not_invented():
    cases, chunks, split = fixtures()
    del cases[0]["required_facts"][0]["quote"]
    cases[0].pop("reranker_candidates")
    result = audit_eval_rebind(cases, chunks, split, expected_split="validation")
    assert result["resolved"] == 0
    assert result["unresolved"][0]["reasons"] == ["reranker_candidates_missing", "required_fact_exact_quote_missing"]


def test_partial_and_unlabeled_are_preserved_not_coerced():
    cases, chunks, split = fixtures()
    cases[0]["reranker_candidates"].extend([
        {"chunk_id": "P", "label": "partial", "supported_fact_indexes": [0], "verified": True, "passage": "một phần"},
        {"chunk_id": "U", "label": "unlabeled", "supported_fact_indexes": [], "verified": False, "passage": "chưa rõ"},
    ])
    result = audit_eval_rebind(cases, chunks, split, expected_split="validation")
    assert result["rows"][0]["label_counts"] == {"positive": 1, "partial": 1, "negative": 2, "unlabeled": 1}


def test_run_is_create_only(tmp_path):
    cases, chunks, split = fixtures()
    paths = {}
    for name, data, jsonl in (("cases", {"cases": cases}, False), ("chunks", chunks, True), ("split", split, False)):
        path = tmp_path / (name + (".jsonl" if jsonl else ".json"))
        if jsonl:
            path.write_text("".join(json.dumps(x) + "\n" for x in data), encoding="utf-8")
        else:
            path.write_text(json.dumps(data), encoding="utf-8")
        paths[name] = path
    output = tmp_path / "out"
    run_eval_rebind(paths["cases"], paths["chunks"], paths["split"], output, "validation")
    assert (output / "unresolved.json").is_file()
    with pytest.raises(FileExistsError):
        run_eval_rebind(paths["cases"], paths["chunks"], paths["split"], output, "validation")


def test_stale_id_rebind_uses_explicit_current_citation_with_same_legal_locator():
    chunks = [{"chunk_id": "LAW::dieu_9::khoan_2::0069", "doc_id": "LAW"}]
    case = {
        "relevant_chunk_ids": ["LAW-P1::dieu_9::khoan_2::0068"],
        "expected_citations": ["LAW::dieu_9::khoan_2::0069"],
    }
    result = rebind_relevant_ids(case, chunks, doc_aliases={"LAW-P1": "LAW"})
    assert result["mapping"] == {"LAW-P1::dieu_9::khoan_2::0068": "LAW::dieu_9::khoan_2::0069"}
    assert result["unresolved_ids"] == []


def test_ambiguous_locator_is_not_guessed_without_explicit_current_citation():
    chunks = [
        {"chunk_id": "ND::dieu_6::khoan_6::diem_c::0105", "doc_id": "ND"},
        {"chunk_id": "ND::dieu_6::khoan_6::diem_c::0109", "doc_id": "ND"},
    ]
    case = {"relevant_chunk_ids": ["ND::dieu_6::khoan_6::diem_c::0123"]}
    result = rebind_relevant_ids(case, chunks)
    assert result["mapping"] == {}
    assert result["unresolved_ids"] == ["ND::dieu_6::khoan_6::diem_c::0123"]


def test_unique_same_legal_locator_can_rebind_without_current_citation():
    chunks = [{"chunk_id": "LAW::dieu_88::khoan_1::0618", "doc_id": "LAW"}]
    case = {"relevant_chunk_ids": ["LAW-P2::dieu_88::khoan_1::0618"]}
    result = rebind_relevant_ids(case, chunks, doc_aliases={"LAW-P2": "LAW"})
    assert result["mapping"] == {"LAW-P2::dieu_88::khoan_1::0618": "LAW::dieu_88::khoan_1::0618"}
