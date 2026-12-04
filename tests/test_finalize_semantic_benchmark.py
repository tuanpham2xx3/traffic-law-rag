import copy
import hashlib
import json

import pytest

from traffic_rag.runtime.aspect_evidence_reservation import reserve_evidence
from tools.eval.finalize_semantic_benchmark import finalize, gates, verify_selection, verify_usage


def fixture():
    records = [{"chunk_id": "source" + str(i), "text": "exact original body" + str(i)} for i in range(30)]
    corpus = {r["chunk_id"]: r for r in records}
    ids = list(corpus)
    channels = {"original": ids, "aspect_1": ids[24:]}
    arms = {}
    for name in ("baseline", "candidate_c", "candidate_d"):
        selected = reserve_evidence(records, ids, channels, enabled=name == "candidate_d")
        pack = {"id": "question", "global_ranked_pool_ids": ids,
                "per_channel_pool_ids": channels,
                "retrieval": {"candidate_pool_ids": ids, "retrieved_chunk_ids": [r["chunk_id"] for r in selected], "reranker": {}},
                "reservation_provenance": {r["chunk_id"]: r["evidence_reservation_provenance"] for r in selected}}
        arms[name] = {"cases": [pack]}
    return arms, corpus


def test_exact_selection_verified_without_semantic_or_structure_overclaim():
    arms, corpus = fixture()
    proof = verify_selection(arms, corpus)
    assert proof["protected_global_first6"]
    assert proof["reservation_occurrences"] == 2
    assert not proof["full_structural_allocation_reconstructed"]
    assert proof["reservation_membership_not_semantic_coverage"]


@pytest.mark.parametrize("mutation", ["rank", "channel", "pool", "first6", "provenance", "missing_arm", "duplicate_case"])
def test_invalid_selection_and_pins_fail_closed(mutation):
    arms, corpus = fixture()
    d = arms["candidate_d"]["cases"][0]
    if mutation == "rank":
        d["global_ranked_pool_ids"] = list(reversed(d["global_ranked_pool_ids"]))
    elif mutation == "channel":
        d["per_channel_pool_ids"] = {"original": list(corpus), "aspect_1": ["unknown"]}
    elif mutation == "pool":
        d["retrieval"]["candidate_pool_ids"] = list(corpus)[:-1]
    elif mutation == "first6":
        d["retrieval"]["retrieved_chunk_ids"] = list(reversed(d["retrieval"]["retrieved_chunk_ids"]))
    elif mutation == "provenance":
        d["reservation_provenance"] = {}
    elif mutation == "missing_arm":
        del arms["candidate_c"]
    else:
        arms["candidate_d"]["cases"].append(copy.deepcopy(d))
    with pytest.raises(ValueError):
        verify_selection(arms, corpus)


def test_unknown_global_id_fails_even_when_all_arms_share_it():
    arms, corpus = fixture()
    for payload in arms.values():
        payload["cases"][0]["global_ranked_pool_ids"] = ["unknown", *list(corpus)[1:]]
    with pytest.raises(ValueError, match="permutation"):
        verify_selection(arms, corpus)


def test_unchanged_thresholds():
    base = {"stable_recall_at_20": .98, "stable_all_hit_at_10": .90, "stable_mrr_at_10": .88,
            "stable_ndcg_at_10": .85, "reranker_fallbacks": 0}
    checked = gates(base, base)
    assert not checked["recall20_ge_99pct"]
    assert all(v for k, v in checked.items() if k != "recall20_ge_99pct")
    worse = {**base, "stable_recall_at_20": .99, "stable_mrr_at_10": .87, "reranker_fallbacks": 1}
    assert not gates(worse, base)["mrr_no_drop"]
    assert not gates(worse, base)["no_reranker_fallback"]


def usage_fixture(root):
    (root / "review-jobs.json").write_text(json.dumps([{}] * 85))
    runs = []
    for filename, count in (("control-results.json", 24), ("proposal-results.json", 90), ("review-results.json", 85)):
        path = root / filename
        path.write_text(json.dumps({"provider": "antigravity", "model": "model", "results": [{"ok": True}] * count}))
        runs.append({"path": str(path), "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
                     "attempts": count, "ok": count, "provider": "antigravity", "model": "model"})
    return {"attempts": 199, "runs": runs}


def test_actual_usage_denominator_and_hashed_attempt_records(tmp_path):
    proof = verify_usage(usage_fixture(tmp_path), tmp_path)
    assert proof["attempts"] == 199 and proof["review_jobs"] == 85
    assert proof["budget"] == 204 and proof["successful_records"] == 199


@pytest.mark.parametrize("mutation", ["budget", "hash", "count", "success", "provider", "duplicate"])
def test_usage_errors_fail_closed(tmp_path, mutation):
    usage = usage_fixture(tmp_path)
    if mutation == "budget":
        usage["attempts"] = 205
    elif mutation == "hash":
        usage["runs"][0]["sha256"] = "wrong"
    elif mutation == "count":
        usage["runs"][0]["attempts"] -= 1
    elif mutation == "success":
        usage["runs"][0]["ok"] -= 1
    elif mutation == "provider":
        usage["runs"][0]["provider"] = "aistudio"
    else:
        usage["runs"][1] = copy.deepcopy(usage["runs"][0])
    with pytest.raises(ValueError):
        verify_usage(usage, tmp_path)


def test_existing_result_prevents_all_finalization_writes(tmp_path):
    (tmp_path / "RESULT.md").write_text("original")
    with pytest.raises(ValueError, match="immutable"):
        finalize(tmp_path)
    assert not (tmp_path / "verification.json").exists()
    assert (tmp_path / "RESULT.md").read_text() == "original"
