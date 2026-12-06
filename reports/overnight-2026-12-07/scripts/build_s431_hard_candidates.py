"""Build strictly TRAIN431-only query-grouped candidate lists with BM25 hard candidates mined ONLY from S431 passages."""
from __future__ import annotations

import hashlib
import json
import math
import re
from collections import Counter, defaultdict
from pathlib import Path

from tokenizers import Tokenizer

BUNDLE = Path("reports/train431-learning-curve-v1/01-harness-preflight/bundle-v5")
OUT_DIR = Path("reports/overnight-2026-12-07/colab-p5/data")


def tokenize_vi(text: str) -> list[str]:
    return re.findall(r"[0-9a-zA-ZÀ-ỹ]+", text.lower())


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    train_rows = [
        json.loads(line)
        for line in (BUNDLE / "S431/train-pairs.jsonl").read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    assert len(train_rows) == 1349
    assert all(r.get("split") == "train" for r in train_rows)

    # Deduplicate unique S431 passages
    passages_by_sha: dict[str, dict] = {}
    queries: dict[str, dict] = {}
    for r in train_rows:
        psha = r["visible_passage_sha256"]
        if psha not in passages_by_sha:
            passages_by_sha[psha] = {
                "passage_sha256": psha,
                "passage": r["passage"],
                "doc_id": str(r.get("canonical_family", "")).split("::")[0],
                "canonical_family": str(r.get("canonical_family", "")),
            }
        qid = str(r["query_id"])
        if qid not in queries:
            queries[qid] = {
                "query_id": qid,
                "query": r["query"],
                "doc_id": str(r.get("canonical_family", "")).split("::")[0],
                "canonical_family": str(r.get("canonical_family", "")),
                "audited_pos": [],
                "audited_neg": [],
            }
        if float(r["label"]) == 1.0:
            queries[qid]["audited_pos"].append(r)
        else:
            queries[qid]["audited_neg"].append(r)

    assert len(queries) == 431
    assert all(len(q["audited_pos"]) == 1 for q in queries.values())

    # Build simple BM25 over the 456 unique S431 passages
    corpus_list = list(passages_by_sha.values())
    doc_tokens = [tokenize_vi(item["passage"]) for item in corpus_list]
    doc_tf = [Counter(toks) for toks in doc_tokens]
    doc_len = [len(toks) for toks in doc_tokens]
    avgdl = sum(doc_len) / len(doc_len)
    df: Counter[str] = Counter()
    for tf in doc_tf:
        for term in tf:
            df[term] += 1
    n_docs = len(corpus_list)
    k1, b = 1.5, 0.75

    def bm25_top(query_text: str, exclude_shas: set[str], target_doc: str, limit: int = 12) -> list[dict]:
        q_toks = tokenize_vi(query_text)
        scored: list[tuple[float, int]] = []
        for idx, tf in enumerate(doc_tf):
            psha = corpus_list[idx]["passage_sha256"]
            if psha in exclude_shas:
                continue
            score = 0.0
            dl = doc_len[idx]
            for term in q_toks:
                freq = tf.get(term, 0)
                if freq == 0:
                    continue
                idf = math.log(1.0 + (n_docs - df[term] + 0.5) / (df[term] + 0.5))
                denom = freq + k1 * (1.0 - b + b * dl / avgdl)
                score += idf * (freq * (k1 + 1.0)) / denom
            # Slight tie-break preference for same-doc hard candidates
            same_doc = 1 if corpus_list[idx]["doc_id"] == target_doc else 0
            scored.append((score + 0.25 * same_doc, idx))
        scored.sort(key=lambda x: -x[0])
        return [
            {
                "passage": corpus_list[idx]["passage"],
                "passage_sha256": corpus_list[idx]["passage_sha256"],
                "doc_id": corpus_list[idx]["doc_id"],
                "canonical_family": corpus_list[idx]["canonical_family"],
                "bm25_score": round(sc, 6),
                "source": "s431_bm25_candidate",
            }
            for sc, idx in scored[:limit]
        ]

    tok = Tokenizer.from_file(str(BUNDLE / "tokenizer/tokenizer.json"))
    tok.no_truncation()

    grouped_rows = []
    max_toks = 0
    truncated_count = 0
    for qid, q in queries.items():
        pos = q["audited_pos"][0]
        seen = {pos["visible_passage_sha256"]} | {n["visible_passage_sha256"] for n in q["audited_neg"]}
        candidates = [
            {
                "pair_id": pos["pair_id"],
                "passage": pos["passage"],
                "passage_sha256": pos["visible_passage_sha256"],
                "label": 1.0,
                "kind": "audited_positive",
                "doc_id": q["doc_id"],
            }
        ]
        for neg in q["audited_neg"]:
            candidates.append(
                {
                    "pair_id": neg["pair_id"],
                    "passage": neg["passage"],
                    "passage_sha256": neg["visible_passage_sha256"],
                    "label": 0.0,
                    "kind": "audited_negative",
                    "doc_id": str(neg.get("canonical_family", "")).split("::")[0],
                }
            )
        hard_cands = bm25_top(q["query"], seen, q["doc_id"], limit=12)
        for hc in hard_cands:
            candidates.append(
                {
                    "pair_id": "bm25::" + hashlib.sha256((qid + "\0" + hc["passage_sha256"]).encode("utf-8")).hexdigest()[:20],
                    "passage": hc["passage"],
                    "passage_sha256": hc["passage_sha256"],
                    "label": None,  # Unaudited; scored by teacher/base only, never forced to 0
                    "kind": "s431_bm25_candidate",
                    "doc_id": hc["doc_id"],
                    "bm25_score": hc["bm25_score"],
                }
            )
        for c in candidates:
            n_tok = len(tok.encode(q["query"], c["passage"]).ids)
            max_toks = max(max_toks, n_tok)
            if n_tok > 384:
                truncated_count += 1
        grouped_rows.append(
            {
                "query_id": qid,
                "query": q["query"],
                "doc_id": q["doc_id"],
                "canonical_family": q["canonical_family"],
                "candidates": candidates,
            }
        )

    out_path = OUT_DIR / "train431_grouped_15.jsonl"
    out_path.write_text(
        "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in grouped_rows),
        encoding="utf-8",
    )
    meta = {
        "schema": "train431-grouped-hard-candidates-v1",
        "query_count": len(grouped_rows),
        "total_candidates": sum(len(r["candidates"]) for r in grouped_rows),
        "unique_s431_passages": len(passages_by_sha),
        "max_pair_tokens": max_toks,
        "pairs_over_384_tokens": truncated_count,
        "validation_or_test_overlap": "ZERO_BY_CONSTRUCTION_S431_ONLY",
        "sha256": hashlib.sha256(out_path.read_bytes()).hexdigest(),
    }
    (OUT_DIR / "train431_grouped_15.meta.json").write_text(
        json.dumps(meta, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    print(json.dumps(meta, indent=2))


if __name__ == "__main__":
    main()
