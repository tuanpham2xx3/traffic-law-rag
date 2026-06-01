"""Small zero-dependency BM25 baseline for chunk retrieval."""

from __future__ import annotations

import json
import math
import re
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any


TOKEN_RE = re.compile(r"[\wđĐ]+(?:-[\wđĐ]+)*", re.UNICODE)


def tokenize(text: str) -> list[str]:
    return [m.group(0).lower() for m in TOKEN_RE.finditer(text)]


def build_bm25_index(chunks: list[dict[str, Any]]) -> dict[str, Any]:
    docs = []
    df: dict[str, int] = defaultdict(int)
    term_freqs = []
    lengths = []
    for chunk in chunks:
        tokens = tokenize(str(chunk.get("enriched_text") or chunk.get("text") or ""))
        tf = Counter(tokens)
        term_freqs.append(dict(tf))
        lengths.append(len(tokens))
        for term in tf:
            df[term] += 1
        docs.append(
            {
                "chunk_id": chunk["chunk_id"],
                "doc_id": chunk["doc_id"],
                "topics": chunk.get("topics", []),
                "doc_role": chunk.get("doc_role"),
                "length": len(tokens),
            }
        )
    n_docs = len(docs)
    avgdl = sum(lengths) / n_docs if n_docs else 0.0
    idf = {term: math.log(1 + (n_docs - freq + 0.5) / (freq + 0.5)) for term, freq in df.items()}
    return {"doc_count": n_docs, "avgdl": avgdl, "documents": docs, "idf": idf, "tf": term_freqs}


def search(index: dict[str, Any], query: str, *, top_k: int = 10, doc_id: str | None = None, topic: str | None = None, doc_role: str | None = None) -> list[dict[str, Any]]:
    k1 = 1.5
    b = 0.75
    q_terms = tokenize(query)
    avgdl = float(index.get("avgdl") or 0.0) or 1.0
    idf = index.get("idf", {})
    results = []
    for i, doc in enumerate(index.get("documents", [])):
        if doc_id and doc.get("doc_id") != doc_id:
            continue
        if topic and topic not in (doc.get("topics") or []):
            continue
        if doc_role and doc.get("doc_role") != doc_role:
            continue
        tf = index.get("tf", [])[i]
        dl = float(doc.get("length") or 0.0)
        score = 0.0
        for term in q_terms:
            freq = float(tf.get(term, 0.0))
            if not freq:
                continue
            denom = freq + k1 * (1 - b + b * dl / avgdl)
            score += float(idf.get(term, 0.0)) * (freq * (k1 + 1) / denom)
        if score > 0:
            results.append({"score": score, **doc})
    results.sort(key=lambda r: (-r["score"], r["chunk_id"]))
    return results[:top_k]


def write_bm25(path: Path, index: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(index, ensure_ascii=False, indent=2, sort_keys=True), encoding="utf-8")
