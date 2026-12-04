"""Dense preencoded-channel E/F shadow benchmark; zero encoding/provider/serving."""
from __future__ import annotations

import argparse
import hashlib
import json
import math
from pathlib import Path
import sys
import time
import unicodedata

import numpy as np

try:  # Standalone staged adapter imports live runtime; no replacement serving files.
    import aspect_allocation as allocation
    from benchmark_reranker_ab import score_ranking, _summarize, _provenance
except ModuleNotFoundError:
    from traffic_rag.runtime import aspect_allocation as allocation
    from tools.eval.benchmark_reranker_ab import score_ranking, _summarize, _provenance

CORPUS_SHA = "0b76514fd2987e6d5b085e8c1a6a3e025efd448e6b46295f6c9cc83069cf9f21"
E5_WEIGHTS_SHA = "a18a44fad1d0b46ded15928144138cff1135d5cc8233bdd90be5f18822de09a7"
ARMS = ("baseline", "candidate_e", "candidate_f")
ONNX_SHA = "6e40bc00744e654b3b2fb9aa83200f35c82d548bfc8ffc510d69d453482e0052"


def formatted_passage(chunk: dict) -> str:
    """Faithful pure GP formatter, independently parity-tested; no E5 import."""
    parts = [chunk.get("doc_id"), chunk.get("official_symbol"), chunk.get("title"), chunk.get("doc_role"),
        " ".join(chunk.get("topics") or []), " ".join(chunk.get("heading_chain") or []),
        " ".join(str(v) for v in (chunk.get("article_path") or {}).values() if v),
        chunk.get("enriched_text") or chunk.get("text") or ""]
    raw = " ".join(str(part) for part in parts if part)
    folded = "".join(c for c in unicodedata.normalize("NFKD", raw.replace("đ", "d").replace("Đ", "D"))
                     if not unicodedata.combining(c)).lower()
    return "passage: " + raw + "\n" + folded


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def validate_matrix(matrix: np.ndarray, rows: int, dimension: int) -> None:
    if matrix.dtype != np.float32 or matrix.shape != (rows, dimension) or not np.isfinite(matrix).all():
        raise ValueError("nonfinite_or_wrong_vector_shape_dtype")
    if not np.allclose(np.linalg.norm(matrix, axis=1), 1., rtol=0, atol=1e-3):
        raise ValueError("nonunit_vectors")


def dense_top_ids(passages: np.ndarray, query: np.ndarray, passage_ids: list[str], k: int = 50) -> tuple[list[str], list[float]]:
    if isinstance(k, bool) or not isinstance(k, int) or not 1 <= k <= 50:
        raise ValueError("dense_k_out_of_budget")
    if len(set(passage_ids)) != len(passage_ids) or passages.shape[0] != len(passage_ids):
        raise ValueError("dense_duplicate_or_wrong_id_count")
    if query.ndim != 1 or passages.ndim != 2 or query.shape[0] != passages.shape[1]:
        raise ValueError("dense_dimension_mismatch")
    scores = passages @ query
    if not np.isfinite(scores).all():
        raise ValueError("dense_nonfinite_score")
    order = sorted(range(len(passage_ids)), key=lambda i: (-float(scores[i]), passage_ids[i]))[:k]
    return [passage_ids[i] for i in order], [float(scores[i]) for i in order]


def verify_cache(cache: Path, corpus: list[dict], cases: list[dict]) -> tuple[np.ndarray, np.ndarray, dict]:
    pre_path, build_path = cache / "preencode-manifest.json", cache / "build-manifest.json"
    pre, build = load_json(pre_path), load_json(build_path)
    if build["preencode_manifest_sha256"] != digest(pre_path):
        raise ValueError("preencode_manifest_drift")
    if pre["dimension"] != 768 or pre["max_seq_length"] != 512:
        raise ValueError("wrong_encoder_profile")
    if E5_WEIGHTS_SHA not in pre["model_pins"].values():
        raise ValueError("wrong_e5_weights_attestation")
    if (pre.get("old_vector_reuse") is not False or pre.get("labels_used_for_encoding") is not False
            or pre.get("model_revision") != "d128750597153bb5987e10b1c3493a34e5a4502a"):
        raise ValueError("cache_not_fresh_or_wrong_model_revision")
    if CORPUS_SHA not in pre["input_pins"].values():
        raise ValueError("cache_source_corpus_attestation_drift")
    passages, queries = pre["passage_rows"], pre["query_rows"]
    if [r["chunk_id"] for r in passages] != [r["chunk_id"] for r in corpus]:
        raise ValueError("passage_source_order_drift")
    if any(r["body_sha256"] != hashlib.sha256(c["text"].encode()).hexdigest() for r, c in zip(passages, corpus)):
        raise ValueError("passage_body_drift")
    if any(r["passage_sha256"] != hashlib.sha256(formatted_passage(c).encode()).hexdigest() for r, c in zip(passages, corpus)):
        raise ValueError("formatted_passage_drift")
    if [r["id"] for r in queries] != [c["id"] for c in cases]:
        raise ValueError("query_case_order_drift")
    for row, case in zip(queries, cases):
        if row["question"] != case["question"] or row["question_sha256"] != hashlib.sha256(case["question"].encode()).hexdigest():
            raise ValueError("query_input_drift")
        if row["input_sha256"] != hashlib.sha256(("query: " + case["question"]).encode()).hexdigest():
            raise ValueError("formatted_query_drift")
        if str(row.get("as_of_date") or "") != str(case.get("as_of_date") or ""):
            raise ValueError("query_date_drift")
        if set(row) - {"id", "question", "as_of_date", "question_sha256", "input_sha256"}:
            raise ValueError("unexpected_query_fields_or_gold_leak")
    for filename in ("passage-vectors.npy", "query-vectors.npy"):
        if build["output_pins"][filename] != digest(cache / filename):
            raise ValueError("vector_output_drift")
    pv = np.load(cache / "passage-vectors.npy", allow_pickle=False)
    qv = np.load(cache / "query-vectors.npy", allow_pickle=False)
    validate_matrix(pv, len(corpus), 768)
    validate_matrix(qv, len(cases), 768)
    return pv, qv, {str(cache / name): digest(cache / name) for name in
        ("preencode-manifest.json", "build-manifest.json", "passage-vectors.npy", "query-vectors.npy")}


def run(args):
    from traffic_eval.gold_v2.core import load_cases
    from traffic_rag.runtime.retriever import RuntimeRetriever, RuntimeRetrieverConfig
    from traffic_rag.runtime.onnx_reranker import OnnxCrossEncoderReranker, rerank_with_fallback
    if digest(args.chunks) != CORPUS_SHA:
        raise ValueError("wrong_candidate_corpus")
    if digest(args.model) != ONNX_SHA:
        raise ValueError("wrong_live_onnx_model")
    corpus = [json.loads(line) for line in args.chunks.read_text(encoding="utf-8").splitlines()]
    cases = load_cases(args.gold)
    if len(corpus) != 5613 or len(cases) != 90 or len({c["id"] for c in cases}) != 90:
        raise ValueError("wrong_denominator")
    if sum(bool(c.get("answerable") and c.get("relevant_chunk_ids")) for c in cases) != 87:
        raise ValueError("wrong_answerable_denominator")
    passages, queries, cache_pins = verify_cache(args.cache, corpus, cases)
    passage_ids = [r["chunk_id"] for r in corpus]
    retriever = RuntimeRetriever(RuntimeRetrieverConfig(variant="bm25_safe_router", chunks_path=args.chunks,
        top_k=20, candidate_k=50, reranker_enabled=False))
    if retriever.chunks != corpus:
        raise ValueError("live_loader_corpus_drift")
    engine = OnnxCrossEncoderReranker(args.model, batch_size=4, intra_op_threads=4, max_length=384)
    rows, packs = {arm: [] for arm in ARMS}, {arm: [] for arm in ARMS}
    for index, case in enumerate(cases):
        question, date = case["question"], str(case.get("as_of_date") or "") or None
        start = time.perf_counter()
        found = retriever.retrieve(question, query_date=date)
        lexical_ms = (time.perf_counter() - start) * 1000
        lexical_ids = found.get("candidate_pool_ids") or []
        if len(lexical_ids) > 50 or len(set(lexical_ids)) != len(lexical_ids) or any(cid not in retriever.chunks_by_id for cid in lexical_ids):
            raise ValueError("lexical_pool_invalid")
        start = time.perf_counter()
        dense_ids, cosine = dense_top_ids(passages, queries[index], passage_ids)
        dense_ms = (time.perf_counter() - start) * 1000
        channels = {"original": [retriever.chunks_by_id[cid] for cid in lexical_ids],
                    "aspect_1": [retriever.chunks_by_id[cid] for cid in dense_ids]}
        start = time.perf_counter()
        fused = allocation.fuse_channels(channels)
        fusion_ms = (time.perf_counter() - start) * 1000
        start = time.perf_counter()
        expanded = allocation.expand_neighbors(fused, corpus)
        expansion_ms = (time.perf_counter() - start) * 1000
        for arm, pool, search_ms in (("baseline", channels["original"], lexical_ms),
                ("candidate_e", fused, lexical_ms + dense_ms + fusion_ms),
                ("candidate_f", expanded, lexical_ms + dense_ms + fusion_ms + expansion_ms)):
            pool_ids = [r["chunk_id"] for r in pool]
            start = time.perf_counter()
            ranked, meta = rerank_with_fallback(query=question, rows=[{"chunk_id": cid} for cid in pool_ids],
                chunks_by_id=retriever.chunks_by_id, reranker=engine, top_k=20, max_latency_ms=5000)
            rerank_ms = (time.perf_counter() - start) * 1000
            if any(not math.isfinite(row.get("reranker_score", 0.)) for row in ranked):
                raise ValueError("nonfinite_reranker_score")
            final = [r["chunk_id"] for r in ranked]
            latency = search_ms + rerank_ms
            pack = {"id": case["id"], "question": question, "as_of_date": date, "trusted_context": [],
                "retrieval": {"retrieved_chunk_ids": final, "candidate_pool_ids": pool_ids,
                    "reranker": meta, "variant": arm, "query_date": date, "latency_ms": latency},
                "admitted_chunks": [retriever.chunks_by_id[cid] for cid in final],
                "source_body_sha256": {cid: hashlib.sha256(retriever.chunks_by_id[cid]["text"].encode()).hexdigest() for cid in final},
                "full_channel_pool_ids": {"original": lexical_ids, "aspect_1": dense_ids},
                "channel_semantics": {"original": "lexical_weight2", "aspect_1": "dense_weight1_original_question_only"},
                "dense_cosine_by_rank": cosine, "dense_date_filter_applied": False,
                "dense_channel_used": arm != "baseline",
                "allocation_provenance": {r["chunk_id"]: r.get("allocation_provenance") for r in pool},
                "semantic_coverage_verified": False,
                "latency_components_ms": {"lexical": lexical_ms,
                    "dense_preencoded_search": dense_ms if arm != "baseline" else 0.,
                    "fusion": fusion_ms if arm != "baseline" else 0.,
                    "expansion": expansion_ms if arm == "candidate_f" else 0., "reranker": rerank_ms}}
            packs[arm].append(pack)
            # Gold targets enter only this scoring block AFTER final ranks freeze.
            if case.get("answerable") and case.get("relevant_chunk_ids"):
                expected = case["relevant_chunk_ids"]
                rows[arm].append({"id": case["id"], "expected": expected, "pre_rerank_top50": pool_ids,
                    "post_rerank": final, "reranker": meta, "latency_ms": latency,
                    "metrics": score_ranking(expected, final),
                    "candidate_pool_metrics": score_ranking(expected, pool_ids, cutoffs=(10, 20, 50))})
        print(json.dumps({"completed": len(packs["baseline"]), "total": 90}), flush=True)
    result = {"planned_gold_cases": 90, "planned_answerable_with_relevant_ids": 87,
        "provider_calls_in_retrieval": 0, "serving_mutations": 0, "encoding_calls_in_retrieval": 0,
        "promoted": False, "rows": rows, "summary": {arm: _summarize(r) for arm, r in rows.items()},
        "pool50_summary": {arm: {k: sum(r["candidate_pool_metrics"][k] for r in stream) / len(stream)
                                for k in stream[0]["candidate_pool_metrics"]} for arm, stream in rows.items()},
        "input_provenance": _provenance(args, {"baseline_retriever": retriever.config}), "cache_pins": cache_pins,
        "extra_pins": {str(p): digest(p) for p in (Path(allocation.__file__), Path(__file__))},
        "latency_scope": "preencoded matrix search + lexical/fusion/expansion + rerank; excludes ALL offline passage/query encoding; NOT live dense/chat latency"}
    return result, {"promoted": False, "arms": {arm: {"cases": p} for arm, p in packs.items()}}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--gold", nargs="+", type=Path, required=True)
    for name in ("chunks", "model", "cache", "output", "sources"):
        parser.add_argument("--" + name, type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists() or args.sources.exists():
        raise ValueError("immutable_output_exists")
    result, sources = run(args)
    for path, data in ((args.output, result), (args.sources, sources)):
        with path.open("x", encoding="utf-8") as stream:
            json.dump(data, stream, ensure_ascii=False, indent=2)


if __name__ == "__main__":
    main()
