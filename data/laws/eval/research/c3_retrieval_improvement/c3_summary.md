# C3 retrieval improvement summary

Status: `complete`

Decision: `c3_shortlist_candidate`

## Protocol discipline

- Dev/validation only for experiments.
- H1 frozen holdout was not used for tuning or candidate selection.
- C2 remains closed and unused.
- No runtime/default switch is authorized by this campaign.

## Root cause

- `H1-B036`: expected citation exists in full BM25 rank-depth at rank 15; likely needs same-article / correct-document chunk preservation.
- `H1-B008`: 2/3 expected chunks are outside full BM25 depth-50; likely needs better document/topic routing or query rewrite, not just rerank.

## Candidate shortlist

| Rank | Family | Variant | All R@10 | Chunk R@10 | Doc R@10 | MRR@10 | P95 ms | Regressions |
|---:|---|---|---:|---:|---:|---:|---:|---:|
| 1 | `targeted` | `routed_intent_rerank` | 0.678 | 0.734 | 0.828 | 0.630 | 73.8 | 0 |
| 2 | `targeted` | `bm25_top50_no_rerank` | 0.655 | 0.711 | 0.828 | 0.616 | 55.2 | 0 |
| 3 | `external` | `hybrid_bm25_tfidf_char_rrf` | 0.655 | 0.711 | 0.828 | 0.616 | 87.3 | 0 |
| 4 | `external` | `hybrid_bm25_tfidf_char_safe_router` | 0.655 | 0.711 | 0.828 | 0.616 | 88.9 | 0 |

## Non-shortlisted but informative

- `bm25_baseline` / `bm25_filter_rrf_full`: strongest aggregate quality, but caused pass-to-fail regressions vs control; not shortlist-safe without a guard.
- `graph_validity`: failed with new regressions and lower aggregate recall/MRR.
- `tfidf_char` / `lsa_char` local vector: no improvement over control; hybrid variants mostly tied control and add latency.

## Recommended next step

Open H3 / C3-final protocol for `routed_intent_rerank` only, with frozen config, independent/fresh holdout, and answer-gate only if retrieval gate passes.
