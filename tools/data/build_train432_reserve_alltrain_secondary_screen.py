"""Run a secondary, full-catalog lexical alias screen for held TRAIN432 scopes.

This is candidate discovery only. It cannot approve source scopes or evaluation.
The original data, labels, splits, and authorization flags remain untouched.
"""
from __future__ import annotations

import hashlib
import json
from collections import defaultdict
from pathlib import Path

from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import linear_kernel

from tools.data.all33_answer_units import ROOT, load_jsonl, write_stage
from tools.data.build_train432_reserve_scope_exposure_screen import reserve_scopes
from tools.data.build_train432_train_exposure_screen import positive_candidates
from tools.data.build_train432_negative_exposure_screen import negative_candidates
from tools.data.train432_normalize_metadata import digest
from traffic_rag.runtime.onnx_reranker import OnnxCrossEncoderReranker

V3 = ROOT / "reports/train432-pretrain-v3"
BASE_SCREEN = V3 / "07-held-scope-exposure-screen-v1"
DISPOSITIONS = V3 / "07-held-scope-exposure-review-verification-e3334381366a/scope-dispositions.jsonl"
OUT = V3 / "11-reserve-alltrain-secondary-screen-v3"
MODEL = ROOT / "reports/train332-colab-v2/baseline/model-int8.onnx"
TOKENIZER = ROOT / "reports/train332-colab-v2/tokenizer"
TOP = 20


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def read_jsonl(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def main() -> None:
    if OUT.exists():
        raise FileExistsError(f"immutable_output_exists:{OUT}")
    dispositions = {row["scope_id"]: row for row in read_jsonl(DISPOSITIONS)}
    scopes = [s for s in reserve_scopes()
              if dispositions.get(s["scope_id"], {}).get("disposition") == "NO_SHORTLISTED_TRAIN_FACT_EXPOSURE"]
    if len(scopes) != 121:
        raise ValueError(f"expected_121_no_shortlist_scopes_got_{len(scopes)}")

    catalog = positive_candidates() + negative_candidates()
    if len({r["candidate_id"] for r in catalog}) != len(catalog):
        raise ValueError("duplicate_train_candidate_ids")
    by_text: dict[str, list[dict]] = defaultdict(list)
    for row in catalog:
        by_text[row["passage"]].append(row)
    passages = sorted(by_text, key=lambda s: sha(s.encode("utf-8")))
    ids_for_text = {text: sorted(r["candidate_id"] for r in by_text[text]) for text in passages}
    queries = [str(s["fact_quote"]).strip() for s in scopes]
    if any(not q for q in queries):
        raise ValueError("empty_scope_quote")

    # Independent lexical channel: word n-grams plus character n-grams. Scores are
    # similarity ranks only; no threshold is interpreted as a legal/semantic verdict.
    word = TfidfVectorizer(analyzer="word", ngram_range=(1, 2), token_pattern=r"(?u)\b\w+\b",
                           sublinear_tf=True, max_features=250_000, dtype="float32")
    char = TfidfVectorizer(analyzer="char_wb", ngram_range=(3, 5), sublinear_tf=True,
                           max_features=400_000, dtype="float32")
    texts = passages + queries
    w = word.fit_transform(texts)
    c = char.fit_transform(texts)
    w_docs, w_queries = w[:len(passages)], w[len(passages):]
    c_docs, c_queries = c[:len(passages)], c[len(passages):]
    reranker = OnnxCrossEncoderReranker(
        MODEL, tokenizer_dir=TOKENIZER, batch_size=24, max_length=384, intra_op_threads=4,
    )

    prior_packets = {p["scope_id"]: p for p in read_jsonl(BASE_SCREEN / "review-packets.jsonl")}
    packets = []
    for i, scope in enumerate(scopes):
        word_scores = linear_kernel(w_queries[i], w_docs).ravel()
        char_scores = linear_kernel(c_queries[i], c_docs).ravel()
        word_order = sorted(range(len(passages)), key=lambda j: (-float(word_scores[j]), sha(passages[j].encode("utf-8"))))[:TOP]
        char_order = sorted(range(len(passages)), key=lambda j: (-float(char_scores[j]), sha(passages[j].encode("utf-8"))))[:TOP]
        selected = sorted(set(word_order) | set(char_order),
                          key=lambda j: (min(word_order.index(j) + 1 if j in word_order else 10**9,
                                             char_order.index(j) + 1 if j in char_order else 10**9),
                                         sha(passages[j].encode("utf-8"))))
        rerank_scores = reranker.score(queries[i], [passages[j] for j in selected])
        rerank_order = sorted(range(len(selected)), key=lambda k: (-float(rerank_scores[k]), sha(passages[selected[k]].encode("utf-8"))))
        rerank_rank = {selected[k]: rank + 1 for rank, k in enumerate(rerank_order)}
        rerank_by_index = {selected[k]: float(rerank_scores[k]) for k in range(len(selected))}
        old = prior_packets.get(scope["scope_id"])
        old_ids = {c["candidate_id"] for c in (old or {}).get("candidates", [])}
        candidates = []
        for j in selected:
            text = passages[j]
            rows = by_text[text]
            candidates.append({
                "passage_sha256": sha(text.encode("utf-8")),
                "passage": text,
                "word_tfidf_rank": word_order.index(j) + 1 if j in word_order else None,
                "word_tfidf_cosine": round(float(word_scores[j]), 8),
                "char_tfidf_rank": char_order.index(j) + 1 if j in char_order else None,
                "char_tfidf_cosine": round(float(char_scores[j]), 8),
                "baseline_reranker_rank_within_secondary_candidates": rerank_rank[j],
                "baseline_reranker_score": round(rerank_by_index[j], 8),
                "candidate_pair_rows": len(rows),
                "candidate_refs": [{
                    "candidate_id": row["candidate_id"],
                    "candidate_type": "negative" if "train_label" in row else "positive",
                    "train_query_id": row.get("train_query_id"),
                    "canonical_family": row.get("canonical_family"),
                    "source": row.get("source"),
                    "seen_in_previous_human_shortlist": row["candidate_id"] in old_ids,
                } for row in rows],
            })
        packets.append({
            "scope_id": scope["scope_id"], "scope_digest": digest(scope),
            "instrument_id": scope.get("instrument_id"), "article": scope.get("article"),
            "component_id": scope.get("component_id"), "scope": scope,
            "scope_quote": scope["fact_quote"],
            "scope_quote_sha256": sha(scope["fact_quote"].encode("utf-8")),
            "candidate_texts_scored": len(passages),
            "train_pair_rows_scored": len(catalog),
            "selected_unique_passages": len(selected),
            "candidates": candidates,
        })

    summary = {
        "schema": "train432-reserve-alltrain-secondary-lexical-alias-screen-v1",
        "gate": "PASS_FULL_CATALOG_LEXICAL_SCREEN_PENDING_SCOPE_ADJUDICATION",
        "held_no_shortlist_scopes": len(scopes),
        "train_pair_rows_scored_per_scope": len(catalog),
        "unique_train_passage_texts_scored_per_scope": len(passages),
        "total_scope_passage_text_scores_per_channel": len(scopes) * len(passages),
        "channels": ["word TF-IDF unigram/bigram cosine", "character TF-IDF 3-5gram cosine",
                     "pinned baseline ONNX reranker over TF-IDF union shortlist"],
        "candidate_unique_passages_per_scope_per_channel": TOP,
        "baseline_reranker_pairs_scored": sum(len(p["candidates"]) for p in packets),
        "unique_passage_candidate_rows_emitted": sum(len(p["candidates"]) for p in packets),
        "candidate_pair_refs_emitted": sum(len(c["candidate_refs"]) for p in packets for c in p["candidates"]),
        "previous_human_shortlist_pair_refs_represented": sum(r["seen_in_previous_human_shortlist"] for p in packets for c in p["candidates"] for r in c["candidate_refs"]),
        "new_pair_refs_not_in_previous_shortlist": sum(not r["seen_in_previous_human_shortlist"] for p in packets for c in p["candidates"] for r in c["candidate_refs"]),
        "evaluation_authorized": False, "train_admitted": False,
        "model_training_authorized": False, "provider_calls": 0, "mutations_to_source_data": 0,
        "limitations": [
            "This adds two full-catalog lexical similarity channels; it is not a semantic judge.",
            "Candidate passage rows are grouped by exact passage text; every matching positive/negative pair ID is retained.",
            "Scores and ranks cannot prove no semantic alias exists outside the reviewed candidate list.",
            "Source authority, amendment/effect closure, component isolation, and legal validity remain separate gates.",
            "No scope disposition, question, label, split, or authorization is changed by this stage.",
        ],
    }
    inputs = [BASE_SCREEN / "review-packets.jsonl", BASE_SCREEN / "summary.json", DISPOSITIONS,
              V3 / "06-safe-training-data-v3/questions.jsonl", V3 / "06-safe-training-data-v3/train-pairs.jsonl",
              ROOT / "reports/train332-colab-v2/train_pairs.jsonl", ROOT / "reports/train332-colab-v2/manifest.json",
              MODEL, TOKENIZER / "tokenizer.json", Path(__file__)]
    write_stage(OUT, {"review-packets.jsonl": packets, "summary.json": summary},
                schema=summary["schema"], inputs=inputs, passed=True)
    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
