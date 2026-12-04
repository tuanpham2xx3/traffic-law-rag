"""Bounded generic retrieval correction for sanction/topic ambiguity.

Explicit source locks are retained. When a sanction question has only an
inferred non-sanction topic, search the whole pinned corpus instead of dropping
cross-topic evidence. There are no query IDs or target chunks in the rule.
"""
import copy
import hashlib
import json
import re
import unicodedata
from tools.data.all33_answer_units import ROOT, load_jsonl
from tools.data.train432_readiness_artifacts import snapshot, jsonl, encode
from tools.data.build_train432_independent_eval_pools import model_visible_prefix
from traffic_rag.runtime.retriever import infer_doc_id, infer_topic, expand_query
from traffic_corpus.chunking.bm25 import build_bm25_index, search
from tokenizers import Tokenizer

FLOW = ROOT / "reports/train432-ready-to-train-v1"
OUT = FLOW / "16-soft-topic-pools-v4"


def ambiguous_sanction(query: str) -> bool:
    folded = unicodedata.normalize("NFD", query).encode("ascii", "ignore").decode().lower()
    return infer_doc_id(query) is None and infer_topic(query) not in (None, "penalty_points") and re.search(r"\bphat\b", folded) is not None


def main() -> None:
    if OUT.exists():
        raise FileExistsError(OUT)
    prior_path = FLOW / "09-context-evaluation-pools-v3/pools.jsonl"
    corpus_path = FLOW / "08-context-corpus-v3/chunks.jsonl"
    tokenizer_path = ROOT / "reports/train332-colab-v2/tokenizer/tokenizer.json"
    corpus = load_jsonl(corpus_path)
    byid = {c["chunk_id"]: c for c in corpus}
    index = build_bm25_index(corpus, text_mode="enriched_text_lite")
    tokenizer = Tokenizer.from_file(str(tokenizer_path))
    result, changed = [], []
    for pool in load_jsonl(prior_path):
        if not ambiguous_sanction(pool["query"]):
            result.append(pool)
            continue
        row = copy.deepcopy(pool)
        hits = search(index, expand_query(row["query"], traffic_light=False), top_k=50)
        candidates = []
        for rank, hit in enumerate(hits, 1):
            source = byid[hit["chunk_id"]]
            text = str(source["text"]).strip()
            visible, tokens = model_visible_prefix(tokenizer, row["query"], text)
            candidates.append({"rank": rank, "chunk_id": source["chunk_id"], "doc_id": source["doc_id"], "source_id": source["source_id"], "source_file_sha256": source["source_file_sha256"], "source_doc_id": source.get("source_doc_id"), "article_path": source["article_path"], "heading_chain": source.get("heading_chain", []), "page_start": source.get("page_start"), "page_end": source.get("page_end"), "score": hit.get("score"), "bm25_rank": rank, "full_passage_sha256": hashlib.sha256(text.encode()).hexdigest(), "passage": visible, "passage_sha256": hashlib.sha256(visible.encode()).hexdigest(), "pair_tokens": tokens, "truncated_for_model": visible != text, "label_status": "PENDING_RELEVANCE_REVIEW"})
        if len(candidates) != 50:
            raise ValueError("soft_topic_pool_not50")
        row.update(candidates=candidates, retriever="Runtime BM25 query expansion with inferred-topic soft fallback", retrieval_fix="sanction_words_conflict_with_inferred_nonpenalty_topic", reranker_scoring=False)
        result.append(row)
        changed.append({"query_id": pool["query_id"], "inferred_topic": infer_topic(pool["query"]), "explicit_doc_lock": None})
    status = {"gate": "HOLD_SOFT_TOPIC_CHANGED_POOL_REVIEW", "queries": len(result), "changed_queries": len(changed), "unchanged_queries": len(result)-len(changed), "target_ids_in_rule": 0, "question_rewrites": 0, "model_scoring_runs": 0}
    snapshot(OUT, {"pools.jsonl": jsonl(result), "changed-queries.jsonl": jsonl(changed), "summary.json": encode(status)}, [prior_path, corpus_path, tokenizer_path, ROOT / "traffic_rag/runtime/retriever.py", ROOT / "traffic_corpus/chunking/bm25.py", __import__('pathlib').Path(__file__)])
    print(json.dumps(status, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
