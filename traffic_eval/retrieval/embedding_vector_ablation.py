"""Phase 3 vector and hybrid retrieval ablations for Traffic-RAG."""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import re
import statistics
import sys
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from traffic_corpus.chunking.bm25 import build_bm25_index, strip_vietnamese_accents
from traffic_eval.retrieval.ablation import (
    DEFAULT_GOLD_PATHS,
    Variant,
    evaluate_case,
    expand_query,
    infer_doc_id,
    infer_topic,
    load_gold_cases,
    load_jsonl,
    looks_multihop,
    rrf_merge,
    search_variant,
    summarize_results,
)


BM25_SAFE_ROUTER = Variant("bm25_safe_router", safe_router=True)
BM25_FULL = Variant("bm25_baseline")
DEFAULT_METHODS = ["tfidf_char", "lsa_char"]
E5_METHOD = "e5_base"
DEFAULT_E5_MODEL = "intfloat/multilingual-e5-base"
DEFAULT_E5_CACHE_DIR = Path("data/laws/vectors/e5_base")
DEFAULT_E5_MODEL_CACHE_DIR = Path(".cache/huggingface")
DEFAULT_E5_BATCH_SIZE = 8
DEFAULT_E5_MAX_SEQ_LENGTH = 512
E5_QUERY_PREFIX = "query: "
E5_PASSAGE_PREFIX = "passage: "


@dataclass(frozen=True)
class VectorBuildStats:
    method: str
    vectorizer: str
    vector_dim: int
    build_ms: float
    disk_bytes: int = 0
    cache_hit: bool = False
    cache_path: str | None = None
    model_name: str | None = None
    device: str | None = None


@dataclass(frozen=True)
class E5BuildConfig:
    model_name: str = DEFAULT_E5_MODEL
    cache_dir: Path = DEFAULT_E5_CACHE_DIR
    model_cache_dir: Path | None = DEFAULT_E5_MODEL_CACHE_DIR
    batch_size: int = DEFAULT_E5_BATCH_SIZE
    max_seq_length: int = DEFAULT_E5_MAX_SEQ_LENGTH
    device: str | None = None
    local_files_only: bool = False
    force_rebuild: bool = False
    query_prefix: str = E5_QUERY_PREFIX
    passage_prefix: str = E5_PASSAGE_PREFIX
    show_progress_bar: bool = True


class VectorRetriever:
    def __init__(
        self,
        *,
        method: str,
        chunks: list[dict[str, Any]],
        matrix: Any,
        vectorizer: Any,
        transformer: Any = None,
        normalizer: Any = None,
        stats: VectorBuildStats,
    ) -> None:
        self.method = method
        self.chunks = chunks
        self.matrix = matrix
        self.vectorizer = vectorizer
        self.transformer = transformer
        self.normalizer = normalizer
        self.stats = stats

    def search(
        self,
        query: str,
        *,
        top_k: int = 10,
        doc_id: str | None = None,
        topic: str | None = None,
    ) -> list[dict[str, Any]]:
        q_vec = self.vectorizer.transform([searchable_vector_text({"text": query})])
        if self.transformer is not None:
            q_vec = self.transformer.transform(q_vec)
        if self.normalizer is not None:
            q_vec = self.normalizer.transform(q_vec)

        scores = self.matrix @ q_vec.T
        if hasattr(scores, "toarray"):
            score_values = scores.toarray().ravel()
        else:
            score_values = scores.ravel()

        candidate_indices = []
        for idx, chunk in enumerate(self.chunks):
            if doc_id and chunk.get("doc_id") != doc_id:
                continue
            if topic and topic not in (chunk.get("topics") or []):
                continue
            score = float(score_values[idx])
            if score > 0:
                candidate_indices.append((idx, score))

        candidate_indices.sort(key=lambda row: (-row[1], str(self.chunks[row[0]]["chunk_id"])))
        results = []
        for idx, score in candidate_indices[:top_k]:
            chunk = self.chunks[idx]
            results.append(
                {
                    "chunk_id": chunk["chunk_id"],
                    "doc_id": chunk["doc_id"],
                    "topics": chunk.get("topics") or [],
                    "doc_role": chunk.get("doc_role"),
                    "score": score,
                    "retriever": self.method,
                }
            )
        return results


class SentenceTransformerVectorRetriever:
    def __init__(
        self,
        *,
        method: str,
        chunks: list[dict[str, Any]],
        matrix: Any,
        model: Any,
        config: E5BuildConfig,
        stats: VectorBuildStats,
    ) -> None:
        self.method = method
        self.chunks = chunks
        self.matrix = matrix
        self.model = model
        self.config = config
        self.stats = stats

    def search(
        self,
        query: str,
        *,
        top_k: int = 10,
        doc_id: str | None = None,
        topic: str | None = None,
    ) -> list[dict[str, Any]]:
        try:
            import numpy as np
        except ImportError as exc:  # pragma: no cover - depends on local environment
            raise RuntimeError("E5 search requires numpy. Install optional research dependencies.") from exc

        encoded = self.model.encode(
            [format_e5_query_text(query, self.config)],
            batch_size=1,
            normalize_embeddings=True,
            convert_to_numpy=True,
            show_progress_bar=False,
        )
        q_vec = np.asarray(encoded, dtype=np.float32)
        if q_vec.ndim == 2:
            q_vec = q_vec[0]

        score_values = self.matrix @ q_vec
        candidate_indices = []
        for idx, chunk in enumerate(self.chunks):
            if doc_id and chunk.get("doc_id") != doc_id:
                continue
            if topic and topic not in (chunk.get("topics") or []):
                continue
            score = float(score_values[idx])
            if np.isfinite(score):
                candidate_indices.append((idx, score))

        candidate_indices.sort(key=lambda row: (-row[1], str(self.chunks[row[0]]["chunk_id"])))
        results = []
        for idx, score in candidate_indices[:top_k]:
            chunk = self.chunks[idx]
            results.append(
                {
                    "chunk_id": chunk["chunk_id"],
                    "doc_id": chunk["doc_id"],
                    "topics": chunk.get("topics") or [],
                    "doc_role": chunk.get("doc_role"),
                    "score": score,
                    "retriever": self.method,
                }
            )
        return results


def searchable_vector_text(chunk: dict[str, Any]) -> str:
    path = chunk.get("article_path") or {}
    parts = [
        chunk.get("doc_id"),
        chunk.get("official_symbol"),
        chunk.get("title"),
        chunk.get("doc_role"),
        " ".join(chunk.get("topics") or []),
        " ".join(chunk.get("heading_chain") or []),
        " ".join(str(v) for v in path.values() if v),
        chunk.get("enriched_text") or chunk.get("text") or "",
    ]
    raw = " ".join(str(part) for part in parts if part)
    folded = strip_vietnamese_accents(raw)
    return f"{raw}\n{folded}"


def format_e5_passage_text(chunk: dict[str, Any], config: E5BuildConfig | None = None) -> str:
    effective_config = config or E5BuildConfig()
    return f"{effective_config.passage_prefix}{searchable_vector_text(chunk)}"


def format_e5_query_text(query: str, config: E5BuildConfig | None = None) -> str:
    effective_config = config or E5BuildConfig()
    return f"{effective_config.query_prefix}{query}"


def corpus_hash(chunks: list[dict[str, Any]]) -> str:
    digest = hashlib.sha256()
    for chunk in chunks:
        digest.update(str(chunk.get("chunk_id", "")).encode("utf-8"))
        digest.update(str(chunk.get("content_hash", "")).encode("utf-8"))
    return digest.hexdigest()[:16]


def e5_cache_key(chunks: list[dict[str, Any]], config: E5BuildConfig) -> str:
    payload = {
        "method": E5_METHOD,
        "model_name": config.model_name,
        "corpus_hash": corpus_hash(chunks),
        "max_seq_length": config.max_seq_length,
        "query_prefix": config.query_prefix,
        "passage_prefix": config.passage_prefix,
    }
    raw = json.dumps(payload, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()[:16]


def e5_cache_paths(chunks: list[dict[str, Any]], config: E5BuildConfig) -> tuple[Path, Path, str]:
    key = e5_cache_key(chunks, config)
    stem = f"{E5_METHOD}_{key}"
    return config.cache_dir / f"{stem}.npz", config.cache_dir / f"{stem}.json", key


def expected_e5_metadata(chunks: list[dict[str, Any]], config: E5BuildConfig, cache_key: str) -> dict[str, Any]:
    return {
        "method": E5_METHOD,
        "cache_key": cache_key,
        "model_name": config.model_name,
        "corpus_hash": corpus_hash(chunks),
        "max_seq_length": config.max_seq_length,
        "query_prefix": config.query_prefix,
        "passage_prefix": config.passage_prefix,
        "chunk_count": len(chunks),
        "chunk_ids": [str(chunk.get("chunk_id", "")) for chunk in chunks],
        "content_hashes": [str(chunk.get("content_hash", "")) for chunk in chunks],
    }


def e5_metadata_matches(metadata: dict[str, Any], chunks: list[dict[str, Any]], config: E5BuildConfig, cache_key: str) -> bool:
    expected = expected_e5_metadata(chunks, config, cache_key)
    return all(metadata.get(key) == value for key, value in expected.items())


def build_sentence_transformer_retriever(
    chunks: list[dict[str, Any]],
    *,
    config: E5BuildConfig | None = None,
) -> SentenceTransformerVectorRetriever:
    effective_config = config or E5BuildConfig()
    try:
        import numpy as np
        from sentence_transformers import SentenceTransformer
    except ImportError as exc:  # pragma: no cover - depends on local environment
        raise RuntimeError(
            "E5 retrieval requires sentence-transformers, numpy, and torch. "
            "Install them with: py -3 -m pip install -r embedding/requirements.txt"
        ) from exc

    started = time.perf_counter()
    effective_config.cache_dir.mkdir(parents=True, exist_ok=True)
    embeddings_path, metadata_path, cache_key = e5_cache_paths(chunks, effective_config)

    model_kwargs: dict[str, Any] = {}
    if effective_config.device:
        model_kwargs["device"] = effective_config.device
    if effective_config.model_cache_dir is not None:
        effective_config.model_cache_dir.mkdir(parents=True, exist_ok=True)
        model_kwargs["cache_folder"] = str(effective_config.model_cache_dir)
    model_kwargs["local_files_only"] = effective_config.local_files_only
    model = SentenceTransformer(effective_config.model_name, **model_kwargs)
    model.max_seq_length = effective_config.max_seq_length

    cache_hit = False
    if not effective_config.force_rebuild and embeddings_path.exists() and metadata_path.exists():
        metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
        if e5_metadata_matches(metadata, chunks, effective_config, cache_key):
            with np.load(embeddings_path) as data:
                matrix = data["embeddings"].astype(np.float32, copy=False)
            cache_hit = True
        else:
            matrix = None
    else:
        matrix = None

    if matrix is None:
        texts = [format_e5_passage_text(chunk, effective_config) for chunk in chunks]
        encoded = model.encode(
            texts,
            batch_size=effective_config.batch_size,
            normalize_embeddings=True,
            convert_to_numpy=True,
            show_progress_bar=effective_config.show_progress_bar,
        )
        matrix = np.asarray(encoded, dtype=np.float32)
        np.savez_compressed(embeddings_path, embeddings=matrix)
        metadata = {
            **expected_e5_metadata(chunks, effective_config, cache_key),
            "vector_dim": int(matrix.shape[1]) if matrix.ndim == 2 else 0,
            "dtype": "float32",
            "cache_file": embeddings_path.name,
            "created_at_unix": time.time(),
        }
        metadata_path.write_text(json.dumps(metadata, ensure_ascii=False, indent=2, sort_keys=True), encoding="utf-8")

    disk_bytes = embeddings_path.stat().st_size
    if metadata_path.exists():
        disk_bytes += metadata_path.stat().st_size
    device = str(getattr(model, "device", effective_config.device or "auto"))
    stats = VectorBuildStats(
        method=E5_METHOD,
        vectorizer=f"SentenceTransformer({effective_config.model_name}, max_seq_length={effective_config.max_seq_length})",
        vector_dim=int(matrix.shape[1]) if matrix.ndim == 2 else 0,
        build_ms=(time.perf_counter() - started) * 1000,
        disk_bytes=disk_bytes,
        cache_hit=cache_hit,
        cache_path=str(embeddings_path),
        model_name=effective_config.model_name,
        device=device,
    )
    return SentenceTransformerVectorRetriever(
        method=E5_METHOD,
        chunks=chunks,
        matrix=matrix,
        model=model,
        config=effective_config,
        stats=stats,
    )


def build_vector_retriever(
    method: str,
    chunks: list[dict[str, Any]],
    *,
    e5_config: E5BuildConfig | None = None,
) -> VectorRetriever | SentenceTransformerVectorRetriever:
    if method == E5_METHOD:
        return build_sentence_transformer_retriever(chunks, config=e5_config)

    try:
        from sklearn.decomposition import TruncatedSVD
        from sklearn.feature_extraction.text import TfidfVectorizer
        from sklearn.preprocessing import Normalizer
    except ImportError as exc:  # pragma: no cover - depends on local environment
        raise RuntimeError(
            "Phase 3 local vector baseline requires scikit-learn. "
            "Install optional research dependencies before running this script."
        ) from exc

    texts = [searchable_vector_text(chunk) for chunk in chunks]
    started = time.perf_counter()
    if method == "tfidf_char":
        vectorizer = TfidfVectorizer(analyzer="char_wb", ngram_range=(3, 5), min_df=1, max_df=0.95, norm="l2")
        matrix = vectorizer.fit_transform(texts)
        stats = VectorBuildStats(
            method=method,
            vectorizer="TfidfVectorizer(char_wb, ngram_range=(3,5))",
            vector_dim=matrix.shape[1],
            build_ms=(time.perf_counter() - started) * 1000,
        )
        return VectorRetriever(method=method, chunks=chunks, matrix=matrix, vectorizer=vectorizer, stats=stats)
    if method == "tfidf_word":
        vectorizer = TfidfVectorizer(analyzer="word", ngram_range=(1, 2), min_df=1, max_df=0.95, norm="l2")
        matrix = vectorizer.fit_transform(texts)
        stats = VectorBuildStats(
            method=method,
            vectorizer="TfidfVectorizer(word, ngram_range=(1,2))",
            vector_dim=matrix.shape[1],
            build_ms=(time.perf_counter() - started) * 1000,
        )
        return VectorRetriever(method=method, chunks=chunks, matrix=matrix, vectorizer=vectorizer, stats=stats)
    if method == "lsa_char":
        vectorizer = TfidfVectorizer(analyzer="char_wb", ngram_range=(3, 5), min_df=1, max_df=0.95, norm="l2")
        sparse = vectorizer.fit_transform(texts)
        dim = max(2, min(256, sparse.shape[0] - 1, sparse.shape[1] - 1))
        transformer = TruncatedSVD(n_components=dim, random_state=42)
        dense = transformer.fit_transform(sparse)
        normalizer = Normalizer(copy=False)
        matrix = normalizer.fit_transform(dense)
        stats = VectorBuildStats(
            method=method,
            vectorizer=f"TfidfVectorizer(char_wb) + TruncatedSVD({dim})",
            vector_dim=dim,
            build_ms=(time.perf_counter() - started) * 1000,
        )
        return VectorRetriever(
            method=method,
            chunks=chunks,
            matrix=matrix,
            vectorizer=vectorizer,
            transformer=transformer,
            normalizer=normalizer,
            stats=stats,
        )
    raise ValueError(f"unknown vector method: {method}")


def vector_search_safe(
    retriever: VectorRetriever | SentenceTransformerVectorRetriever,
    query: str,
    *,
    top_k: int,
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    if looks_multihop(query):
        return retriever.search(expand_query(query), top_k=top_k), {"router": "multihop_no_filter_expanded"}
    doc_id = infer_doc_id(query)
    topic = infer_topic(query)
    results = retriever.search(query, top_k=top_k, doc_id=doc_id, topic=topic)
    filters: dict[str, Any] = {"router": "singlehop_filter", "doc_id": doc_id, "topic": topic}
    if not results and (doc_id or topic):
        filters["fallback"] = "full_corpus_empty_filter_result"
        results = retriever.search(query, top_k=top_k)
    return results, filters


def preserve_structural_bm25_hit(
    query: str,
    bm25_rows: list[dict[str, Any]],
    fused_rows: list[dict[str, Any]],
    *,
    top_k: int,
    chunks_by_id: dict[str, dict[str, Any]],
) -> tuple[list[dict[str, Any]], str | None]:
    """Reserve one BM25 hit only for an explicit legal address or class phrase."""
    folded = strip_vietnamese_accents(query).lower()
    articles = re.findall(r"\bdieu\s+(\d+)\b", folded)
    last_article = articles[-1] if articles else None
    classes = re.findall(r"\bhang\s+([a-z][0-9]?)\b", folded)
    class_phrase = f"hang {classes[-1]}" if classes else None
    anchor = None
    for row in bm25_rows[:top_k]:
        chunk_id = str(row["chunk_id"])
        chunk_text = strip_vietnamese_accents(
            str((chunks_by_id.get(chunk_id) or {}).get("text") or "")
        ).lower()
        if last_article and str(row.get("article") or "") == last_article:
            anchor = row
            break
        if class_phrase and re.search(
            rf"(?:^|\n)\s*[a-z]\)\s*{re.escape(class_phrase)}\s+cap\b",
            chunk_text,
        ):
            anchor = row
            break
    if anchor is None or any(row["chunk_id"] == anchor["chunk_id"] for row in fused_rows):
        return fused_rows, None
    return [*fused_rows[:top_k - 1], anchor], str(anchor["chunk_id"])


def expand_definition_children(
    query: str,
    rows: list[dict[str, Any]],
    *,
    top_k: int,
    chunks_by_id: dict[str, dict[str, Any]],
) -> tuple[list[dict[str, Any]], str | None]:
    folded = strip_vietnamese_accents(query).lower()
    if not any(hint in folded for hint in ("khai niem", "liet ke", "bao gom", "cau thanh")):
        return rows, None
    parent = None
    for row in rows:
        chunk = chunks_by_id.get(str(row["chunk_id"])) or {}
        path = chunk.get("article_path") or {}
        if path.get("article") and path.get("clause") is None and path.get("point") is None:
            parent = chunk
            break
    if parent is None:
        return rows, None
    parent_path = parent.get("article_path") or {}
    siblings = []
    for chunk in chunks_by_id.values():
        path = chunk.get("article_path") or {}
        if (chunk.get("doc_id") == parent.get("doc_id")
                and path.get("article") == parent_path.get("article")
                and path.get("clause") is not None
                and path.get("point") is None):
            siblings.append(chunk)
    siblings.sort(key=lambda chunk: str(chunk["chunk_id"]))
    seen = {str(row["chunk_id"]) for row in rows}
    additions = [{"score": 0.0, "chunk_id": chunk["chunk_id"], "doc_id": chunk["doc_id"],
                  "topics": chunk.get("topics") or [], "doc_role": chunk.get("doc_role"),
                  "retriever": "structural_child"}
                 for chunk in siblings if str(chunk["chunk_id"]) not in seen]
    if not additions:
        return rows, None
    parent_index = next(i for i, row in enumerate(rows)
                        if str(row["chunk_id"]) == str(parent["chunk_id"]))
    expanded = [*rows[:parent_index + 1], *additions, *rows[parent_index + 1:]][:top_k]
    return expanded, str(parent["chunk_id"])


def run_vector_variant(
    *,
    variant_name: str,
    case: dict[str, Any],
    bm25_index: dict[str, Any],
    retriever: VectorRetriever | SentenceTransformerVectorRetriever | None,
    top_k: int,
    chunks_by_id: dict[str, dict[str, Any]] | None = None,
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    query = case["query"]
    if variant_name == "bm25_safe_router":
        return search_variant(bm25_index, query, BM25_SAFE_ROUTER, top_k=top_k)
    if variant_name == "bm25_full":
        return search_variant(bm25_index, query, BM25_FULL, top_k=top_k)
    if retriever is None:
        raise ValueError(f"variant {variant_name} requires a vector retriever")
    if variant_name.startswith("hybrid_") and variant_name.endswith("_rrf"):
        bm25_variant = BM25_FULL if "_full_" in variant_name else BM25_SAFE_ROUTER
        bm25_rows, bm25_filters = search_variant(bm25_index, query, bm25_variant, top_k=top_k * 2)
        dense_rows = retriever.search(query, top_k=top_k * 2)
        bm25_weight = 2.0 if "_bm25_2x_rrf" in variant_name else 1.5 if "_bm25_1p5x_rrf" in variant_name else 1.0
        fused = rrf_merge([bm25_rows, dense_rows], top_k=top_k, weights=[bm25_weight, 1.0])
        filters = {"bm25": bm25_filters, "dense": "full_corpus", "bm25_weight": bm25_weight}
        if "_structural_anchor" in variant_name:
            fused, anchor = preserve_structural_bm25_hit(query, bm25_rows, fused, top_k=top_k,
                                                           chunks_by_id=chunks_by_id or {})
            filters["structural_anchor"] = anchor
        if "_structural_children" in variant_name:
            fused, parent = expand_definition_children(query, fused, top_k=top_k,
                                                        chunks_by_id=chunks_by_id or {})
            filters["structural_parent"] = parent
        return fused, filters
    if variant_name.startswith("hybrid_") and variant_name.endswith("_safe_router"):
        bm25_rows, bm25_filters = search_variant(bm25_index, query, BM25_SAFE_ROUTER, top_k=top_k * 2)
        dense_rows, dense_filters = vector_search_safe(retriever, query, top_k=top_k * 2)
        return rrf_merge([bm25_rows, dense_rows], top_k=top_k), {"bm25": bm25_filters, "dense": dense_filters}
    if variant_name.endswith("_safe_router"):
        return vector_search_safe(retriever, query, top_k=top_k)
    if variant_name.endswith("_doc_topic_filter"):
        doc_id = infer_doc_id(query)
        topic = infer_topic(query)
        results = retriever.search(query, top_k=top_k, doc_id=doc_id, topic=topic)
        filters: dict[str, Any] = {"doc_id": doc_id, "topic": topic}
        if not results and (doc_id or topic):
            filters["fallback"] = "full_corpus_empty_filter_result"
            results = retriever.search(query, top_k=top_k)
        return results, filters
    return retriever.search(query, top_k=top_k), {"vector": "full_corpus"}


def build_variants(methods: list[str]) -> list[tuple[str, str | None]]:
    variants: list[tuple[str, str | None]] = [("bm25_safe_router", None), ("bm25_full", None)]
    for method in methods:
        variants.extend(
            [
                (f"dense_{method}", method),
                (f"dense_{method}_doc_topic_filter", method),
                (f"dense_{method}_safe_router", method),
                (f"hybrid_bm25_{method}_rrf", method),
                (f"hybrid_bm25_full_{method}_rrf", method),
                (f"hybrid_bm25_full_{method}_structural_anchor_rrf", method),
                (f"hybrid_bm25_full_{method}_structural_anchor_structural_children_rrf", method),
                (f"hybrid_bm25_{method}_bm25_1p5x_rrf", method),
                (f"hybrid_bm25_{method}_bm25_2x_rrf", method),
                (f"hybrid_bm25_{method}_safe_router", method),
            ]
        )
    return variants


def run_ablation(
    *,
    chunks_path: Path,
    gold_paths: list[Path],
    methods: list[str],
    top_k: int,
    e5_config: E5BuildConfig | None = None,
) -> dict[str, Any]:
    chunks = load_jsonl(chunks_path)
    cases = load_gold_cases(gold_paths)
    chunk_ids = {chunk["chunk_id"] for chunk in chunks}
    missing = sorted({chunk_id for case in cases for chunk_id in case["relevant_chunk_ids"] if chunk_id not in chunk_ids})
    if missing:
        raise ValueError(f"gold set contains missing chunk ids: {missing[:10]}")

    bm25_index = build_bm25_index(chunks)
    chunks_by_id = {str(chunk["chunk_id"]): chunk for chunk in chunks}
    retrievers = {method: build_vector_retriever(method, chunks, e5_config=e5_config) for method in methods}
    variants = build_variants(methods)

    results: list[dict[str, Any]] = []
    for variant_name, method in variants:
        retriever = retrievers.get(method) if method else None
        for case in cases:
            started = time.perf_counter()
            rows, filters = run_vector_variant(
                variant_name=variant_name,
                case=case,
                bm25_index=bm25_index,
                retriever=retriever,
                top_k=top_k,
                chunks_by_id=chunks_by_id,
            )
            elapsed_ms = (time.perf_counter() - started) * 1000
            result = evaluate_case(case, rows, top_k=top_k, elapsed_ms=elapsed_ms, filters=filters)
            result["variant"] = variant_name
            result["method"] = method or "bm25"
            results.append(result)

    summary: dict[str, dict[str, Any]] = {}
    by_dataset: dict[str, dict[str, dict[str, Any]]] = {}
    by_category: dict[str, dict[str, dict[str, Any]]] = {}
    for variant_name, _method in variants:
        rows = [row for row in results if row["variant"] == variant_name]
        summary[variant_name] = summarize_results(rows)
        by_dataset[variant_name] = {}
        by_category[variant_name] = {}
        for dataset in sorted({row["dataset"] for row in rows}):
            by_dataset[variant_name][dataset] = summarize_results([row for row in rows if row["dataset"] == dataset])
        for category in sorted({row["category"] for row in rows}):
            by_category[variant_name][category] = summarize_results([row for row in rows if row["category"] == category])

    best_variant = max(
        summary,
        key=lambda name: (
            summary[name]["all_recall_at_10"],
            summary[name]["mean_relevant_chunk_recall_at_10"],
            summary[name]["mean_supporting_doc_recall_at_10"],
            summary[name]["mrr_at_10"],
            -summary[name]["latency_ms_avg"],
        ),
    )
    baseline_names = ("bm25_safe_router", "bm25_full")
    best_baseline = max(
        baseline_names,
        key=lambda name: (
            summary[name]["all_recall_at_10"],
            summary[name]["mean_relevant_chunk_recall_at_10"],
            summary[name]["mean_supporting_doc_recall_at_10"],
            summary[name]["mrr_at_10"],
            -summary[name]["latency_ms_avg"],
        ),
    )
    phase3_candidates = [name for name in summary if name not in baseline_names]
    best_phase3_candidate = max(
        phase3_candidates,
        key=lambda name: (
            summary[name]["all_recall_at_10"],
            summary[name]["mean_relevant_chunk_recall_at_10"],
            summary[name]["mean_supporting_doc_recall_at_10"],
            summary[name]["mrr_at_10"],
            -summary[name]["latency_ms_avg"],
        ),
    )
    baseline = summary[best_baseline]
    candidate = summary[best_phase3_candidate]
    gate = {
        "baseline_variant": best_baseline,
        "candidate_variant": best_phase3_candidate,
        "passes_all_recall_gate": candidate["all_recall_at_10"] > baseline["all_recall_at_10"],
        "passes_chunk_recall_gate": candidate["mean_relevant_chunk_recall_at_10"] > baseline["mean_relevant_chunk_recall_at_10"],
        "passes_doc_recall_gate": candidate["mean_supporting_doc_recall_at_10"] >= baseline["mean_supporting_doc_recall_at_10"],
        "passes_mrr_gate": candidate["mrr_at_10"] >= baseline["mrr_at_10"],
    }
    gate["phase3_passed"] = all(v for k, v in gate.items() if k.startswith("passes_"))
    return {
        "phase": "phase3_embedding_vector_hybrid",
        "chunks_path": str(chunks_path),
        "gold_paths": [str(path) for path in gold_paths],
        "methods": methods,
        "top_k": top_k,
        "chunk_count": len(chunks),
        "corpus_hash": corpus_hash(chunks),
        "case_count": len(cases),
        "build_stats": {method: retrievers[method].stats.__dict__ for method in methods},
        "variants": [{"name": name, "method": method or "bm25"} for name, method in variants],
        "best_variant": best_variant,
        "best_phase3_candidate": best_phase3_candidate,
        "gate": gate,
        "summary": summary,
        "by_dataset": by_dataset,
        "by_category": by_category,
        "results": results,
    }


def fmt(value: float) -> str:
    return f"{value:.3f}"


def write_report(report: dict[str, Any], out_dir: Path) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "phase3_embedding_vector_report.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2, sort_keys=True),
        encoding="utf-8",
    )
    write_summary(out_dir / "phase3_embedding_vector_summary.md", report)
    write_failures(out_dir / "phase3_embedding_vector_failures.md", report)
    write_csv(out_dir / "phase3_embedding_vector_cases.csv", report)


def write_summary(path: Path, report: dict[str, Any]) -> None:
    lines = [
        "# Phase 3 embedding/vector/hybrid summary",
        "",
        f"- Chunk count: `{report['chunk_count']}`",
        f"- Gold cases: `{report['case_count']}`",
        f"- Corpus hash: `{report['corpus_hash']}`",
        f"- Top-k: `{report['top_k']}`",
        f"- Best overall variant: `{report['best_variant']}`",
        f"- Best Phase 3 candidate: `{report['best_phase3_candidate']}`",
        f"- Phase 3 gate passed: `{report['gate']['phase3_passed']}`",
        "",
        "## Build Stats",
        "",
        "| Method | Vectorizer | Dim | Build ms |",
        "|---|---|---:|---:|",
    ]
    for method, stats in sorted(report["build_stats"].items()):
        lines.append(f"| `{method}` | `{stats['vectorizer']}` | {stats['vector_dim']} | {fmt(stats['build_ms'])} |")
    lines.extend(
        [
            "",
            "## Overall",
            "",
            "| Variant | Any Recall@10 | All Recall@10 | Mean Chunk Recall@10 | Doc Recall@10 | MRR@10 | Empty | Avg ms | P95 ms |",
            "|---|---:|---:|---:|---:|---:|---:|---:|---:|",
        ]
    )
    for variant, metrics in sorted(report["summary"].items()):
        lines.append(
            "| {variant} | {any} | {all} | {chunk} | {doc} | {mrr} | {empty} | {avg} | {p95} |".format(
                variant=f"`{variant}`",
                any=fmt(metrics["any_recall_at_10"]),
                all=fmt(metrics["all_recall_at_10"]),
                chunk=fmt(metrics["mean_relevant_chunk_recall_at_10"]),
                doc=fmt(metrics["mean_supporting_doc_recall_at_10"]),
                mrr=fmt(metrics["mrr_at_10"]),
                empty=fmt(metrics["empty_result_rate"]),
                avg=fmt(metrics["latency_ms_avg"]),
                p95=fmt(metrics["latency_ms_p95"]),
            )
        )
    lines.extend(["", "## By Dataset", ""])
    best_variant = report["best_variant"]
    lines.extend(
        [
            f"### {best_variant}",
            "",
            "| Dataset | Cases | All Recall@10 | Mean Chunk Recall@10 | Doc Recall@10 | MRR@10 |",
            "|---|---:|---:|---:|---:|---:|",
        ]
    )
    for dataset, metrics in sorted(report["by_dataset"][best_variant].items()):
        lines.append(
            f"| `{dataset}` | {metrics['cases']} | {fmt(metrics['all_recall_at_10'])} | {fmt(metrics['mean_relevant_chunk_recall_at_10'])} | {fmt(metrics['mean_supporting_doc_recall_at_10'])} | {fmt(metrics['mrr_at_10'])} |"
        )
    lines.extend(
        [
            "",
            "## Gate",
            "",
            "| Gate | Passed |",
            "|---|---:|",
        ]
    )
    for key, value in report["gate"].items():
        lines.append(f"| `{key}` | `{value}` |")
    decision_lines = [
        "",
        "## Decision",
        "",
        "- If `phase3_passed` is `true`, the best hybrid/vector variant is a candidate for the default retriever.",
        "- If `phase3_passed` is `false`, keep `bm25_safe_router` as the default and use this report to decide whether Phase 4 should focus on reranking, graph-guided retrieval, or better neural embeddings.",
    ]
    if E5_METHOD in report["methods"]:
        decision_lines.append("- E5-base is an optional neural candidate and does not change the default retriever unless it passes the gate.")
    else:
        decision_lines.append("- Local TF-IDF/LSA methods are vector baselines, not final neural embedding choices.")
    lines.extend(decision_lines)
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def write_failures(path: Path, report: dict[str, Any]) -> None:
    best = report["best_variant"]
    failures = [row for row in report["results"] if row["variant"] == best and not row["all_relevant_at_10"]]
    lines = ["# Phase 3 embedding/vector/hybrid failures", "", f"Best variant: `{best}`", ""]
    if not failures:
        lines.append("No failures for the best variant.")
    for row in failures:
        lines.extend(
            [
                f"## {row['dataset']}::{row['id']}",
                "",
                f"- Category: `{row['category']}`",
                f"- Query: `{row['query']}`",
                f"- Expected docs: `{', '.join(row['expected_doc_ids'])}`",
                f"- Relevant chunks: `{', '.join(row['relevant_chunk_ids'])}`",
                f"- Matched docs: `{', '.join(row['matched_doc_ids'])}`",
                f"- Matched chunks: `{', '.join(row['matched_chunk_ids'])}`",
                f"- Relevant chunk recall: `{row['relevant_chunk_recall_at_10']:.3f}`",
                "",
            ]
        )
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def write_csv(path: Path, report: dict[str, Any]) -> None:
    fieldnames = [
        "variant",
        "method",
        "dataset",
        "id",
        "category",
        "difficulty",
        "any_relevant_at_10",
        "all_relevant_at_10",
        "relevant_chunk_recall_at_10",
        "supporting_doc_recall_at_10",
        "rank",
        "latency_ms",
    ]
    with path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        for row in report["results"]:
            writer.writerow({field: row.get(field) for field in fieldnames})


def main(argv: list[str] | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description="Run Phase 3 vector and hybrid retrieval ablations.")
    parser.add_argument("--chunks", type=Path, default=Path("data/laws/chunks/corpus_v1_chunks.jsonl"))
    parser.add_argument("--gold", type=Path, nargs="*", default=DEFAULT_GOLD_PATHS)
    parser.add_argument("--methods", nargs="*", default=DEFAULT_METHODS)
    parser.add_argument("--out-dir", type=Path, default=Path("data/laws/eval/research"))
    parser.add_argument("--top-k", type=int, default=10)
    parser.add_argument("--e5-model", default=DEFAULT_E5_MODEL)
    parser.add_argument("--e5-cache-dir", type=Path, default=DEFAULT_E5_CACHE_DIR)
    parser.add_argument("--e5-model-cache-dir", type=Path, default=DEFAULT_E5_MODEL_CACHE_DIR)
    parser.add_argument("--e5-batch-size", type=int, default=DEFAULT_E5_BATCH_SIZE)
    parser.add_argument("--e5-max-seq-length", type=int, default=DEFAULT_E5_MAX_SEQ_LENGTH)
    parser.add_argument("--e5-device", default=None, help="Optional SentenceTransformer device, for example cuda or cpu.")
    parser.add_argument("--e5-local-files-only", action="store_true")
    parser.add_argument("--e5-force-rebuild", action="store_true")
    parser.add_argument("--e5-no-progress", action="store_true")
    args = parser.parse_args(argv)

    e5_config = E5BuildConfig(
        model_name=args.e5_model,
        cache_dir=args.e5_cache_dir,
        model_cache_dir=args.e5_model_cache_dir,
        batch_size=args.e5_batch_size,
        max_seq_length=args.e5_max_seq_length,
        device=args.e5_device,
        local_files_only=args.e5_local_files_only,
        force_rebuild=args.e5_force_rebuild,
        show_progress_bar=not args.e5_no_progress,
    )
    report = run_ablation(
        chunks_path=args.chunks,
        gold_paths=args.gold,
        methods=args.methods,
        top_k=args.top_k,
        e5_config=e5_config,
    )
    write_report(report, args.out_dir)
    print(
        json.dumps(
            {
                "case_count": report["case_count"],
                "methods": report["methods"],
                "best_variant": report["best_variant"],
                "best_phase3_candidate": report["best_phase3_candidate"],
                "gate": report["gate"],
                "summary": report["summary"],
                "out_dir": str(args.out_dir),
            },
            ensure_ascii=False,
            indent=2,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
