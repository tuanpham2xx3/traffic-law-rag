import copy
import json

import numpy as np
import pytest

from tools.eval import body_window_retrieval_benchmark as worker
from tools.eval import run_body_window_benchmark_daytona as runner


def save(path, data):
    path.write_text(json.dumps(data), encoding="utf-8")


def fixture_cache(tmp_path, monkeypatch):
    cache = tmp_path / "cache"
    cache.mkdir()
    corpus = [{"chunk_id": "D::dieu_1::0001", "text": "source"}]
    case = {"id": "q", "question": "original", "as_of_date": "2026-06-24"}
    parent = {"chunk_id": corpus[0]["chunk_id"], "body_sha256": worker.text_hash("source"), "window_indices": [0]}
    row = {"chunk_id": parent["chunk_id"], "window_index": 0, "window_ordinal": 0, "start": 0, "end": 6,
           "body_sha256": parent["body_sha256"], "window_sha256": worker.text_hash("source"),
           "input_sha256": worker.text_hash("passage: source")}
    pre = {"window_rows": [row], "parent_rows": [parent], "query_rows": [{**case,
           "question_sha256": worker.text_hash("original"), "input_sha256": worker.text_hash("query: original")}]}
    save(cache / "preencode-manifest.json", pre)
    save(cache / "parent-index.json", {"version": "body-window-parent-index-v1", "parents": [parent]})
    matrix = np.zeros((1, 768), dtype=np.float32)
    matrix[0, 0] = 1
    for name in ("window-vectors.npy", "query-vectors.npy"): np.save(cache / name, matrix)
    monkeypatch.setattr(worker, "PRE_SHA", worker.digest(cache / "preencode-manifest.json"))
    monkeypatch.setattr(worker, "QUERY_SHA", worker.digest(cache / "query-vectors.npy"))
    build = {"preencode_manifest_sha256": worker.PRE_SHA, "parent_count": 1, "query_count": 1,
             "window_count": 1, "dimension": 768, "fresh_windows_all": True, "old_passage_vector_reuse": False,
             "query_vectors_byte_identical": True, "source_query_vectors_sha256": worker.QUERY_SHA,
             "output_pins": {n: worker.digest(cache / n) for n in
                             ("parent-index.json", "window-vectors.npy", "query-vectors.npy")}}
    save(cache / "build-manifest.json", build)
    return cache, corpus, [case], pre, build


def test_minimal_attested_window_cache(tmp_path, monkeypatch):
    cache, corpus, cases, _, _ = fixture_cache(tmp_path, monkeypatch)
    vectors, queries, index, pins = worker.verify_cache(cache, corpus, cases)
    assert vectors.shape == queries.shape == (1, 768)
    assert index.parent_ids == (corpus[0]["chunk_id"],)
    assert len(pins) == 5


@pytest.mark.parametrize("mutation", ["source", "query", "date", "index", "querybytes", "manifest", "fresh", "count"])
def test_cache_drift_rejected(tmp_path, monkeypatch, mutation):
    cache, corpus, cases, pre, build = fixture_cache(tmp_path, monkeypatch)
    if mutation == "source": corpus[0]["text"] = "changed"
    elif mutation == "query": cases[0]["question"] = "rewrite"
    elif mutation == "date": cases[0]["as_of_date"] = "2025-01-01"
    elif mutation == "index": save(cache / "parent-index.json", {})
    elif mutation == "querybytes": np.save(cache / "query-vectors.npy", np.ones((1, 768), dtype=np.float32))
    elif mutation == "manifest": save(cache / "preencode-manifest.json", {})
    elif mutation == "fresh": build["fresh_windows_all"] = False
    else: build["window_count"] = 2
    save(cache / "build-manifest.json", build)
    with pytest.raises((ValueError, KeyError)): worker.verify_cache(cache, corpus, cases)


def test_coverage_failure_after_valid_slice_hashes(tmp_path, monkeypatch):
    cache, corpus, cases, pre, build = fixture_cache(tmp_path, monkeypatch)
    w = pre["window_rows"][0]
    w["start"] = 1
    w["window_sha256"] = worker.text_hash("ource")
    w["input_sha256"] = worker.text_hash("passage: ource")
    save(cache / "preencode-manifest.json", pre)
    monkeypatch.setattr(worker, "PRE_SHA", worker.digest(cache / "preencode-manifest.json"))
    build["preencode_manifest_sha256"] = worker.PRE_SHA
    save(cache / "build-manifest.json", build)
    with pytest.raises(ValueError, match="coverage"): worker.verify_cache(cache, corpus, cases)


def test_condition_requires_frozen_exact_bytes_and_denominator(tmp_path, monkeypatch):
    union, ranks = tmp_path / "union.json", tmp_path / "ranks.json"
    proof = {"answerable_denominator": 87, "canonical_recall_upper_bound": .9942528735632183,
             "passes_necessary_union_gate": True}
    rank = {"planned_queries": 90, "Gold_targets_used_for_search": False, "rows": [{} for _ in range(90)]}
    save(union, proof); save(ranks, rank)
    monkeypatch.setattr(worker, "UNION_SHA", worker.digest(union))
    monkeypatch.setattr(worker, "RANKS_SHA", worker.digest(ranks))
    assert len(worker.verify_condition(union, ranks)) == 90
    proof["canonical_recall_upper_bound"] = .98
    save(union, proof)
    with pytest.raises(ValueError, match="drift"): worker.verify_condition(union, ranks)
    monkeypatch.setattr(worker, "UNION_SHA", worker.digest(union))
    with pytest.raises(ValueError, match="gate"): worker.verify_condition(union, ranks)


def test_balanced_and_protected_policies_no_body_mutation():
    lexical = [{"chunk_id": str(i), "text": "source", "effective_date": "2024-01-01"} for i in range(50)]
    dense = list(reversed(lexical[10:])) + [{"chunk_id": "new" + str(i), "text": "dense source"} for i in range(10)]
    frozen = copy.deepcopy((lexical, dense))
    found = worker.allocate(lexical, dense)
    assert tuple(found) == worker.ARMS
    assert [r["chunk_id"] for r in found["candidate_j"][:40]] == [r["chunk_id"] for r in lexical[:40]]
    assert len(found["candidate_i"]) == len(found["candidate_j"]) == 50
    assert all(r["chunk_id"].startswith("new") for r in found["candidate_j"][40:])
    assert (lexical, dense) == frozen


def test_runner_stages_only_explicit_matrices_and_public_inputs():
    files = runner.input_files()
    assert len(files) == 14
    assert "cache-v1/window-vectors.npy" in files
    assert "cache-v1/parent-index.json" in files
    assert not any("passage-vectors" in key or "model.safetensors" in key or ".env" in key for key in files)
    cmd = runner.command()
    assert "--progress" in cmd and "progress.json" in cmd
    assert "OPENBLAS_NUM_THREADS=4" in cmd and "--union" in cmd
    with pytest.raises(ValueError): runner.command("/unsafe")


def test_sdk_errors_never_print_sensitive_text(monkeypatch, capsys):
    def fail(): raise RuntimeError("credential_secret=do_not_print")
    monkeypatch.setattr(runner, "main", fail)
    assert runner.cli() == 1
    assert "credential_secret" not in capsys.readouterr().out


def test_ephemeral_progress_contains_no_input_or_ids(tmp_path):
    path = tmp_path / "progress.json"
    worker.write_progress(path, 0)
    worker.write_progress(path, 2)
    assert json.loads(path.read_text()) == {"completed": 2, "total": 90, "phase": "ranking"}


def test_scoring_public_interface_is_unchanged():
    import inspect
    source = inspect.getsource(worker.run)
    assert "reranker=engine, top_k=20, max_latency_ms=5000" in source
    assert "CaptureReranker" not in source
    assert '"full_pool_raw_scores_available": False' in source


def test_preflight_fails_before_sdk_creation(monkeypatch):
    def fail(): raise ValueError("conditional_gate")
    monkeypatch.setattr(runner, "preflight", fail)
    with pytest.raises(ValueError, match="conditional_gate"): runner.main()
