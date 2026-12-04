# Fresh E2 comparison: BM25-safe candidate generator

This **separately requested and frozen** second run changes only retriever variant to `bm25_safe_router`. It uses the same actual live Python package, 87 approved answerable Gold IDs, corpus/model/tokenizer, Top-50 pool, Top-20 output, 4-thread/4-batch CPU settings, 5-second reranker budget and corrected binary-gain metric policy as the first run. No generation/provider calls or serving configuration changes.

| Stable metric | Safe-router control, neural OFF | Safe-router + same ONNX |
| --- | ---: | ---: |
| Recall@10 | 78.35% | **93.87%** |
| Recall@20 | 84.10% | **95.21%** |
| MRR@10 | 0.6858 | **0.8822** |
| nDCG@10 | 0.6808 | **0.8729** |
| All-hit@10 | 64/87, 73.56% | **79/87, 90.80%** |
| All-hit@20 | 70/87, 80.46% | **81/87, 93.10%** |
| Retrieval P50 | 146 ms | **1,075 ms** |
| Retrieval P95 | 232 ms | **1,515 ms** |
| Applied / fallback | 0 / 0 | **87 / 0** |

Exact-ID reranker scores remain low: Recall@10 26.63%, Recall@20 27.97%, MRR@10 0.2460, nDCG@10 0.2445. Retain these alongside stable scores; do not assume stable normalization resolves all source identity/validity ambiguity.

## Comparison with first actual-live default route

| Reranked metric | First: `langgraph_scenario_candidate` | Second: `bm25_safe_router` |
| --- | ---: | ---: |
| Recall@10 | 88.51% | **93.87%** |
| Recall@20 | 89.46% | **95.21%** |
| MRR@10 | 0.8471 | **0.8822** |
| nDCG@10 | 0.8443 | **0.8729** |
| All-hit@20 | 77/87 | **81/87** |
| P95 | **1,351 ms** | 1,515 ms |

The safe-router candidate variant performs better on this **raw-query development benchmark**, with a modest extra sequential retrieval latency. This does not establish that production LangGraph or Gemini intake is worse: the full production route includes aspect decomposition, context and source selection not reproduced by direct `RuntimeRetriever.retrieve(question)`.

Candidate-pool Recall@50 = **95.21%**, all-hit = **81/87**, exactly the same all-hit as reranked Top-20. Six remaining candidate misses:

- `gqv2_ret_tt65_car_restore_points`
- `gqv2_mh_license_points_auto_restore_12_months`
- `gqv2_mh_online_new_vehicle_registration_conditions`
- `gqv2_new_dev_027_self_drive_rental_and_road_eligibility`
- `gqv2_val_040_rental_driver_license_requirements`
- `gqv2_val_047_old_training_transition`

Two are the same missing-canonical-target identity cases described in the first run (TT65 clause 4; ND168 Article 50 points d/dd). Others need candidate-generation diagnostics. A stronger reranker cannot recover absent pool evidence.

Keep **both** independent runs intact. The first 90 actual-live generation source packs remain frozen and are used for the next shadow generation experiment; no question-wise best-of splice or retrospective substitution. `result.json` contains all per-question ranks and actual input/code/config hashes; `manifest.json` pins the artifact and scope. Historical 2026-10-03 metrics remain historical, not relabeled as either fresh run.
