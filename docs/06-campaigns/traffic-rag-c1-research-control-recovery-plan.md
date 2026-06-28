# Traffic-RAG - Campaign C1 Research-Control Recovery

Ngay lap: 2026-06-27.

## 1. Muc tieu

Phuc hoi hoac thay the `bm25_safe_router` de research runtime control khong con
thua `bm25_baseline` ve chat luong retrieval, trong khi van dat benchmark SLA.

Campaign nay sua retrieval library/router/fallback, khong lam rerank va khong
lam graph expansion. Khong yeu cau FastAPI, app hoac deployed production runtime.
C2 bi khoa cho den khi C1 co terminal decision va frozen research control.

Plan nay supersede C1 production-wiring plan va restart campaign tu `C1-R0`.
Audit wiring cu van duoc giu lam evidence kien truc, nhung khong con la entry
gate hay kill condition.

## 2. Evidence hien tai

Round 0 R45 tren 87 case dev + validation:

| Metric | `bm25_safe_router` | `bm25_baseline` | Gap |
|---|---:|---:|---:|
| All Recall@10 | 0.655 | 0.736 | -0.081 |
| Mean Chunk Recall@10 | 0.711 | 0.803 | -0.092 |
| Supporting Doc Recall@10 | 0.828 | 0.977 | -0.149 |
| MRR@10 | 0.616 | 0.666 | -0.050 |
| P95 | 53.675 ms | 68.908 ms | baseline van trong SLA |

Root cause uu tien: `search_variant(... safe_router=True)` ap doc/topic filter va
chi fallback khi result rong. Mot filter co result nhung sai/khong du support se
khong fallback.

## 3. Scope

In scope:

- Audit `infer_doc_id`, `infer_topic`, `looks_multihop`.
- Do router coverage, confusion va case-level loss so voi BM25.
- Them confidence va fallback khi filter co rui ro, khong chi khi empty.
- Giu deterministic, local, offline.
- Benchmark dev/validation va fresh holdout theo split policy.

Out of scope:

- Reranker, cross-encoder, graph/validity expansion.
- Sua Gold/evaluator khong qua owner review.
- Tune tren legacy test hay fresh holdout.
- Mo Phase 6.x.
- Production API/app integration; phan nay la campaign rieng sau C1/C2.

## 4. Entry Preconditions

- [ ] Workflow YAML parse thanh cong.
- [ ] `git diff --check` sach.
- [ ] Input hashes, git state, Python/dependencies va hardware fingerprint duoc ghi.
- [ ] Dev/validation khong load legacy test.
- [ ] Control snapshot cua `bm25_safe_router` va reference `bm25_baseline` tai lap trong tolerance 0.001.
- [ ] Benchmark environment duoc fingerprint va giu co dinh giua cac variants.
- [ ] Xac nhan `traffic_eval.retrieval.ablation.search_variant` la runtime dich cua C1.

## 5. Ngan sach

| Round | Muc dich | Max variants |
|---|---|---:|
| C1-R0 | Freeze, router-loss audit | 0 |
| C1-R1 | Confidence/fallback policies | 3 |
| C1-R2 | Calibrate mot failure mode | 2 |
| C1-R3 | Lock final policy | 1 |
| C1-RF | Fresh holdout confirmation | 1 candidate, 1 run |

Tran campaign:

- Toi da 3 improvement rounds.
- Toi da 6 variant evaluations.
- Toi da 1 final candidate.
- Fresh holdout mo dung 1 lan.
- Toi da 2 ngay ky thuat hoac 3 rounds, dieu kien nao den truoc.

## 6. Exact Gates

### 6.1 Development/validation quality

Candidate phai dong thoi:

- All Recall@10 >= `bm25_baseline`.
- Mean Chunk Recall@10 >= `bm25_baseline`.
- Supporting Doc Recall@10 >= `bm25_baseline`.
- MRR@10 >= `bm25_baseline`.
- Empty-result rate <= `bm25_safe_router`.
- Khong case nao frozen `bm25_safe_router` pass ma candidate fail.
- Khong case nao `bm25_baseline` pass ma candidate fail.
- Khong domain/category nao mat hon 1 expected support so voi control.
- Ordered output va metric phai tai lap qua 3 repetitions.

Khong duoc dung aggregate gain de che case regression.

### 6.2 Router correctness

- Moi route decision co `route`, `signals`, `confidence`, `fallback_reason`.
- Low-confidence query phai fallback full BM25.
- Filtered result khong duoc xem la an toan chi vi non-empty.
- Router coverage, fallback coverage va loss matrix duoc report.
- Khong dung case ID, expected citations hay Gold labels luc runtime.

### 6.3 SLA

- P95 <= 250 ms.
- P95 <= 2x frozen research control tren cung environment.
- Benchmark tren cung mot hardware fingerprint; production-equivalent chi bat buoc o campaign integration sau.
- Avg latency, peak memory, cache state va warm/cold mode duoc report.

### 6.4 Final promotion

- Pass tat ca gate tren dev + validation.
- Threshold/policy da lock truoc khi mo holdout.
- Full answer eval phai dat:
  - required fact recall >= 0.748;
  - citation recall >= 0.874;
  - citation precision >= 0.892;
  - refusal accuracy >= 0.892;
  - forbidden claim/internal leak = 0;
  - failed cases < 33 va new failures = 0.
- Fresh holdout zero-regression va dat cac quality/SLA gate.
- Full tests pass.
- Gold/evaluator change, neu co, co independent owner approval.

## 7. Round Checklist

### C1-R0 - Router-loss audit

- [ ] Tao per-case diff `safe_router` vs `bm25_baseline`.
- [ ] Freeze research runtime entrypoint `traffic_eval.retrieval.ablation.search_variant`.
- [ ] Phan nhom: wrong doc, wrong topic, unsafe non-empty filter, multihop expansion, fallback miss.
- [ ] Report theo dataset/domain/category.
- [ ] Ghi top-10 IDs, route signals va expected-support loss.
- [ ] Freeze canonical metrics va hashes.

Output:

- `run_manifest.json`
- `router_loss_cases.csv`
- `router_confusion.json`
- `baseline_report.json`
- `hypothesis.md`
- `campaign.log`

### C1-R1 - Safe fallback policies

Toi da 3 variants:

1. `confidence_fallback`: filter chi khi doc/topic confidence cao.
2. `dual_path_guard`: chay filtered + full BM25, fallback neu score/support proxy yeu.
3. `rrf_guarded_router`: merge filtered/full nhung khong duoc lam mat control support.

Checklist:

- [ ] Stable deterministic ordering.
- [ ] Log route/fallback reason.
- [ ] Unit tests wrong hint, ambiguous hint, multihop, non-empty wrong filter.
- [ ] Full dev/validation report va per-case regressions.

### C1-R2 - One calibrated improvement

- [ ] Chon mot candidate tu R1.
- [ ] Chi sua mot failure mode.
- [ ] Toi da 2 threshold/config variants.
- [ ] Khong them strategy family moi.
- [ ] Chon threshold tren validation.

### C1-R3 - Final lock

- [ ] Toi da 1 candidate.
- [ ] Freeze code/config/hash.
- [ ] Re-run dev/validation.
- [ ] Khong tune tiep neu fail.

### C1-RF - Holdout

Chi chay neu R3 pass:

- [ ] Authorized owner khoa fresh holdout hash.
- [ ] Mo/chay dung mot lan.
- [ ] Run retrieval, SLA, regression va full tests.
- [ ] Ghi promote/keep-control decision.

## 8. Kill Conditions

Dung ngay khi:

1. Hai rounds lien tiep khong thu hep it nhat 25% aggregate gap toi BM25 reference.
2. Bat ky candidate nao co case regression ma vong tiep theo khong co mot mitigation duy nhat ro rang.
3. P95 > 250 ms hoac >2x control trong hai configs lien tiep.
4. Can hard-code Gold/case ID.
5. Baseline khong tai lap trong 0.001.
6. Het 3 rounds hoac 6 variants.

Terminal decisions:

- `promote_recovered_research_control`
- `replace_research_control_with_bm25_baseline`
- `keep_existing_research_control`
- `benchmark_invalid`

## 9. Tests

Unit:

- Router signal/confidence.
- Ambiguous doc/topic fallback.
- Non-empty wrong-filter fallback.
- Stable ordering/dedup.
- No test split leakage.
- Zero-regression gate.
- SLA gate and CI exit code.

Integration:

- Tiny corpus route/fallback matrix.
- Dev + validation canonical run.
- CLI artifact completeness.

Commands du kien:

```powershell
py -3 -m pytest tests/test_retrieval_eval.py tests/test_c1_safe_router_recovery.py -q
py -3 -m pytest -q
git diff --check
```

## 10. Logging Contract

Moi run bat buoc co:

- `run_manifest.json`: hashes, git, environment, command, config.
- `experiment_registry.jsonl`: run ID, parent, hypothesis, variants, outcome.
- `router_decisions.jsonl`: one row/query.
- `metrics.json`, `cases.csv`, `regressions.md`.
- `latency.json`: avg/P50/P95/max, warm/cold, hardware.
- `ci_gate.json`: machine-readable pass/fail.
- `decision.md`.
- Append-only `campaign.log`.

Thieu artifact thi run khong duoc tinh vao evidence.

## 11. Done Criteria

- [ ] R0 audit hoan tat.
- [ ] Branch pass hoac dung dung kill condition.
- [ ] Khong vuot 3 rounds/6 variants.
- [ ] Co terminal decision.
- [ ] Neu pass: fresh holdout va SLA da chay mot lan.
- [ ] Full tests pass.
- [ ] C2 chi duoc unlock khi C1 research-control decision/config/hash da freeze.
