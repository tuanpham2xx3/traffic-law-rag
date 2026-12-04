"""Isolated I/J window channel ranking; zero encoding/provider/serving changes."""
from __future__ import annotations

import argparse
import hashlib
import json
import math
from pathlib import Path
import time

import numpy as np

try:
    import channel_diversity_allocation as allocation
    from body_window_retrieval import validate_parent_windows, rank_parent_windows
    from benchmark_reranker_ab import score_ranking, _summarize, _provenance
except ModuleNotFoundError:
    from traffic_rag.runtime import channel_diversity_allocation as allocation
    from tools.eval.body_window_retrieval import validate_parent_windows, rank_parent_windows
    from tools.eval.benchmark_reranker_ab import score_ranking, _summarize, _provenance

CORPUS_SHA = "0b76514fd2987e6d5b085e8c1a6a3e025efd448e6b46295f6c9cc83069cf9f21"
PRE_SHA = "4ad1016bafc1a5dca0c8bd57a87fc393c999d525464c2c348056ae556a022aed"
UNION_SHA = "6787632c117fd0eb2a13e467d834e2503ce46730d355ed7801c935d2250d3261"
RANKS_SHA = "21b4102cf55ca5dd26c901d79a9b910f67201c0cbf26dd70d4a2ef8eaa068e63"
ARMS = ("baseline", "candidate_i", "candidate_j")
ONNX_SHA = "6e40bc00744e654b3b2fb9aa83200f35c82d548bfc8ffc510d69d453482e0052"
TOKENIZER_SHA = "344e3feb078b84a4c30158f5b85f3dbaeee7a1d2689e0a0a9ebb8a0d63a8faf7"
RETRIEVER_SHA = "26e79cb63f0ffd59a9a9282f0e0092cd21f861bbbf0dcc2299955503baac949f"
ONNX_CODE_SHA = "d5e3c0d351f7846b02ef614d4984401ea1928b89718da49d8a9ab19416fec586"
QUERY_SHA = "555b09de9f5d332c96d9208b07148a42af7fd1fa42e88ed3dcf672f2dbedc5ce"


def digest(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""): h.update(block)
    return h.hexdigest()


def load(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def text_hash(text: str) -> str:
    return hashlib.sha256(text.encode()).hexdigest()


def verify_condition(union_path: Path, ranks_path: Path) -> list[dict]:
    if digest(union_path) != UNION_SHA or digest(ranks_path) != RANKS_SHA:
        raise ValueError("frozen_union_or_rank_drift")
    proof, ranks = load(union_path), load(ranks_path)
    if (proof["answerable_denominator"] != 87 or proof["canonical_recall_upper_bound"] < .99
            or proof["passes_necessary_union_gate"] is not True or ranks["planned_queries"] != 90
            or ranks["Gold_targets_used_for_search"] is not False or len(ranks["rows"]) != 90):
        raise ValueError("conditional_union_gate_not_passed")
    return ranks["rows"]


def verify_cache(cache: Path, corpus: list[dict], cases: list[dict]):
    pre, build = load(cache / "preencode-manifest.json"), load(cache / "build-manifest.json")
    if digest(cache / "preencode-manifest.json") != PRE_SHA or build["preencode_manifest_sha256"] != PRE_SHA:
        raise ValueError("frozen_window_manifest_drift")
    if (build["parent_count"] != len(corpus) or build["query_count"] != len(cases)
            or build["window_count"] != len(pre["window_rows"]) or build["dimension"] != 768
            or build["fresh_windows_all"] is not True or build["old_passage_vector_reuse"] is not False
            or build["query_vectors_byte_identical"] is not True or build["source_query_vectors_sha256"] != QUERY_SHA):
        raise ValueError("window_inventory_or_reuse_proof_drift")
    files = ("preencode-manifest.json", "build-manifest.json", "parent-index.json", "window-vectors.npy", "query-vectors.npy")
    for name in files[2:]:
        if digest(cache / name) != build["output_pins"][name]: raise ValueError("window_output_drift")
    if digest(cache / "query-vectors.npy") != QUERY_SHA: raise ValueError("original_query_bytes_drift")
    parents = pre["parent_rows"]
    if [r["chunk_id"] for r in parents] != [c["chunk_id"] for c in corpus]: raise ValueError("parent_order_drift")
    if load(cache / "parent-index.json") != {"version": "body-window-parent-index-v1", "parents": parents}:
        raise ValueError("parent_index_drift")
    by_id = {r["chunk_id"]: r for r in corpus}
    coverage = {cid: bytearray(len(c["text"])) for cid, c in by_id.items()}
    indices = {cid: [] for cid in by_id}
    for i, row in enumerate(pre["window_rows"]):
        cid = row["chunk_id"]
        body = by_id[cid]["text"]
        start, end = row["start"], row["end"]
        if type(start) is not int or type(end) is not int or not 0 <= start < end <= len(body):
            raise ValueError("window_character_span_drift")
        piece = body[start:end]
        if (row["body_sha256"] != text_hash(body) or row["window_sha256"] != text_hash(piece)
                or row["input_sha256"] != text_hash("passage: " + piece)):
            raise ValueError("window_source_slice_drift")
        coverage[cid][start:end] = b"\x01" * (end - start)
        indices[cid].append(i)
    for row in parents:
        cid = row["chunk_id"]
        if (row["body_sha256"] != text_hash(by_id[cid]["text"]) or row["window_indices"] != indices[cid]
                or any(not coverage[cid][i] for i, c in enumerate(by_id[cid]["text"]) if not c.isspace())):
            raise ValueError("parent_source_or_coverage_drift")
    if len(pre["query_rows"]) != len(cases): raise ValueError("query_row_count_drift")
    for row, case in zip(pre["query_rows"], cases, strict=True):
        if (row["id"] != case["id"] or row["question"] != case["question"]
                or row["question_sha256"] != text_hash(case["question"])
                or row["input_sha256"] != text_hash("query: " + case["question"])
                or row.get("as_of_date") != case.get("as_of_date")):
            raise ValueError("query_identity_text_date_drift")
    vectors = np.load(cache / "window-vectors.npy", allow_pickle=False)
    queries = np.load(cache / "query-vectors.npy", allow_pickle=False)
    index = validate_parent_windows(vectors, pre["window_rows"], list(by_id))
    if (queries.dtype != np.float32 or queries.shape != (len(cases), 768)
            or not np.isfinite(queries).all() or not np.allclose(np.linalg.norm(queries, axis=1), 1., atol=1e-3, rtol=0)):
        raise ValueError("invalid_original_query_matrix")
    return vectors, queries, index, {str(cache / name): digest(cache / name) for name in files}


def allocate(lexical: list[dict], dense: list[dict]):
    return {"baseline": lexical, "candidate_i": allocation.balanced_rrf(lexical, dense),
            "candidate_j": allocation.reserve_dense_only(lexical, dense)}


def write_progress(path: Path, completed: int) -> None:
    # Explicitly ephemeral operational counter, never source/result evidence.
    with path.open("w", encoding="utf-8") as stream:
        json.dump({"completed": completed, "total": 90, "phase": "ranking"}, stream)


def run(args):
    from traffic_eval.gold_v2.core import load_cases
    from traffic_rag.runtime import retriever as live_retriever, onnx_reranker as live_onnx
    if (digest(args.chunks) != CORPUS_SHA or digest(args.model) != ONNX_SHA
            or digest(args.model.parent / "tokenizer.json") != TOKENIZER_SHA
            or digest(Path(live_retriever.__file__)) != RETRIEVER_SHA
            or digest(Path(live_onnx.__file__)) != ONNX_CODE_SHA):
        raise ValueError("source_model_or_live_code_drift")
    prior_ranks = verify_condition(args.union, args.ranks)
    corpus = [json.loads(line) for line in args.chunks.read_text(encoding="utf-8").splitlines()]
    cases = load_cases(args.gold)
    if (len(corpus) != 5613 or len(cases) != 90 or len({c["id"] for c in cases}) != 90
            or sum(bool(c.get("answerable") and c.get("relevant_chunk_ids")) for c in cases) != 87):
        raise ValueError("wrong_90_87_denominator")
    vectors, queries, index, cache_pins = verify_cache(args.cache, corpus, cases)
    retriever = live_retriever.RuntimeRetriever(live_retriever.RuntimeRetrieverConfig(
        variant="bm25_safe_router", chunks_path=args.chunks, top_k=20, candidate_k=50, reranker_enabled=False))
    if retriever.chunks != corpus: raise ValueError("live_loader_drift")
    engine = live_onnx.OnnxCrossEncoderReranker(args.model, batch_size=4, intra_op_threads=4, max_length=384)
    rows, packs = {a: [] for a in ARMS}, {a: [] for a in ARMS}
    write_progress(args.progress, 0)
    for qi, case in enumerate(cases):
        question, date = case["question"], case.get("as_of_date")
        start = time.perf_counter()
        found = retriever.retrieve(question, query_date=date)
        lexical_ms = (time.perf_counter() - start) * 1000
        lexical_ids = found.get("candidate_pool_ids") or []
        start = time.perf_counter()
        dense_rows = rank_parent_windows(vectors, queries[qi], index)
        dense_ms = (time.perf_counter() - start) * 1000
        dense_ids = [r["chunk_id"] for r in dense_rows]
        frozen = prior_ranks[qi]
        if (frozen["id"] != case["id"] or frozen["question"] != question or frozen["as_of_date"] != date
                or frozen["full_lexical_ids"] != lexical_ids
                or [(r["chunk_id"], r["winning_window_index"]) for r in frozen["window_dense_top50"]]
                   != [(r["chunk_id"], r["winning_window_index"]) for r in dense_rows]
                or any(abs(a["score"] - b["score"]) > 2e-6 for a, b in zip(frozen["window_dense_top50"], dense_rows, strict=True))):
            raise ValueError("frozen_label_free_channel_parity_failed")
        lexical = [retriever.chunks_by_id[cid] for cid in lexical_ids]
        dense = [retriever.chunks_by_id[cid] for cid in dense_ids]
        for arm in ARMS:
            start = time.perf_counter()
            pool = (lexical if arm == "baseline" else allocation.balanced_rrf(lexical, dense)
                    if arm == "candidate_i" else allocation.reserve_dense_only(lexical, dense))
            allocation_ms = (time.perf_counter() - start) * 1000 if arm != "baseline" else 0.
            pool_ids = [r["chunk_id"] for r in pool]
            start = time.perf_counter()
            ranked, meta = live_onnx.rerank_with_fallback(query=question, rows=[{"chunk_id": cid} for cid in pool_ids],
                chunks_by_id=retriever.chunks_by_id, reranker=engine, top_k=20, max_latency_ms=5000)
            rerank_ms = (time.perf_counter() - start) * 1000
            if any(not math.isfinite(row.get("reranker_score", 0.)) for row in ranked):
                raise ValueError("nonfinite_returned_reranker_score")
            final = [r["chunk_id"] for r in ranked]
            latency = lexical_ms + rerank_ms + (dense_ms + allocation_ms if arm != "baseline" else 0.)
            pack = {"id": case["id"], "question": question, "as_of_date": date, "trusted_context": [],
                "retrieval": {"retrieved_chunk_ids": final, "candidate_pool_ids": pool_ids, "reranker": meta,
                    "variant": arm, "query_date": date, "latency_ms": latency},
                "admitted_chunks": [retriever.chunks_by_id[cid] for cid in final],
                "source_body_sha256": {cid: text_hash(retriever.chunks_by_id[cid]["text"]) for cid in final},
                "full_channel_pool_ids": {"original": lexical_ids, "window_dense": dense_ids},
                "window_dense_by_rank": dense_rows, "dense_date_filter_applied": False,
                "dense_channel_used": arm != "baseline",
                "allocation_provenance": {r["chunk_id"]: r.get("allocation_provenance") for r in pool},
                "novelty_counts": {"dense_only_full_channel": len(set(dense_ids) - set(lexical_ids)),
                    "dense_only_in_pool": len(set(pool_ids) - set(lexical_ids)),
                    "dense_only_in_top20": len(set(final) - set(lexical_ids))},
                "reranker_ranked_rows": ranked, "reranker_raw_score_scope": "returned_top20_only",
                "full_pool_raw_scores_available": False, "raw_scores_used_for_final": meta.get("applied") is True,
                "semantic_coverage_verified": False,
                "latency_components_ms": {"lexical": lexical_ms, "dense_preencoded_search": dense_ms if arm != "baseline" else 0.,
                    "allocation": allocation_ms, "reranker": rerank_ms}}
            packs[arm].append(pack)
            if case.get("answerable") and case.get("relevant_chunk_ids"):
                expected = case["relevant_chunk_ids"]
                rows[arm].append({"id": case["id"], "expected": expected, "pre_rerank_top50": pool_ids,
                    "post_rerank": final, "reranker": meta, "latency_ms": latency,
                    "metrics": score_ranking(expected, final),
                    "candidate_pool_metrics": score_ranking(expected, pool_ids, cutoffs=(10, 20, 50))})
        print(json.dumps({"completed": len(packs["baseline"]), "total": 90}), flush=True)
        write_progress(args.progress, len(packs["baseline"]))
    result = {"planned_gold_cases": 90, "planned_answerable_with_relevant_ids": 87,
        "provider_calls_in_retrieval": 0, "encoding_calls_in_retrieval": 0, "serving_mutations": 0, "promoted": False,
        "rows": rows, "summary": {a: _summarize(r) for a, r in rows.items()},
        "pool50_summary": {a: {k: sum(r["candidate_pool_metrics"][k] for r in stream) / len(stream)
                              for k in stream[0]["candidate_pool_metrics"]} for a, stream in rows.items()},
        "input_provenance": _provenance(args, {"baseline_retriever": retriever.config}), "cache_pins": cache_pins,
        "conditional_preflight_pins": {str(p): digest(p) for p in (args.union, args.ranks)},
        "extra_pins": {str(p): digest(p) for p in (Path(allocation.__file__), Path(__file__))},
        "reranker_settings": {"batch_size": 4, "intra_op_threads": 4, "max_length": 384, "top_k": 20,
                              "max_latency_ms": 5000, "scoring_interface_unchanged": True},
        "latency_scope": "preencoded window-parent max search + lexical/allocation/rerank; excludes offline encoding; NOT live dense/chat latency"}
    return result, {"promoted": False, "arms": {a: {"cases": p} for a, p in packs.items()}}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--gold", nargs="+", type=Path, required=True)
    for name in ("chunks", "model", "cache", "union", "ranks", "output", "sources", "progress"):
        parser.add_argument("--" + name, type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists() or args.sources.exists(): raise ValueError("immutable_output_exists")
    if args.progress.name != "progress.json" or args.progress.parent != args.output.parent:
        raise ValueError("progress_scope_invalid")
    result, sources = run(args)
    for path, data in ((args.output, result), (args.sources, sources)):
        with path.open("x", encoding="utf-8") as stream: json.dump(data, stream, ensure_ascii=False, indent=2)


if __name__ == "__main__":
    main()
