# Traffic-RAG - Phase 4: Targeted rerank plan after Phase 6.5

Ngay cap nhat: 2026-06-26.

## 1. Muc tieu

Phase 4 targeted rerank xu ly nhom case ma expected citation da nam trong BM25 top-50 nhung khong vao top-10. Day la rerank dung nghia: can day chunk dung len cao hon, khong phai keo them relation/validity phuc tap.

Phase 4 nay la backlog sau Phase 5, vi Phase 6.5 cho thay Phase 5 la nhom actionable lon hon.

## 2. Candidate cases tu Phase 6.5

Nguon: `data/laws/eval/research/gold_v2_answer_phase6_triage/rerank_candidates.md`

| Case | Split | Domain | Reasoning | Expected rank | Van de |
|---|---|---|---|---:|---|
| `gqv2_ret_tt79_registration_recall_procedure` | dev | vehicle_registration | single_hop | 14 | expected chunk gan top-10 |
| `gqv2_ret_law_ttatgtdb_stop_vehicle_definition` | dev | traffic_rules | single_hop | 41 | dinh nghia dung xe bi rank thap |
| `gqv2_ret_law_ttatgtdb_priority_vehicles` | dev | traffic_rules | single_hop | 27 | danh sach xe uu tien bi rank thap |
| `gqv2_ret_law_duongbo_road_components` | dev | road_infrastructure | single_hop | 13 | dinh nghia duong bo bi rank thap |
| `gqv2_new_dev_010_road_infrastructure_components` | dev | road_infrastructure | single_hop | 18 | ket cau ha tang duong bo bi rank thap |
| `gqv2_slot_072` | test | traffic_rules | adversarial | 17 | dieu kien xe tham gia giao thong bi rank thap |

## 3. Pham vi

In scope:

- Benchmark rerank tren candidates BM25 top-50.
- So sanh zero-dependency rerank truoc: lexical overlap, phrase/location boost, field-aware score.
- Neu co dependency/model san sang, them neural reranker sau khi local baseline co report.
- Do full Gold v2, khong chi 6 case.
- Rerun Phase 6 answer eval neu retrieval cai thien.

Out of scope:

- Khong dung rerank de giai quyet validity/multi-hop/cross-ref.
- Khong promote production/default retriever trong task nay.
- Khong tune truc tiep tren test split lap lai; test split chi report decision.

## 4. Output moi can tao

| File/thu muc | Noi dung |
|---|---|
| `research/phase4_targeted_rerank.py` | Benchmark rerank variants |
| `tests/test_phase4_targeted_rerank.py` | Tests rerank scoring/ordering |
| `data/laws/eval/research/gold_v2_phase4_targeted_rerank/phase4_report.json` | Full report |
| `data/laws/eval/research/gold_v2_phase4_targeted_rerank/phase4_summary.md` | Summary |
| `data/laws/eval/research/gold_v2_phase4_targeted_rerank/phase4_cases.csv` | Per-case |
| `data/laws/eval/research/gold_v2_phase4_targeted_rerank/phase4_failures.md` | Failures |
| `data/laws/eval/research/gold_v2_phase4_targeted_rerank/decision.md` | Decision |

## 5. Variants can benchmark

| Variant | Mo ta |
|---|---|
| `bm25_baseline` | Current approved baseline |
| `bm25_top50_no_rerank` | Candidate pool only, no rerank, diagnostic |
| `lexical_overlap_rerank` | Rerank top50 by normalized query/chunk token overlap |
| `phrase_overlap_rerank` | Boost exact phrase/long n-gram overlap |
| `location_field_boost_rerank` | Boost doc/article/location matches inferred from query |
| `hybrid_lexical_location_rerank` | Combined local reranker |
| `neural_cross_encoder_rerank` | Optional only if model dependency accepted |

## 6. Metrics

Retrieval:

- Any Recall@10.
- All Recall@10.
- Mean relevant chunk recall@10.
- Supporting doc recall@10.
- MRR@10.
- Candidate subset success: number of 6 candidates fixed.
- Regression count: number of previously passing cases now failing.

Latency:

- Avg ms.
- P95 ms.
- Candidate pool size.

Answer rerun:

- Required fact recall.
- Citation recall/precision.
- Refusal accuracy.

## 7. Cac buoc trien khai

### Step 1 - Build targeted rerank harness

Checklist:

- [ ] Tao `research/phase4_targeted_rerank.py`.
- [ ] Reuse Gold v2 loader.
- [ ] Retrieve BM25 top-50.
- [ ] Apply rerank variants.
- [ ] Evaluate final top-10.

Acceptance:

- Command `--help` chay duoc.
- Baseline numbers khop voi existing BM25 report gan dung.

### Step 2 - Implement local rerankers

Checklist:

- [ ] Token overlap scorer.
- [ ] Phrase/n-gram overlap scorer.
- [ ] Location/doc hint scorer.
- [ ] Combined weighted scorer.
- [ ] Stable tie-break by BM25 rank/chunk_id.

Acceptance:

- Deterministic.
- No external dependency.
- Unit tests cover ordering and tie-breaks.

### Step 3 - Benchmark full Gold v2 and candidate subset

Checklist:

- [ ] Chay full 120 cases.
- [ ] Chay subset 6 rerank candidates.
- [ ] So sanh voi `bm25_baseline`.
- [ ] Report regressions.

Acceptance:

- Variant chi duoc xem la win neu fix candidate ma khong lam giam overall/khong tao regression dang ke.

Suggested command:

```powershell
py -3 -m traffic_eval.retrieval.phase4_targeted_rerank `
  --gold evals/gold/dev.yaml evals/gold/validation.yaml evals/gold/test.yaml `
  --chunks data/laws/chunks/corpus_v1_chunks.jsonl `
  --triage data/laws/eval/research/gold_v2_answer_phase6_triage/triage_report.json `
  --out-dir data/laws/eval/research/gold_v2_phase4_targeted_rerank `
  --candidate-k 50 `
  --top-k 10
```

### Step 4 - Optional neural rerank

Checklist:

- [ ] Chi lam neu local reranker khong du va dependency/model acceptable.
- [ ] Document model, cache, latency.
- [ ] Compare against local reranker.

Acceptance:

- Khong dua model dependency vao production neu chua co task rieng.

### Step 5 - Rerun Phase 6 answer eval if retrieval improves

Checklist:

- [ ] Generate responses voi best rerank context.
- [ ] Run answer_eval.
- [ ] Compare 6 candidate cases va overall.

Acceptance:

- Candidate answer/citation/refusal cai thien.
- Refusal cases khong bi lam xau.

### Step 6 - Tests

Checklist:

- [ ] Unit test token overlap score.
- [ ] Unit test phrase boost.
- [ ] Unit test location/doc boost.
- [ ] Unit test stable ordering.
- [ ] Integration smoke tiny gold/chunks.

Commands:

```powershell
py -3 -m pytest tests/test_phase4_targeted_rerank.py -q
py -3 -m pytest -q
```

## 8. Decision gates

| Gate | Yeu cau |
|---|---|
| Candidate fix | Fix duoc it nhat mot phan dang ke trong 6 case |
| No regression | Khong lam giam full Gold v2 metrics dang ke |
| Latency | Rerank top50 p95 chap nhan duoc |
| Simplicity | Local deterministic reranker duoc uu tien hon neural neu metric gan nhau |
| Tests | Full tests pass |
| Production | Khong doi production/default retriever |

## 9. Tracking board

| ID | Work item | Owner | Status | Evidence |
|---|---|---|---|---|
| P4-01 | Build rerank harness | Codex | Done | `--help` works |
| P4-02 | Implement local rerank scorers | Codex | Done | Unit tests |
| P4-03 | Benchmark full Gold v2 | Codex | Done | JSON/MD/CSV report |
| P4-04 | Benchmark 6 candidate subset | Codex | Done | Candidate table |
| P4-05 | Optional neural rerank | Codex | Skipped | Local deterministic benchmark failed full-set gate |
| P4-06 | Rerun answer eval if improved | Codex | Skipped | Retrieval gate failed; answer rerun would not be promoted |
| P4-07 | Add tests | Codex | Done | `103 passed` |
| P4-08 | Write decision note | Codex | Done | `decision.md` |

## 10. Done criteria

Phase 4 targeted xong khi:

- [x] Co command benchmark tai lap duoc.
- [x] Co report full Gold v2 va 6 candidate cases.
- [x] Co regression analysis.
- [x] Co decision ro: promote research variant, reject, or keep backlog.
- [x] Full tests pass.
- [x] Khong doi production/default retriever.

## 12. Ket qua trien khai 2026-06-26

Implemented:

- `research/phase4_targeted_rerank.py`
- `tests/test_phase4_targeted_rerank.py`

Commands da chay:

```powershell
py -3 -m traffic_eval.retrieval.phase4_targeted_rerank --gold evals/gold/dev.yaml evals/gold/validation.yaml evals/gold/test.yaml --chunks data/laws/chunks/corpus_v1_chunks.jsonl --triage data/laws/eval/research/gold_v2_answer_phase6_triage/triage_report.json --out-dir data/laws/eval/research/gold_v2_phase4_targeted_rerank --top-k 10 --candidate-k 50
py -3 -m pytest -q
```

Artifacts:

- `data/laws/eval/research/gold_v2_phase4_targeted_rerank/phase4_report.json`
- `data/laws/eval/research/gold_v2_phase4_targeted_rerank/phase4_summary.md`
- `data/laws/eval/research/gold_v2_phase4_targeted_rerank/phase4_cases.csv`
- `data/laws/eval/research/gold_v2_phase4_targeted_rerank/phase4_failures.md`
- `data/laws/eval/research/gold_v2_phase4_targeted_rerank/decision.md`

Result:

| Item | Value |
|---|---:|
| Gold retrieval cases | 105 |
| Phase 4 candidates | 6 |
| Best overall variant | `bm25_top50_no_rerank` |
| Best candidate variant | `phrase_overlap_rerank` |
| Phase 4 gate passed | `False` |
| Full tests | `103 passed` |

Candidate subset:

| Variant | All R@10 | Chunk R@10 | Doc R@10 | MRR@10 |
|---|---:|---:|---:|---:|
| `bm25_baseline` | 0.000 | 0.000 | 0.833 | 0.000 |
| `phrase_overlap_rerank` | 0.667 | 0.667 | 1.000 | 0.292 |

Overall regression:

| Variant | All R@10 | Chunk R@10 | Doc R@10 | MRR@10 |
|---|---:|---:|---:|---:|
| `bm25_baseline` | 0.752 | 0.808 | 0.971 | 0.673 |
| `phrase_overlap_rerank` | 0.724 | 0.786 | 0.976 | 0.655 |

Decision:

- Phase 4 targeted rerank fixes 4/6 candidate cases but regresses full Gold v2.
- Do not promote Phase 4 rerank variant.
- Keep `bm25_baseline`.
- Future rerank iteration should be route-gated or use a safer cross-encoder with a no-regression gate.

## 11. Thu tu voi Phase 5

Khuyen nghi:

1. Lam Phase 5 truoc vi co 9 confirmed candidates va rui ro phap ly cao.
2. Sau Phase 5, rerun Phase 6.5 hoac update triage.
3. Neu 6 rerank candidates van con, lam Phase 4 targeted.
4. Sau Phase 4, rerun Phase 6 answer eval.
