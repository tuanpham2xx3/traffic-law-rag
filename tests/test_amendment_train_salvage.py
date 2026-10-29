import json

import pytest

from tools.data.amendment_train_salvage import audit_salvage, run


def fixtures():
    split = [
        {"chunk_id": "train::dieu_1::1", "canonical_family": "train::dieu_1", "split": "train"},
        {"chunk_id": "n1", "canonical_family": "train::dieu_2", "split": "train"},
        {"chunk_id": "n2", "canonical_family": "train::dieu_3", "split": "train"},
        {"chunk_id": "val::dieu_1::1", "canonical_family": "val::dieu_1", "split": "validation"},
        {"chunk_id": "test::dieu_1::1", "canonical_family": "test::dieu_1", "split": "test"},
    ]
    positives = [{"id": "q1", "positive_chunk_id": "train::dieu_1::1"}]
    negatives = [
        {"query_id": "q1", "candidate_chunk_id": "n1", "verified_negative": True, "passage_sha256": "a"},
        {"query_id": "q1", "candidate_chunk_id": "n2", "verified_negative": True, "passage_sha256": "b"},
    ]
    validation = [{"id": "v1", "status": "human_approved", "relevant_chunk_ids": ["val::dieu_1::1"]}]
    test = [{"id": "t1", "status": "human_approved", "relevant_chunk_ids": ["test::dieu_1::1"]}]
    return positives, negatives, split, validation, test


def test_audit_lists_reusable_rows_and_eval_overlap_proof():
    result = audit_salvage(*fixtures())
    assert result["gate"] == "STOP_NOT_MET_DATASET_CONTRACT"
    assert result["minimal_reusable_query_ids"] == ["q1"]
    assert result["missing_negative_query_ids"] == []
    assert result["validation"]["train_family_overlap"] == []
    assert result["test"]["train_family_overlap"] == []
    assert result["train_admitted"] is False


def test_distinct_negative_content_is_required():
    positives, negatives, split, validation, test = fixtures()
    negatives[1]["passage_sha256"] = "a"
    result = audit_salvage(positives, negatives, split, validation, test)
    assert result["minimal_reusable_query_ids"] == []
    assert result["missing_negative_query_ids"] == ["q1"]


def test_old_eval_chunk_edition_still_proves_article_family_overlap():
    positives, negatives, split, validation, test = fixtures()
    validation[0]["relevant_chunk_ids"] = ["train::dieu_1::old-edition"]
    result = audit_salvage(positives, negatives, split, validation, test)
    assert result["validation"]["train_family_overlap"] == ["train::dieu_1"]
    assert result["validation"]["unresolved_relevant_chunk_ids"] == ["train::dieu_1::old-edition"]


def test_run_is_create_only_and_hashes_artifacts(tmp_path):
    positives, negatives, split, validation, test = fixtures()
    paths = {}
    for name, rows in (("frozen", positives), ("negatives", negatives)):
        path = tmp_path / f"{name}.jsonl"
        path.write_text("\n".join(json.dumps(row) for row in rows) + "\n", encoding="utf-8")
        paths[name] = path
    split_path = tmp_path / "split.json"
    split_path.write_text(json.dumps(split), encoding="utf-8")
    for name, rows in (("validation", validation), ("test", test)):
        path = tmp_path / f"{name}.yaml"
        path.write_text("cases:\n" + "\n".join(f"- {json.dumps(row)}" for row in rows), encoding="utf-8")
        paths[name] = path
    output = tmp_path / "out"
    run(paths["frozen"], paths["negatives"], split_path, paths["validation"], paths["test"], output)
    manifest = json.loads((output / "manifest.json").read_text(encoding="utf-8"))
    assert set(manifest["outputs"]) == {"audit.json", "REPORT.md"}
    with pytest.raises(FileExistsError):
        run(paths["frozen"], paths["negatives"], split_path, paths["validation"], paths["test"], output)
