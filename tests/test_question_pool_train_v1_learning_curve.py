import json

import pytest

from tools.eval.question_pool_train_v1_learning_curve import (
    LearningCurveGateError,
    accumulation_divisor,
    build_nested_query_slices,
    build_fixed_validation_cases,
    ranking_metrics,
    validate_eval_role,
    verify_learning_curve,
    make_per_query_result_rows,
    sha256_file,
    write_json,
)


def _train_rows(count=8):
    return [
        {"question_id": f"q{i}", "query": f"question {i}", "label": label, "passage": f"passage {label} {i}", "chunk_id": f"c{i}-{j}"}
        for i in range(count)
        for j, label in enumerate(("positive", "negative", "negative"))
    ]


def test_nested_slices_are_deterministic_and_keep_query_groups_intact():
    first = build_nested_query_slices(_train_rows(), fractions=(0.25, 0.5, 0.75, 1.0), seed="curve-v1")
    second = build_nested_query_slices(list(reversed(_train_rows())), fractions=(0.25, 0.5, 0.75, 1.0), seed="curve-v1")
    assert [len(first[k]["question_ids"]) for k in first] == [2, 4, 6, 8]
    assert all(set(first[a]["question_ids"]).issubset(first[b]["question_ids"]) for a, b in zip(first, list(first)[1:]))
    assert first == second
    assert all(len(value["rows"]) == len(value["question_ids"]) * 3 for value in first.values())


def test_nested_slices_reject_incomplete_or_ambiguous_query_groups():
    rows = _train_rows()
    rows.pop()
    with pytest.raises(LearningCurveGateError, match="query_group_pair_contract"):
        build_nested_query_slices(rows)
    rows = _train_rows()
    rows[0] = {**rows[0], "label": "partial"}
    with pytest.raises(LearningCurveGateError, match="train_label_invalid"):
        build_nested_query_slices(rows)


def test_validation_candidates_must_match_frozen_baseline_and_bind_to_corpus():
    validation = [{"case_id": "v1", "query": "q", "relevant_chunk_ids": ["c1"]}]
    baseline = [{"case_id": "v1", "query": "q", "relevant_chunk_ids": ["c1"], "candidate_pool_ids": ["c1", "c2"]}]
    chunks = {"c1": {"chunk_id": "c1", "text": "one"}, "c2": {"chunk_id": "c2", "text": "two"}}
    cases = build_fixed_validation_cases(validation, baseline, chunks, candidate_k=2)
    assert [row["chunk_id"] for row in cases[0]["candidates"]] == ["c1", "c2"]
    assert cases[0]["relevant_chunk_ids"] == ["c1"]
    with pytest.raises(LearningCurveGateError, match="frozen_candidate_missing"):
        build_fixed_validation_cases(validation, baseline, {"c1": chunks["c1"]}, candidate_k=2)
    with pytest.raises(LearningCurveGateError, match="frozen_validation_mismatch"):
        build_fixed_validation_cases(validation, [{**baseline[0], "query": "changed"}], chunks, candidate_k=2)


def test_ranking_metrics_are_per_query_and_use_deterministic_ties():
    rows = [
        {"case_id": "a", "relevant_chunk_ids": ["good"], "scores": [0.5, 0.5], "candidate_ids": ["bad", "good"]},
        {"case_id": "b", "relevant_chunk_ids": ["x"], "scores": [0.9, 0.1], "candidate_ids": ["x", "y"]},
    ]
    result = ranking_metrics(rows, k=1)
    assert result == {"hits": 1, "denominator": 2, "recall": 0.5, "mrr": 0.5, "ndcg": 0.5, "retrieval_misses": 1}


def test_test_role_is_never_allowed_for_learning_curve():
    assert validate_eval_role("validation") == "validation"
    with pytest.raises(LearningCurveGateError, match="test_set_must_remain_sealed"):
        validate_eval_role("test")


def test_accumulation_divisor_handles_partial_final_group():
    assert [accumulation_divisor(i, 5, 2) for i in range(1, 6)] == [2, 2, 2, 2, 1]
    assert [accumulation_divisor(i, 4, 2) for i in range(1, 5)] == [2, 2, 2, 2]


def test_report_verifier_reconciles_hashes_and_named_reject_gate(tmp_path):
    dataset = tmp_path / "dataset"
    baseline = tmp_path / "baseline"
    output = tmp_path / "report"
    dataset.mkdir()
    baseline.mkdir()
    inputs = {
        dataset / "train.jsonl": b"train\n",
        dataset / "validation.jsonl": b"validation\n",
        dataset / "validation-manifest.json": b"vmanifest\n",
        dataset / "manifest.json": b"dmanifest\n",
        baseline / "per-query.jsonl": b"baseline rows\n",
        baseline / "selection-contract.json": b"selection\n",
        tmp_path / "corpus.jsonl": b"corpus\n",
        tmp_path / "model.onnx": b"model\n",
        tmp_path / "tokenizer.json": b"tokenizer\n",
    }
    for path, content in inputs.items():
        path.write_bytes(content)
    validation_rows = [{"case_id": f"case-{i}"} for i in range(17)]
    (dataset / "validation.jsonl").write_text("".join(json.dumps(row) + "\n" for row in validation_rows), encoding="utf-8")
    config = {
        "schema": "question-pool-train-v1-learning-curve-config-v1",
        "train_sha256": sha256_file(dataset / "train.jsonl"),
        "validation_sha256": sha256_file(dataset / "validation.jsonl"),
        "validation_manifest_sha256": sha256_file(dataset / "validation-manifest.json"),
        "dataset_manifest_sha256": sha256_file(dataset / "manifest.json"),
        "baseline_per_query_sha256": sha256_file(baseline / "per-query.jsonl"),
        "baseline_selection_contract_sha256": sha256_file(baseline / "selection-contract.json"),
        "corpus_sha256": sha256_file(tmp_path / "corpus.jsonl"),
        "baseline_model_sha256": sha256_file(tmp_path / "model.onnx"),
        "baseline_tokenizer_sha256": sha256_file(tmp_path / "tokenizer.json"),
    }
    write_json(output / "config.json", config)
    write_json(output / "baseline.json", {})
    write_json(output / "baseline-pool-parity.json", {"all_match": True})
    write_json(output / "environment.json", {"python": "3.12"})
    slices = {key: {"complete": True, "train_query_count": count, "epochs": [{}, {}]} for key, count in {"025": 21, "050": 41, "075": 62, "100": 82}.items()}
    write_json(output / "learning-curve.json", {"slices": slices})
    decision = {"gate": "STOP_NOT_MET_VALIDATION_IMPROVEMENT", "candidate_checkpoints": [{"selection_gate": {"passes": False}}] * 8,
                "validation_case_count": 17, "sealed_test_gold_contents_opened": False, "provider_calls": 0}
    write_json(output / "decision.json", decision)
    candidate_ids = [f"c{i}" for i in range(20)]
    per_query_rows = [{"slice": slice_key, "epoch": epoch, "case_id": f"case-{case_index}",
                       "candidate_ids": candidate_ids, "scores": [float(i) for i in range(20)],
                       "relevant_chunk_ids": ["c19"], "candidate_first_relevant_rank": 1,
                       "baseline_first_relevant_rank": 1, "rank_delta_candidate_minus_baseline": 0,
                       "candidate_hit_at_10": True, "baseline_hit_at_10": True, "top10_ids": candidate_ids[-10:][::-1]}
                      for slice_key in ("025", "050", "075", "100") for epoch in (1, 2) for case_index in range(17)]
    (output / "per-query-results.jsonl").write_text("".join(json.dumps(row) + "\n" for row in per_query_rows), encoding="utf-8")
    output_names = ["config.json", "baseline.json", "baseline-pool-parity.json", "environment.json", "learning-curve.json", "decision.json", "per-query-results.jsonl"]
    manifest = {"schema": "question-pool-train-v1-learning-curve-manifest-v1",
                "outputs": {name: sha256_file(output / name) for name in output_names}}
    write_json(output / "manifest.json", manifest)
    result = verify_learning_curve(output_dir=output, dataset_dir=dataset, baseline_dir=baseline,
                                   corpus_path=tmp_path / "corpus.jsonl", baseline_model_path=tmp_path / "model.onnx")
    assert result["gate"] == "PASS_LEARNING_CURVE_VERIFY"
    (output / "decision.json").write_text("{}", encoding="utf-8")
    with pytest.raises(LearningCurveGateError, match="learning_curve_output_hash_mismatch:decision.json"):
        verify_learning_curve(output_dir=output, dataset_dir=dataset, baseline_dir=baseline,
                              corpus_path=tmp_path / "corpus.jsonl", baseline_model_path=tmp_path / "model.onnx")


def test_learning_curve_raw_query_rows_preserve_candidate_scores_and_rank_delta():
    raw = [{"case_id": "v1", "candidate_ids": ["a", "b"], "scores": [1.0, 0.0], "relevant_chunk_ids": ["b"]}]
    trained = [{"case_id": "v1", "first_relevant_rank": 2, "hit_at_10": True, "top10_ids": ["a", "b"]}]
    baseline = [{"case_id": "v1", "first_relevant_rank": 1, "hit_at_10": True, "top10_ids": ["b", "a"]}]
    rows = make_per_query_result_rows("025", 1, raw, trained, baseline)
    assert rows[0]["scores"] == [1.0, 0.0]
    assert rows[0]["candidate_ids"] == ["a", "b"]
    assert rows[0]["rank_delta_candidate_minus_baseline"] == 1
    assert rows[0]["candidate_retrieval_first_relevant_rank"] == 2
    assert rows[0]["baseline_hit_at_10"] is True
