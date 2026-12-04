# Fresh E2 retrieval: actual live v83 implementation

Measured on 2026-10-04 using the live Daytona Python package, exact live corpus and INT8 model. No generation/provider calls, deploy or serving restart. The experiment uses raw Gold question/date with `langgraph_scenario_candidate`, Top-50 pool → Top-20, batch 4, CPU 4 threads, 5-second fallback budget. It is not the complete production intake/context/answer pipeline.

Gold denominator: **90 original human-reviewed development questions; 87 answerable scored in both A/B arms; 3 refusal questions excluded only from retrieval relevance metrics**. All 90 have separate actual-ranked generation source packs. The raw result preserves target IDs only for evaluation; generation packs use a strict allowlist and contain no Gold labels/answers/required facts/target IDs.

## Fresh results, stable legal-location identity

| Metric | Same live retriever, neural reranker OFF | ONNX reranker ON |
| --- | ---: | ---: |
| Recall@10 | 81.03% | **88.51%** |
| Recall@20 | 86.40% | **89.46%** |
| MRR@10 | 0.6224 | **0.8471** |
| nDCG@10 | 0.6568 | **0.8443** |
| All-hit@10 | 68/87, 78.16% | **75/87, 86.21%** |
| All-hit@20 | 73/87, 83.91% | **77/87, 88.51%** |
| Sequential retrieval P50 | 40 ms | **842 ms** |
| Sequential retrieval P95 | 154 ms | **1,351 ms** |
| Applied / fallback | 0 / 0 | **87 / 0** |

Exact-ID metrics are also retained: reranker Recall@10 27.01%, Recall@20 27.97%, MRR@10 0.2556, nDCG@10 0.2557. The large exact-versus-stable difference is an alignment caveat, **not permission to replace Gold IDs or hide exact scores**.

The corrected nDCG assigns binary gain once per canonical legal unit at its original raw rank. Duplicates never move later ranks upward. Do not directly compare historical nDCG to this version without rescoring old raw ranks. No duplicate canonical unit happened to appear in this run's candidate Top-10, but the scorer now guards the general failure mode.

## Where the remaining misses are

Candidate Top-50 recall is **89.46%**, all-hit **77/87**; this is already the same all-hit as reranked Top-20. Better reranking alone cannot retrieve a source absent from the candidate pool.

Two missed questions include canonical Gold targets absent from this corpus ID inventory:

- `gqv2_ret_tt65_car_restore_points`: `TT-65-2024-BCA::dieu_6::khoan_4`.
- `gqv2_val_040_rental_driver_license_requirements`: `ND-168-2024::dieu_50::khoan_2::diem_d` and `diem_dd`.

These require a source/corpus/Gold **identity audit**; the result does not establish that the underlying legal text is absent or that OCR should be rewritten.

The other eight have expected canonical units in the corpus, but outside this route's Top-50:

- `gqv2_val_vehicle_registration_expired_exchange`
- `gqv2_mh_license_points_auto_restore_12_months`
- `gqv2_mh_online_new_vehicle_registration_conditions`
- `gqv2_new_dev_001_rental_driver_license`
- `gqv2_new_dev_006_inspection_any_center`
- `gqv2_new_dev_027_self_drive_rental_and_road_eligibility`
- `gqv2_val_029_license_validity_idp`
- `gqv2_val_038_zero_points_recovery_process`

Priorities: first audit the two identity mismatches, then compare a **separately frozen** BM25-safe candidate variant on exactly the same inputs. Never splice best-of ranks into the first actual-live source pack.

## Evidence and safeguards

- `result.json`: 87 raw pre/post rankings per arm, per-question exact/stable metrics, source/model/Gold/code/config pins.
- `generation-source-packs.json`: 90 original question IDs; 1,745 full admitted-source record occurrences, each checked against the original pinned corpus and exact body hash; no target/evaluation answer content.
- `manifest.json`: file hashes, verification facts and unresolved limits.
- `../retrieval-run-instructions.md`: commands, prerequisites, metric policy and code-parity risks.

The model is useful relative to its identical candidate generator, but this experiment **does not meet a claim of near-perfect corpus recall or full chatbot acceptance**. The result's `decision.promote=true` is only the numerical A/B helper suggestion; live settings were not changed. Historical 2026-10-03 BM25-safe numbers are not presented as this fresh live-route measurement.
