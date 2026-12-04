"""Create-only 90 label-free window ranks, then inspected 87-case union upper bound.

No encoding, provider, remote staging, reranking or serving mutations. An upper
bound below99% stops no-expansion I/J; a bound above is not retrieval acceptance.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

import numpy as np

from traffic_eval.gold_v2.core import load_cases
from tools.eval.benchmark_reranker_ab import legal_unit_id
from tools.eval.body_window_retrieval import rank_parent_windows, validate_parent_windows

ROOT = Path("reports/body-window-channel-v1")
CORPUS = Path("reports/final-acceptance-next-v1/corpus/tt65-split-v1/corpus_v1_chunks.candidate.jsonl")
GOLD = [Path("reports/final-acceptance-next-v1/gold/dev.yaml"), Path("reports/final-acceptance-next-v1/gold/validation.yaml")]
PRIOR = Path("reports/dense-channel-allocation-v1/sources.json")
OLD_CACHE = Path("reports/dense-channel-allocation-v1/cache-v1")
CORPUS_SHA = "0b76514fd2987e6d5b085e8c1a6a3e025efd448e6b46295f6c9cc83069cf9f21"
QUERY_SHA = "555b09de9f5d332c96d9208b07148a42af7fd1fa42e88ed3dcf672f2dbedc5ce"
PRIOR_SHA = "05b8fdf98a07f7b64bcc317502db1d956458d70feb9a16e4d7705b2e3ea6a45f"


def sha(path: Path) -> str:
    value = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            value.update(block)
    return value.hexdigest()


def read(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def text_sha(value: str) -> str:
    return hashlib.sha256(value.encode()).hexdigest()


def verify_window_sources(pre: dict, corpus: list[dict], parent_index: dict) -> None:
    by_id = {row["chunk_id"]: row for row in corpus}
    if len(by_id) != len(corpus) or [r["chunk_id"] for r in pre["parent_rows"]] != list(by_id):
        raise ValueError("parent_source_inventory_drift")
    if parent_index != {"version": "body-window-parent-index-v1", "parents": pre["parent_rows"]}:
        raise ValueError("parent_index_manifest_drift")
    expected = {cid: [] for cid in by_id}
    covered = {cid: bytearray(len(row["text"])) for cid, row in by_id.items()}
    for window_index, window in enumerate(pre["window_rows"]):
        cid = window["chunk_id"]
        if cid not in by_id or window["window_index"] != window_index:
            raise ValueError("window_parent_or_order_drift")
        body = by_id[cid]["text"]
        start, end = window["start"], window["end"]
        if type(start) is not int or type(end) is not int or not 0 <= start < end <= len(body):
            raise ValueError("window_source_span_invalid")
        piece = body[start:end]
        if (window["body_sha256"] != text_sha(body) or window["window_sha256"] != text_sha(piece)
                or window["input_sha256"] != text_sha("passage: " + piece)):
            raise ValueError("exact_window_or_body_hash_drift")
        if (type(window["body_token_count"]) is not int or not 1 <= window["body_token_count"] <= 384
                or type(window["formatted_token_count"]) is not int or not 1 <= window["formatted_token_count"] <= 512):
            raise ValueError("declared_window_token_limit_invalid")
        expected[cid].append(window_index)
        covered[cid][start:end] = b"\x01" * (end - start)
    for parent in pre["parent_rows"]:
        cid = parent["chunk_id"]
        if parent["body_sha256"] != text_sha(by_id[cid]["text"]) or parent["window_indices"] != expected[cid]:
            raise ValueError("parent_body_or_indices_drift")
        if any(not covered[cid][i] for i, c in enumerate(by_id[cid]["text"]) if not c.isspace()):
            raise ValueError("uncovered_nonwhite_source_character")


def union_upper_bound(cases: list[dict], ranks: list[dict]) -> dict:
    by_rank = {r["id"]: r for r in ranks}
    if len(by_rank) != len(ranks) or set(by_rank) != {c["id"] for c in cases}:
        raise ValueError("rank_case_inventory_mismatch")
    rows = []
    for case in cases:
        if not case.get("answerable") or not case.get("relevant_chunk_ids"):
            continue
        units = {legal_unit_id(cid) for cid in case["relevant_chunk_ids"]}
        rank = by_rank[case["id"]]
        union = {legal_unit_id(cid) for cid in rank["full_lexical_ids"] + [r["chunk_id"] for r in rank["window_dense_top50"]]}
        missing = sorted(units - union)
        rows.append({"id": case["id"], "canonical_recall_upper_bound": len(units & union) / len(units),
                     "all_units_in_union": not missing, "missing_canonical_units": missing})
    if not rows:
        raise ValueError("no_answerable_cases")
    mean = sum(row["canonical_recall_upper_bound"] for row in rows) / len(rows)
    return {"answerable_denominator": len(rows), "canonical_recall_upper_bound": mean,
            "all_units_in_union_count": sum(row["all_units_in_union"] for row in rows), "rows": rows,
            "passes_necessary_union_gate": mean >= .99,
            "not_sufficient_for_retrieval_acceptance": True, "inspected_evaluation_only": True}


def verify_query_row(case: dict, row: dict, prior: dict) -> None:
    question = case["question"]
    if (row["id"] != case["id"] or prior["id"] != case["id"]
            or row["question"] != question or prior["question"] != question
            or row["question_sha256"] != text_sha(question)
            or row["input_sha256"] != text_sha("query: " + question)
            or row.get("as_of_date") != case.get("as_of_date")
            or prior["retrieval"].get("query_date") != case.get("as_of_date")):
        raise ValueError("original_query_input_or_date_drift")


def run(root: Path = ROOT) -> dict:
    names = ("window-dense-ranks.json", "union-preflight.json", "UNION_PREFLIGHT.md")
    if any((root / name).exists() for name in names):
        raise ValueError("immutable_preflight_exists")
    if sha(PRIOR) != PRIOR_SHA:
        raise ValueError("previous_verified_lexical_rank_bytes_drift")
    cache = root / "cache-v1"
    pre, build = read(cache / "preencode-manifest.json"), read(cache / "build-manifest.json")
    if build["preencode_manifest_sha256"] != sha(cache / "preencode-manifest.json") or sha(CORPUS) != CORPUS_SHA:
        raise ValueError("source_or_prefreeze_manifest_drift")
    if (pre["dimension"], pre["max_seq_length"], pre["body_token_limit"], pre["stride"], pre["max_windows_per_chunk"],
            pre["passage_prefix"], pre["normalize_embeddings"], pre["dtype"]) != (768, 512, 384, 320, 64, "passage: ", True, "float32"):
        raise ValueError("frozen_window_policy_drift")
    if not pre["fresh_windows_all"] or pre["old_passage_vector_reuse"] or pre["labels_used_for_encoding"]:
        raise ValueError("window_freshness_or_label_provenance_invalid")
    for group in ("input_pins", "model_pins", "code_pins", "old_query_cache_pins"):
        if any(sha(Path(path)) != pin for path, pin in pre[group].items()):
            raise ValueError("source_code_model_or_reused_query_drift")
    for name in ("window-vectors.npy", "query-vectors.npy", "parent-index.json"):
        if sha(cache / name) != build["output_pins"][name]:
            raise ValueError("cache_output_drift")
    old = read(OLD_CACHE / "preencode-manifest.json")
    if (pre["query_rows"] != old["query_rows"] or pre["model_pins"] != old["model_pins"]
            or any(pre[field] != old[field] for field in
                   ("dimension", "max_seq_length", "normalize_embeddings", "dtype", "model_revision"))
            or sha(cache / "query-vectors.npy") != QUERY_SHA or sha(OLD_CACHE / "query-vectors.npy") != QUERY_SHA
            or build["source_query_vectors_sha256"] != QUERY_SHA or build["query_vectors_byte_identical"] is not True):
        raise ValueError("query_exact_input_model_or_bytecopy_proof_failed")
    corpus = [json.loads(line) for line in CORPUS.read_text(encoding="utf-8").splitlines()]
    cases = load_cases(GOLD)
    if len(corpus) != 5613 or len(cases) != 90:
        raise ValueError("planned_denominator_drift")
    if (build["parent_count"] != len(corpus) or build["window_count"] != len(pre["window_rows"])
            or build["query_count"] != len(cases) or build["dimension"] != 768):
        raise ValueError("build_inventory_count_drift")
    verify_window_sources(pre, corpus, read(cache / "parent-index.json"))
    vectors = np.load(cache / "window-vectors.npy", allow_pickle=False)
    queries = np.load(cache / "query-vectors.npy", allow_pickle=False)
    index = validate_parent_windows(vectors, pre["window_rows"], [r["chunk_id"] for r in corpus])
    if queries.dtype != np.float32 or queries.shape != (90, 768):
        raise ValueError("query_matrix_schema")
    baseline = read(PRIOR)["arms"]["baseline"]["cases"]
    by_baseline = {r["id"]: r for r in baseline}
    if len(baseline) != 90 or set(by_baseline) != {c["id"] for c in cases} or [r["id"] for r in pre["query_rows"]] != [c["id"] for c in cases]:
        raise ValueError("original_query_or_baseline_inventory_drift")
    ranks = []
    source_ids = set(index.parent_ids)
    # Every dense search is frozen from original queries BEFORE target scoring.
    for query_index, (case, query_row) in enumerate(zip(cases, pre["query_rows"])):
        prior = by_baseline[case["id"]]
        verify_query_row(case, query_row, prior)
        lexical = prior["retrieval"]["candidate_pool_ids"]
        if len(lexical) > 50 or len(set(lexical)) != len(lexical) or set(lexical) - source_ids:
            raise ValueError("unattested_lexical_source")
        dense = rank_parent_windows(vectors, queries[query_index], index)
        ranks.append({"id": case["id"], "question": case["question"], "as_of_date": query_row.get("as_of_date"),
                      "full_lexical_ids": lexical, "window_dense_top50": dense})
    rank_payload = {"version": "original-query-window-parent-ranks-v1", "planned_queries": 90,
                    "Gold_targets_used_for_search": False, "rows": ranks}
    with (root / names[0]).open("x", encoding="utf-8") as stream:
        json.dump(rank_payload, stream, ensure_ascii=False, indent=2)
    proof = union_upper_bound(cases, ranks)
    if proof["answerable_denominator"] != 87:
        raise ValueError("answerable_denominator_drift")
    pinned = [CORPUS, *GOLD, PRIOR, Path(__file__), Path("tools/eval/body_window_retrieval.py")]
    pinned += [cache / name for name in ("preencode-manifest.json", "build-manifest.json", "parent-index.json", "window-vectors.npy", "query-vectors.npy")]
    proof.update({"promoted": False, "provider_calls": 0, "encoding_calls": 0, "reranker_calls": 0,
        "source_pins": {str(path): sha(path) for path in pinned}, "rank_artifact_sha256": sha(root / names[0]),
        "date_applicability_verified": False, "max_window_bias_against_long_chunks_not_assessed": True,
        "source_character_coverage_verified": True, "token_counts_independent_retokenization": False})
    with (root / names[1]).open("x", encoding="utf-8") as stream:
        json.dump(proof, stream, ensure_ascii=False, indent=2)
    lines = ["# Window channel union preflight — inspected evaluation only", "",
        f"90 label-free original-query rankings; 87 answerable union denominator. Canonical Recall upper bound: {proof['canonical_recall_upper_bound']:.6%}.",
        "Necessary union gate ≥99%: " + str(proof["passes_necessary_union_gate"]) + ".",
        "Passing only permits the declared I/J ranking experiment; it is NOT retrieval, legal or release acceptance.",
        "Failing stops both no-expansion policies: they cannot retrieve source units absent from their full channel union.",
        "No encoding/provider/reranker/serving calls. Exact source slices/hashes/nonwhite coverage and query byte-copy/model pins checked.",
        "Token lengths are frozen builder attestations, not independent retokenization here. Date applicability and long-chunk max-score bias remain unverified."]
    with (root / names[2]).open("x", encoding="utf-8") as stream:
        stream.write("\n".join(lines) + "\n")
    return proof


if __name__ == "__main__":
    proof = run()
    print(json.dumps({k: proof[k] for k in ("answerable_denominator", "canonical_recall_upper_bound", "passes_necessary_union_gate")}, ensure_ascii=True))
