# Retrieval dev benchmark — reviewed Gold 150

Source: `../human_review_20260917_complete/human_reviewed_pilot.yaml` (150 human-approved cases). The derived `gold_retrieval.yaml` contains only 138 answerable cases. Twelve insufficient-context cases are excluded from retrieval recall and reserved for answer/abstention evaluation. `gold_retrieval.manifest.json` records source/corpus checksums and excluded IDs.

Corpus: `data/laws/workspace_v2/build/gold_audit_20260916/candidate/corpus_v1_chunks.jsonl` (5,088 chunks), the same corpus used to audit citations. E5 cache hit: `data/laws/workspace_v2/vectors/e5_base/`, model `intfloat/multilingual-e5-base`; no re-embedding or API call.

## Corrected result (top 10, strict exact chunk-ID relevance)

| Variant | Any relevant | All relevant | Mean relevant chunk recall | MRR | Avg latency |
| --- | ---: | ---: | ---: | ---: | ---: |
| BM25 safe router | 85.51% | 67.39% | 77.03% | 0.7446 | 51.4 ms |
| E5 full corpus | 92.03% | 66.67% | 80.18% | 0.7227 | 35.4 ms |
| BM25 + E5 RRF, full corpus | **94.20%** | **68.12%** | **82.79%** | **0.8071** | 86.8 ms |
| BM25 + E5 RRF, safe router | 85.51% | 64.49% | 76.75% | 0.7566 | 80.5 ms |

The RRF fusion helper previously overwrote the fused score with a source score. The first run in `e5_ablation/` is invalid for hybrid comparison. The corrected run is `e5_ablation_rrf_fix/`; regression test added. The corrected full-corpus RRF gains 15 any-hit cases and loses 3 compared with BM25. Eight answerable cases still have no exact expected citation in top 10. The regressions include `synthetic_b03a40c326f6`, `synthetic_19b00d491cee`, and `synthetic_8b5d4f593413` (two exhaustive lists and one amendment). Four exhaustive-list cases have 12–13 required citations, so all-recall@10 is mathematically impossible for those cases; report this metric alongside per-chunk recall rather than treating it as a standalone quality score.

Decision: **dev experiment passes the existing aggregate phase-3 gate, but do not promote yet**. Exact-citation all-recall remains 68.12%, and the three paired regressions need inspection/mitigation. These are retrieval metrics, not legal-answer correctness. The provisional 60-case holdout has not been run or tuned against.

## Follow-up triage and fair baseline

All 23 citations across the eight no-hit cases exist in the corpus. Three misses are caused by unsafe document/topic filtering (`synthetic_3126c6372de7`, `synthetic_cf0235c9ac21`, `synthetic_dcdbe04c33dc`); two are within-document ranking failures (`synthetic_ce3125f4759c`, `synthetic_c13761bbcf10`); the other three are BM25 hits displaced by equal-weight RRF. Raising BM25 weight globally to 1.5× or 2× drops any-hit to 86.23%, so that experiment is rejected. Phase-4 rerank/graph variants are slower and do not beat unfiltered BM25 on this dev set.

The earlier comparison used only `bm25_safe_router` as its lexical baseline. A fair rerun in `e5_ablation_full_bm25/` adds unfiltered BM25:

| Variant | Any relevant@10 | All relevant@10 | MRR@10 | Avg latency |
| --- | ---: | ---: | ---: | ---: |
| BM25 full corpus | 94.93% | **71.01%** | 0.7827 | 98.8 ms |
| BM25 full + E5 full RRF | **96.38%** | 69.57% | **0.8368** | 163.8 ms |

Full-corpus fusion gains four cases but loses two (`synthetic_19b00d491cee`, `synthetic_8b5d4f593413`) relative to unfiltered BM25. Five cases still have no exact citation hit. **No promotion:** BM25 full corpus is the current safest lexical reference; the candidate needs a generalizable clause/point-aware safeguard and an answer/citation evaluation before runtime integration. The existing aggregate gate fails against the stronger BM25 baseline, appropriately. Holdout remains untouched.

### Structural-anchor safeguard v2

`e5_ablation_structural_anchor_v2/` reserves at most one BM25 result when the user explicitly names a legal article or a licence-class definition. This is deliberately narrower than global BM25 weighting.

| Variant | Any relevant@10 | All relevant@10 | Mean chunk recall@10 | MRR@10 |
| --- | ---: | ---: | ---: | ---: |
| BM25 full corpus | 94.93% | **71.01%** | 83.31% | 0.7827 |
| BM25 full + E5 RRF | 96.38% | 69.57% | 85.21% | 0.8368 |
| BM25 full + E5 RRF + structural anchor | **97.83%** | 70.29% | **86.29%** | **0.8375** |

Paired result against BM25 full: four any-hit gains, **zero any-hit regressions**, three remaining misses. Deep-rank diagnosis:

- `synthetic_cf0235c9ac21`: expected definition is E5 rank 8 but fusion pushes it out; query-to-document alias routing previously selected the wrong law family.
- `synthetic_c13761bbcf10`: one expected definition is E5 rank 31 and BM25 top 100 misses both; this needs article/definition sibling expansion rather than more fusion weight.
- `synthetic_ce3125f4759c`: 12 list-item citations are scattered at BM25 ranks 37–99 and absent from E5 top 100; the question lacks a document/article anchor, so answering it safely requires an initial parent/heading retrieval followed by structural child expansion.

The candidate is suitable for the next **dev-only answer/citation experiment**, but remains unpromoted because all-relevant@10 is still below BM25 and three retrieval failures need evidence-pack handling. Runtime default remains unchanged and holdout remains untouched.

### Structural parent-to-children expansion

`e5_ablation_structural_children/` adds a narrow expansion for questions that explicitly ask for a definition or exhaustive list. When a retrieved article-level parent is found, its direct clause children are inserted after it; point-level descendants are not added implicitly.

| Variant | Any relevant@10 | All relevant@10 | Mean chunk recall@10 | MRR@10 |
| --- | ---: | ---: | ---: | ---: |
| BM25 full corpus | 94.93% | 71.01% | 83.31% | 0.7827 |
| Structural anchor | 97.83% | 70.29% | 86.29% | 0.8382 |
| Structural anchor + children | **99.28%** | **71.74%** | **87.74%** | **0.8398** |

The expansion gains `synthetic_c13761bbcf10` and `synthetic_cf0235c9ac21` over the anchor-only variant and causes **zero any-hit regressions**. The sole no-hit case is `synthetic_ce3125f4759c`: the current rule ranks the older ND-165 wording above the replacement text in ND-241. Do not hard-code a year/newer-document boost merely to obtain 100%; this requires an effective-date and amendment resolver. Also, this case has 12 expected point chunks, so complete recall is impossible at top 10. Retrieval is now frozen for the next dev-only answer/citation experiment; runtime and sealed holdout remain unchanged.

Reproduce from project root:

```powershell
py scripts/build_gold_scale_retrieval_view.py --gold data/laws/workspace_v2/eval/gold_scale_150/human_review_20260917_complete/human_reviewed_pilot.yaml --chunks data/laws/workspace_v2/build/gold_audit_20260916/candidate/corpus_v1_chunks.jsonl --out data/laws/workspace_v2/eval/gold_scale_150/retrieval_dev_138/gold_retrieval.yaml
py -m traffic_eval.retrieval.embedding_vector_ablation --gold data/laws/workspace_v2/eval/gold_scale_150/retrieval_dev_138/gold_retrieval.yaml --chunks data/laws/workspace_v2/build/gold_audit_20260916/candidate/corpus_v1_chunks.jsonl --methods e5_base --e5-cache-dir data/laws/workspace_v2/vectors/e5_base --e5-model-cache-dir .cache/huggingface --e5-local-files-only --e5-no-progress --top-k 10 --out-dir data/laws/workspace_v2/eval/gold_scale_150/retrieval_dev_138/e5_ablation_rrf_fix
```
