# Traffic-RAG - Phase 6.7: Partial-support context expansion for 11 remaining cases

Ngay cap nhat: 2026-06-26.

## 1. Decision

Tiep theo nen lam Phase 6.7: context packing/support expansion cho 11 case `partial_top10_support`.

Khong sang Phase 7 luc nay.

Ly do:

- Phase 6.6 da lam sach evaluator false positives: forbidden claim rate ve `0.000`.
- 11 case con lai khong phai prompt-only; moi case deu co mot phan support trong top-10 va thieu phan support con lai.
- Day la loi context packing/support expansion sau retrieval, khong nen sua bang cach inject expected citations tu Gold.

## 2. Current Evidence

Input chinh:

- `data/laws/eval/research/gold_v2_answer_phase6_6/answer_eval_report.json`
- `data/laws/eval/research/gold_v2_answer_phase6_6/triage_rerun/triage_report.json`
- `data/laws/eval/research/gold_v2_answer_phase6_6/triage_rerun/partial_top10_support.md`
- `data/laws/eval/research/gold_v2_answer_phase6_6/context_prompt_audit.md`

Phase 6.5 rerun after Phase 6.6:

| Final action | Failed cases |
|---|---:|
| `none` | 15 |
| `partial_top10_support` | 11 |
| `phase4_rerank_candidate` | 6 |
| `phase5_graph_validity_candidate` | 9 |

Answer eval:

| Metric | Value |
|---|---:|
| Required fact recall | 0.715 |
| Forbidden claim rate | 0.000 |
| Citation recall | 0.832 |
| Citation precision | 0.875 |
| Refusal accuracy | 0.875 |
| Internal term leak rate | 0.000 |

## 3. The 11 Cases

| Case | Missing support shape | Proposed expansion |
|---|---|---|
| `gqv2_mh_license_points_auto_restore_12_months` | sibling clause in same article; fact passes but citation missing | same-article previous/next clause closure |
| `gqv2_mh_motorbike_emission_over_5_years` | law-level support rank 19 plus TT-47 supports top-10 | rank-depth promotion for missed expected doc/hop |
| `gqv2_mh_tt79_transition_special_machinery_registration` | same-article transition clause rank 13 | same-article transition closure |
| `gqv2_new_dev_017_old_road_law_expiry` | effective-date clause absent from depth; exception clause top-10 | validity/effective-date article closure |
| `gqv2_val_034_old_b1_transition_exchange` | paired transition clause rank 16 | same-article transition closure |
| `gqv2_val_035_online_registration_vehicle_check` | general rule clause absent from depth; exception clause top-1 | same-article previous/next clause closure |
| `gqv2_val_037_alcohol_car_penalty_levels` | prohibition-law support rank 18 plus sanction supports top-10 | cross-doc law+sanction support expansion |
| `gqv2_val_039_effective_dates_law_exception` | general effective-date clause rank 13 plus exception top-10 | effective-date article closure |
| `gqv2_val_040_rental_driver_license_requirements` | adjacent point rank 14 | adjacent point closure |
| `gqv2_val_045_clean_vehicle_inspection_transition` | effective-date clause rank 20 plus transition top-1 | temporal transition+effective-date closure |
| `gqv2_val_047_old_training_transition` | effective-date clause absent from depth plus transition top-1 | validity/effective-date article closure |

## 4. Goal

Build a deterministic post-retrieval context expansion layer for research answer generation:

1. Start with BM25 top-10.
2. Add bounded support neighbors from the corpus using structural metadata.
3. Keep context citation sanitation strict: answer can cite only packed context.
4. Rerun answer generation/eval/triage.
5. Promote only if full Gold v2 improves without precision regression.

## 5. Non-goals

- Do not use `expected_citations` to decide which chunks to add during generation.
- Do not change Gold files.
- Do not promote production/default retrieval.
- Do not optimize only for the 11 cases by ID.
- Do not add unlimited article expansion that floods top-10 with noise.
- Do not change sealed test policy.

## 6. Proposed Implementation

Add a new research-only generator variant:

`deterministic_context_expanded_v1`

Likely files:

- `research/answer_generation.py`
- `tests/test_answer_generation.py`
- optional helper inside `research/answer_generation.py` first; extract only if it becomes large.

### 6.1. Context pack schema

Current response already has:

- `meta.retrieved_chunk_ids`
- `meta.context_preview`

Add for expanded variant:

- `meta.initial_retrieved_chunk_ids`
- `meta.expanded_chunk_ids`
- `meta.expansion_reasons`
- `meta.context_pack_policy`

Example:

```json
{
  "initial_retrieved_chunk_ids": ["...top10..."],
  "retrieved_chunk_ids": ["...packed context after expansion..."],
  "expanded_chunk_ids": ["LAW-TTATGTDB-2024::dieu_88::khoan_1::0618"],
  "expansion_reasons": {
    "LAW-TTATGTDB-2024::dieu_88::khoan_1::0618": "same_article_effective_date_neighbor"
  },
  "context_pack_policy": "structural_neighbors_v1"
}
```

### 6.2. Structural expansion rules

Rules should be generic and bounded.

| Rule | Trigger | Adds | Guard |
|---|---|---|---|
| `same_article_neighbor` | top-10 has a clause/point in an article | previous and next clause/point in same doc/article | max 2 per seed, max 6 total |
| `same_article_transition_closure` | domain starts `validity_` or reasoning `temporal`, and top-10 has Article 88/89/effective/transition chunk | sibling clauses in same article around seed | max 4 per article |
| `effective_date_closure` | question or top chunks mention effective date/date markers | general effective-date clause in same article/doc if structurally near | max 2 total |
| `law_sanction_bridge` | domain `sanctions` and top-10 has decree penalty chunks | add law prohibition chunk from rank-depth if same query rank <= 25 and different expected doc family is present | max 2, rank-depth only |
| `rank_depth_backfill` | partial support by document family, rank 11..20 has high BM25 candidate from a missing doc family | promote candidate after structural rules | max 3, never replace top factual support |

Important:

- Rules may inspect query, top-k chunks, doc_id, article_path, rank-depth candidates and chunk text.
- Rules must not inspect Gold expected citations during answer generation.

### 6.3. Packing order

Order should preserve retrieval salience but place support neighbors close to seed:

1. Original top-10 order.
2. Insert same-article neighbors immediately after their seed.
3. Append rank-depth backfill only after structural neighbors.
4. Deduplicate.
5. Cap packed context size, suggested max `14` or `16` chunks.

Initial experiment:

- `top_k = 10`
- `rank_depth = 50`
- `max_context_chunks = 16`
- `max_expanded_chunks = 6`

## 7. Implementation Checklist

### Step 1 - Inventory helpers

- [ ] Inspect chunk `article_path` fields for doc/article/clause/point consistency.
- [ ] Build `chunks_by_id`.
- [ ] Build per-doc/article ordered index from corpus order.
- [ ] Build function to find previous/next structural siblings.
- [ ] Build function to find rank-depth candidates without changing BM25.

Acceptance:

- Unit test can find sibling chunks for same article.
- No generation behavior changes for existing `deterministic_context_baseline`.

### Step 2 - Add context expansion policy

- [ ] Implement `expand_context_structural_neighbors_v1`.
- [ ] Add `rank_depth` and `max_context_chunks` args for expanded variant.
- [ ] Keep baseline variant unchanged.
- [ ] Record expansion metadata.

Acceptance:

- Expanded variant emits valid response schema.
- All citations remain within packed context.
- `meta.initial_retrieved_chunk_ids` remains the original BM25 top-10.

### Step 3 - Deterministic answer uses expanded context

- [ ] `build_answer` receives expanded retrieved set.
- [ ] `supported_facts` uses expanded context.
- [ ] Citation selection uses expanded context.
- [ ] Refusal behavior still refuses when no supported fact is found.

Acceptance:

- At least one known synthetic test shows fact/citation appears only after neighbor expansion.
- No citation outside `meta.retrieved_chunk_ids`.

### Step 4 - Full benchmark variant

Commands:

```powershell
py -3 -m traffic_eval.answer.generation `
  --gold evals/gold/dev.yaml evals/gold/validation.yaml evals/gold/test.yaml `
  --variant deterministic_context_expanded_v1 `
  --out data/laws/eval/research/gold_v2_answer_phase6_7/responses.jsonl `
  --top-k 10 `
  --rank-depth 50 `
  --max-context-chunks 16

py -3 -m traffic_eval.answer.eval `
  --gold evals/gold/dev.yaml evals/gold/validation.yaml evals/gold/test.yaml `
  --responses data/laws/eval/research/gold_v2_answer_phase6_7/responses.jsonl `
  --out data/laws/eval/research/gold_v2_answer_phase6_7/answer_eval_report.json

py -3 -m traffic_eval.answer.failure_triage `
  --gold evals/gold/dev.yaml evals/gold/validation.yaml evals/gold/test.yaml `
  --report data/laws/eval/research/gold_v2_answer_phase6_7/answer_eval_report.json `
  --chunks data/laws/chunks/corpus_v1_chunks.jsonl `
  --out-dir data/laws/eval/research/gold_v2_answer_phase6_7/triage_rerun `
  --top-k 10 `
  --rank-depth 50
```

### Step 5 - Tests

Focused tests:

```powershell
py -3 -m pytest tests/test_answer_generation.py tests/test_answer_failure_triage.py tests/test_gold_v2.py -q
```

Full tests:

```powershell
py -3 -m pytest -q
```

Add tests:

- [ ] `same_article_neighbor` adds adjacent sibling but not unrelated article.
- [ ] Expanded variant preserves original top-10 in metadata.
- [ ] Expanded variant citation sanitation allows expanded citations.
- [ ] Expanded variant does not change baseline variant.
- [ ] Context cap is enforced.

## 8. Evaluation Gates

| Gate | Pass condition |
|---|---|
| G1 No Gold leakage | Generation code does not use expected citations/facts to expand context |
| G2 Citation precision | Citation precision does not fall below Phase 6.6 `0.875` |
| G3 Forbidden rate | Forbidden claim rate remains `0.000` |
| G4 Internal leak | Internal term leak remains `0.000` |
| G5 Partial-support reduction | `partial_top10_support` failed cases decreases from 11 |
| G6 No broad regression | Total failed cases decreases from 41 or any increase is explained |
| G7 Tests | Focused and full pytest pass |

Promote to next decision only if G1-G7 pass.

## 9. Analysis Report Needed

Create:

`data/laws/eval/research/gold_v2_answer_phase6_7/partial_support_resolution.md`

For each of 11 cases:

- Initial top-10 support count.
- Expanded chunks added.
- Expansion reason.
- Whether missing fact fixed.
- Whether missing citation fixed.
- Whether case still fails.
- If still fails, next action:
  - `needs_more_context_expansion`
  - `phase4_rerank_candidate`
  - `phase5_graph_validity_candidate`
  - `gold_or_evaluator_review`

## 10. Rollback Rules

Reject expanded variant if:

- Citation precision drops below baseline.
- Forbidden claim rate rises above `0.000`.
- Expansion repeatedly pulls irrelevant same-article chunks.
- It improves the 11 cases but creates more failures elsewhere.
- It depends on case IDs or Gold expected citations.

## 11. Tracking Board

| ID | Work item | Owner | Status | Evidence |
|---|---|---|---|---|
| P6.7-01 | Build article/sibling index helper | Codex | Todo | tests |
| P6.7-02 | Implement `deterministic_context_expanded_v1` | Codex | Todo | `answer_generation.py` |
| P6.7-03 | Add expansion metadata schema | Codex | Todo | response JSONL |
| P6.7-04 | Add focused tests | Codex | Todo | pytest |
| P6.7-05 | Run full 120-case expanded benchmark | Codex | Todo | `gold_v2_answer_phase6_7/` |
| P6.7-06 | Rerun triage and compare against Phase 6.6 | Codex | Todo | triage summary |
| P6.7-07 | Write partial support resolution report | Codex | Todo | `partial_support_resolution.md` |
| P6.7-08 | Decide next step | Tuan/Codex | Todo | decision note |

## 12. Done Criteria

Phase 6.7 is done when:

- Expanded variant is implemented and tested.
- Full Gold v2 answer eval rerun exists.
- Phase 6.5 triage rerun exists.
- 11-case resolution report exists.
- Decision note says whether to:
  - keep iterating context expansion,
  - move selected failures to Phase 4/5,
  - or finally schedule Phase 7.

