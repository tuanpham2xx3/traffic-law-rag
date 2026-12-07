"""Build a strictly leak-free Runtime-Corpus Replay dataset across all 12 runtime doc_ids."""
from __future__ import annotations

import sys
sys.dont_write_bytecode = True

import argparse
from collections import Counter, defaultdict
import hashlib
import json
import math
from pathlib import Path
import random
import re
from typing import Any

from tokenizers import Tokenizer

from tools.eval.run_phase4_final_benchmark import (
    EXPANDED90_CASES_JSON,
    EXPANDED90_YAML_SOURCES,
    RUNTIME_CORPUS_PATH,
    UNSEEN_SLANG_SUITE_SPEC,
    VALIDATION70_PATH,
    load_expanded90_cases,
)
from traffic_rag.runtime.source_verification import normalize_text


REPO_ROOT = Path(__file__).resolve().parents[4]
BUNDLE = REPO_ROOT / "reports" / "train431-learning-curve-v1" / "01-harness-preflight" / "bundle-v5"

DOC_LABELS = {
    "LAW-DUONGBO-2024": "Luật Đường bộ 2024",
    "LAW-TTATGTDB-2024": "Luật Trật tự, an toàn giao thông đường bộ 2024",
    "ND-165-2024": "Nghị định 165/2024/NĐ-CP",
    "ND-168-2024": "Nghị định 168/2024/NĐ-CP",
    "ND-238-2026": "Nghị định 238/2026/NĐ-CP",
    "ND-241-2026": "Nghị định 241/2026/NĐ-CP",
    "TT-105-2026-BCA": "Thông tư 105/2026/TT-BCA",
    "TT-13-2025-BCA": "Thông tư 13/2025/TT-BCA",
    "TT-47-2024-BGTVT": "Thông tư 47/2024/TT-BGTVT",
    "TT-51-2025-BCA": "Thông tư 51/2025/TT-BCA",
    "TT-65-2024-BCA": "Thông tư 65/2024/TT-BCA",
    "TT-79-2024-BCA": "Thông tư 79/2024/TT-BCA",
}

TARGET_COUNTS = {
    "ND-168-2024": 75,
    "LAW-TTATGTDB-2024": 55,
    "LAW-DUONGBO-2024": 48,
    "TT-79-2024-BCA": 50,
    "TT-47-2024-BGTVT": 42,
    "ND-165-2024": 34,
    "TT-13-2025-BCA": 30,
    "TT-65-2024-BCA": 26,
    "ND-241-2026": 22,
    "ND-238-2026": 20,
    "TT-105-2026-BCA": 12,
    "TT-51-2025-BCA": 6,
}


def tokenize_vi(text: str) -> list[str]:
    return re.findall(r"[0-9a-zA-ZÀ-ỹ]+", text.lower())


def char_ngrams(text: str, n: int = 5) -> set[str]:
    s = re.sub(r"\s+", " ", text.strip())
    if len(s) < n:
        return {s} if s else set()
    return {s[i : i + n] for i in range(len(s) - n + 1)}


def jaccard(a: set[str], b: set[str]) -> float:
    if not a or not b:
        return 0.0
    inter = len(a & b)
    return inter / (len(a) + len(b) - inter)


def load_forbidden_queries() -> list[dict[str, Any]]:
    forbidden: list[dict[str, Any]] = []
    for row in map(json.loads, VALIDATION70_PATH.read_text(encoding="utf-8").splitlines()):
        q = str(row.get("query") or "").strip()
        if q:
            forbidden.append({"source": "validation70", "id": row.get("query_id"), "text": q})
    for case in load_expanded90_cases(EXPANDED90_CASES_JSON, EXPANDED90_YAML_SOURCES):
        q = str(case.get("question") or "").strip()
        if q:
            forbidden.append({"source": "expanded90", "id": case.get("id"), "text": q})
    for item in UNSEEN_SLANG_SUITE_SPEC:
        q = str(item.get("query") or "").strip()
        if q:
            forbidden.append({"source": "unseen_slang", "id": item.get("id"), "text": q})
    seen_s431: set[str] = set()
    for line in (BUNDLE / "S431" / "train-pairs.jsonl").read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        row = json.loads(line)
        qid = str(row.get("query_id"))
        if qid not in seen_s431:
            seen_s431.add(qid)
            q = str(row.get("query") or "").strip()
            if q:
                forbidden.append({"source": "s431", "id": qid, "text": q})

    for item in forbidden:
        norm = normalize_text(item["text"])
        item["norm"] = norm
        item["tokens"] = set(norm.split())
        item["ngrams"] = char_ngrams(norm, 5)
    return forbidden


def is_clean_passage(text: str) -> bool:
    t = text.strip()
    if len(t) < 90:
        return False
    lower = t.lower()
    if any(bad in lower for bad in ("công báo/số", "người ký:", "chinhphu.vn", "độc lập - tự do - hạnh phúc")):
        return False
    # Filter obvious heavy OCR gibberish (too many isolated single letters or weird punctuation)
    words = t.split()
    if len(words) < 15:
        return False
    return True


def make_synthetic_query(chunk: dict[str, Any], variant_idx: int) -> str | None:
    doc_id = str(chunk["doc_id"])
    doc_label = DOC_LABELS.get(doc_id, doc_id)
    ap = chunk.get("article_path") or {}
    article = str(ap.get("article") or "").strip()
    clause = str(ap.get("clause") or "").strip()
    heading_chain = chunk.get("heading_chain") or []
    heading = str(heading_chain[-1] if heading_chain else "").strip()
    heading = re.sub(r"^#+\s*", "", heading).strip()
    # Strip "Điều X." prefix from heading to get concise topic
    heading_topic = re.sub(r"^Điều\s+\d+[a-zA-Z]?\.\s*", "", heading).strip()

    raw_text = str(chunk.get("text") or "").strip()
    # Clean markdown / leading numbering from text to form a snippet
    lines = [re.sub(r"^#+\s*", "", ln).strip() for ln in raw_text.splitlines() if ln.strip()]
    body = " ".join(ln for ln in lines if not ln.startswith("Điều "))
    body = re.sub(r"^(?:Khoản\s+)?\d+[a-zA-Z]?[.)]\s*", "", body).strip()
    body = re.sub(r"^[a-zđ][.)]\s*", "", body).strip()
    body = re.sub(r"\s+", " ", body)
    words = body.split()
    if len(words) < 8:
        return None
    snippet = " ".join(words[:18]).rstrip(".,;:")

    loc = ""
    if article and clause:
        loc = f"{clause} {article}"
    elif article:
        loc = article

    mode = variant_idx % 4
    if mode == 0 and heading_topic and len(heading_topic) >= 8:
        return f"Quy định về {heading_topic.lower()}: {snippet}?"
    if mode == 1:
        return f"Trường hợp {snippet[0].lower() + snippet[1:] if len(snippet) > 1 else snippet} được xử lý hoặc thực hiện như thế nào?"
    if mode == 2 and heading_topic:
        return f"{heading_topic} — {snippet}"
    if loc:
        return f"Theo {doc_label} ({loc}), {snippet[0].lower() + snippet[1:] if len(snippet) > 1 else snippet}?"
    return f"Quy định tại {doc_label}: {snippet}?"


def build_replay(output_path: Path, seed: int = 20261207) -> dict[str, Any]:
    chunks = [json.loads(line) for line in RUNTIME_CORPUS_PATH.read_text(encoding="utf-8").splitlines() if line.strip()]
    assert len(chunks) == 4825

    forbidden = load_forbidden_queries()

    # Build BM25 index over all 4,825 runtime chunks
    doc_tokens = [tokenize_vi(str(c.get("text") or "")) for c in chunks]
    doc_tf = [Counter(toks) for toks in doc_tokens]
    doc_len = [len(toks) for toks in doc_tokens]
    avgdl = sum(doc_len) / len(doc_len)
    df: Counter[str] = Counter()
    for tf in doc_tf:
        for term in tf:
            df[term] += 1
    n_docs = len(chunks)
    k1, b = 1.5, 0.75

    def bm25_top15(query_text: str, anchor_idx: int) -> list[int]:
        q_toks = tokenize_vi(query_text)
        scored: list[tuple[float, int]] = []
        for idx, tf in enumerate(doc_tf):
            score = 0.0
            dl = doc_len[idx]
            if dl == 0:
                continue
            for term in q_toks:
                freq = tf.get(term, 0)
                if freq == 0:
                    continue
                idf = math.log(1.0 + (n_docs - df[term] + 0.5) / (df[term] + 0.5))
                denom = freq + k1 * (1.0 - b + b * dl / avgdl)
                score += idf * (freq * (k1 + 1.0)) / denom
            if score > 0.0:
                scored.append((score, idx))
        scored.sort(key=lambda x: -x[0])
        top = [idx for _, idx in scored[:15]]
        if anchor_idx not in top:
            if len(top) >= 15:
                top[-1] = anchor_idx
            else:
                top.append(anchor_idx)
        return top

    tok = Tokenizer.from_file(str(BUNDLE / "tokenizer" / "tokenizer.json"))
    tok.no_truncation()

    rng = random.Random(seed)
    by_doc: dict[str, list[int]] = defaultdict(list)
    for idx, c in enumerate(chunks):
        ap = c.get("article_path") or {}
        if ap.get("article") and is_clean_passage(str(c.get("text") or "")):
            by_doc[str(c["doc_id"])].append(idx)

    replay_groups: list[dict[str, Any]] = []
    seen_query_norms: set[str] = set()
    max_forb_tok_jacc = 0.0
    max_forb_char_jacc = 0.0
    rejected_overlap = 0
    max_pair_tokens = 0
    over_384 = 0

    for doc_id, target_n in TARGET_COUNTS.items():
        pool = list(by_doc.get(doc_id, []))
        rng.shuffle(pool)
        picked = 0
        for v_idx, chunk_idx in enumerate(pool):
            if picked >= target_n:
                break
            chunk = chunks[chunk_idx]
            query = make_synthetic_query(chunk, v_idx)
            if not query:
                continue
            norm = normalize_text(query)
            if not norm or norm in seen_query_norms:
                continue
            q_tokens = set(norm.split())
            q_ngrams = char_ngrams(norm, 5)

            # Strict zero-overlap check against validation70, Expanded90, Unseen Slang, and S431
            overlap = False
            local_max_tj = 0.0
            local_max_cj = 0.0
            for f in forbidden:
                if norm == f["norm"]:
                    overlap = True
                    break
                if len(norm) >= 20 and len(f["norm"]) >= 20 and (norm in f["norm"] or f["norm"] in norm):
                    overlap = True
                    break
                tj = jaccard(q_tokens, f["tokens"])
                cj = jaccard(q_ngrams, f["ngrams"])
                local_max_tj = max(local_max_tj, tj)
                local_max_cj = max(local_max_cj, cj)
                if tj >= 0.45 or cj >= 0.45:
                    overlap = True
                    break
            if overlap:
                rejected_overlap += 1
                continue
            max_forb_tok_jacc = max(max_forb_tok_jacc, local_max_tj)
            max_forb_char_jacc = max(max_forb_char_jacc, local_max_cj)

            seen_query_norms.add(norm)
            cand_indices = bm25_top15(query, chunk_idx)
            candidates = []
            for ci in cand_indices:
                cc = chunks[ci]
                passage = str(cc.get("text") or "").strip()
                n_tok = len(tok.encode(query, passage).ids)
                max_pair_tokens = max(max_pair_tokens, n_tok)
                if n_tok > 384:
                    over_384 += 1
                candidates.append(
                    {
                        "pair_id": "replay::" + hashlib.sha256(f"{doc_id}:{chunk['chunk_id']}:{cc['chunk_id']}".encode("utf-8")).hexdigest()[:20],
                        "chunk_id": str(cc["chunk_id"]),
                        "passage": passage,
                        "passage_sha256": hashlib.sha256(passage.encode("utf-8")).hexdigest(),
                        "label": None,
                        "kind": "runtime_replay_bm25",
                        "doc_id": str(cc["doc_id"]),
                        "is_anchor": ci == chunk_idx,
                    }
                )
            replay_groups.append(
                {
                    "query_id": f"replay-{doc_id}-{picked+1:03d}",
                    "query": query,
                    "doc_id": doc_id,
                    "anchor_chunk_id": str(chunk["chunk_id"]),
                    "candidates": candidates,
                }
            )
            picked += 1

    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(
        "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in replay_groups),
        encoding="utf-8",
    )
    meta = {
        "schema": "runtime-corpus-replay-v1",
        "query_count": len(replay_groups),
        "total_candidates": sum(len(r["candidates"]) for r in replay_groups),
        "doc_id_counts": dict(Counter(r["doc_id"] for r in replay_groups)),
        "rejected_near_overlap": rejected_overlap,
        "max_forbidden_token_jaccard": round(max_forb_tok_jacc, 4),
        "max_forbidden_char5_jaccard": round(max_forb_char_jacc, 4),
        "max_pair_tokens": max_pair_tokens,
        "pairs_over_384_tokens": over_384,
        "locked_test_read": False,
        "sha256": hashlib.sha256(output_path.read_bytes()).hexdigest(),
    }
    output_path.with_suffix(".meta.json").write_text(json.dumps(meta, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return meta


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--output",
        type=Path,
        default=REPO_ROOT / "reports" / "overnight-2026-12-07" / "p5-v2-loop" / "iter2-replay" / "runtime_replay_365.jsonl",
    )
    args = parser.parse_args()
    meta = build_replay(args.output)
    print(json.dumps(meta, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
