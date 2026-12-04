import hashlib
import json

import numpy as np
import pytest

from tools.eval.dense_retrieval_benchmark import (CORPUS_SHA, E5_WEIGHTS_SHA, dense_top_ids,
    formatted_passage, validate_matrix, verify_cache)
from tools.eval.run_dense_benchmark_daytona import CACHE_NAMES, REMOTE, command, input_files


def test_exact_cosine_and_stable_tie_id():
    matrix = np.array([[1, 0], [1, 0], [0, 1], [-1, 0]], dtype=np.float32)
    found, scores = dense_top_ids(matrix, np.array([1, 0], dtype=np.float32), ["z", "a", "b", "c"])
    assert found == ["a", "z", "b", "c"]
    assert scores == [1, 1, 0, -1]


@pytest.mark.parametrize("mutation", ["nan", "shape", "dtype", "norm"])
def test_matrix_rejects_bad_numeric_inputs(mutation):
    matrix = np.array([[1, 0]], dtype=np.float32)
    if mutation == "nan":
        matrix[0, 0] = np.nan
    elif mutation == "shape":
        matrix = matrix[:, :1]
    elif mutation == "dtype":
        matrix = matrix.astype(np.float64)
    else:
        matrix[0, 0] = 2
    with pytest.raises(ValueError):
        validate_matrix(matrix, 1, 2)


def test_public_vector_tolerance_matches_builder():
    validate_matrix(np.array([[1.0005, 0]], dtype=np.float32), 1, 2)
    with pytest.raises(ValueError):
        validate_matrix(np.array([[1.002, 0]], dtype=np.float32), 1, 2)


def test_duplicate_ids_dimension_nonfinite_and_budget_rejected():
    matrix = np.eye(2, dtype=np.float32)
    with pytest.raises(ValueError, match="duplicate"):
        dense_top_ids(matrix, matrix[0], ["same", "same"])
    with pytest.raises(ValueError, match="dimension"):
        dense_top_ids(matrix, np.array([1]), ["a", "b"])
    with pytest.raises(ValueError, match="nonfinite"):
        dense_top_ids(matrix, np.array([np.nan, 0]), ["a", "b"])
    with pytest.raises(ValueError, match="budget"):
        dense_top_ids(matrix, matrix[0], ["a", "b"], 51)


def test_pure_formatter_matches_frozen_gp_formatter():
    from traffic_eval.retrieval.embedding_vector_ablation import format_e5_passage_text
    rows = [{"doc_id": "D", "text": "Đường bộ và điểm đ"},
            {"doc_id": "D", "official_symbol": "symbol", "title": "Luật", "doc_role": "law",
             "topics": ["speed"], "heading_chain": ["Điều 1"], "article_path": {"article": "Điều 1", "point": "đ"},
             "enriched_text": "Nội dung đầy đủ", "text": "Nội dung gốc"}]
    assert all(formatted_passage(row) == format_e5_passage_text(row) for row in rows)


def cache_fixture(path):
    path.mkdir()
    corpus = [{"chunk_id": "D::dieu_1::001", "doc_id": "D", "text": "source body"}]
    cases = [{"id": "input", "question": "hỏi về giao thông", "as_of_date": "2026-06-24"}]
    h = lambda s: hashlib.sha256(s.encode()).hexdigest()
    pre = {"dimension": 768, "max_seq_length": 512, "model_pins": {"weights": E5_WEIGHTS_SHA},
           "input_pins": {"source": CORPUS_SHA}, "model_revision": "d128750597153bb5987e10b1c3493a34e5a4502a",
           "old_vector_reuse": False, "labels_used_for_encoding": False,
           "passage_rows": [{"chunk_id": corpus[0]["chunk_id"], "body_sha256": h(corpus[0]["text"]),
                             "passage_sha256": h(formatted_passage(corpus[0]))}],
           "query_rows": [{**cases[0], "question_sha256": h(cases[0]["question"]),
                           "input_sha256": h("query: " + cases[0]["question"])}]}
    def freeze_pre():
        (path / "preencode-manifest.json").write_text(json.dumps(pre), encoding="utf-8")
        build = {"preencode_manifest_sha256": hashlib.sha256((path / "preencode-manifest.json").read_bytes()).hexdigest(),
                 "output_pins": {name: hashlib.sha256((path / name).read_bytes()).hexdigest()
                                 for name in ("passage-vectors.npy", "query-vectors.npy")}}
        (path / "build-manifest.json").write_text(json.dumps(build))
    values = np.zeros((1, 768), dtype=np.float32)
    values[0, 0] = 1
    for filename in ("passage-vectors.npy", "query-vectors.npy"):
        np.save(path / filename, values, allow_pickle=False)
    freeze_pre()
    return corpus, cases, pre, freeze_pre


def test_full_cache_numeric_and_exact_source_format_verification(tmp_path):
    path = tmp_path / "cache"
    corpus, cases, _, _ = cache_fixture(path)
    passage, query, pins = verify_cache(path, corpus, cases)
    assert passage.shape == query.shape == (1, 768)
    assert len(pins) == 4


@pytest.mark.parametrize("mutation", ["body", "passage_input", "query_input", "expected_label", "oldcache", "model", "order", "date"])
def test_cache_input_and_label_drift_rejected(tmp_path, mutation):
    path = tmp_path / "cache"
    corpus, cases, pre, freeze_pre = cache_fixture(path)
    if mutation == "body":
        pre["passage_rows"][0]["body_sha256"] = "wrong"
    elif mutation == "passage_input":
        pre["passage_rows"][0]["passage_sha256"] = "wrong"
    elif mutation == "query_input":
        pre["query_rows"][0]["input_sha256"] = "wrong"
    elif mutation == "expected_label":
        pre["query_rows"][0]["expected_answer"] = "Gold leak"
    elif mutation == "oldcache":
        pre["old_vector_reuse"] = True
    elif mutation == "model":
        pre["model_pins"] = {"weights": "wrong"}
    elif mutation == "order":
        pre["passage_rows"][0]["chunk_id"] = "unknown"
    else:
        pre["query_rows"][0]["as_of_date"] = "2030-01-01"
    freeze_pre()
    with pytest.raises(ValueError):
        verify_cache(path, corpus, cases)


def test_output_vector_and_prefreeze_hash_drift_rejected(tmp_path):
    path = tmp_path / "cache"
    corpus, cases, _, _ = cache_fixture(path)
    (path / "query-vectors.npy").write_bytes(b"wrong")
    with pytest.raises(ValueError, match="output_drift"):
        verify_cache(path, corpus, cases)
    (path / "preencode-manifest.json").write_text("{}")
    with pytest.raises(ValueError, match="manifest_drift"):
        verify_cache(path, corpus, cases)


def test_runner_upload_allowlist_has_vectors_but_no_e5_weights_or_auth():
    files = input_files()
    assert len(files) == 10
    assert all("cache-v1/" + name in files for name in CACHE_NAMES)
    assert not any(str(p).endswith((".safetensors", ".pem", ".env")) for p in files.values())
    assert "encoding" not in command()
    assert REMOTE in command() and "/app/current" in command()
    with pytest.raises(ValueError, match="unsafe"):
        command("/home/daytona/traffic-rag/app/current")


def test_sdk_transport_failure_is_sanitized(monkeypatch, capsys):
    from tools.eval import run_dense_benchmark_daytona as runner
    def bad_sdk():
        raise RuntimeError("SDK private header bearer-token-secret-12345")
    monkeypatch.setattr(runner, "main", bad_sdk)
    assert runner.cli() == 1
    captured = capsys.readouterr()
    assert "bearer-token-secret" not in captured.out + captured.err
    assert json.loads(captured.out) == {"complete": False, "error": "dense_benchmark_transport_or_pin_failed"}
