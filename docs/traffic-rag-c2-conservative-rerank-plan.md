# Traffic-RAG - Campaign C2 Conservative One-Chunk Rerank

Ngay lap: 2026-06-27.

## 1. Muc tieu

Sau khi C1 freeze research control moi, C2 chi duoc phep promote toi da mot
chunk tu rank 11..50 vao top-10 cho query co confidence cao.

Muc tieu la sua backlog Phase 4 con lai ma zero-regression va dat SLA.

## 1.1 Ket qua audit reset C2

C2 khong can viet lai algorithm. Cac thay doi bat buoc:

- Dependency doi sang `c1_research_control_recovery`.
- Moi baseline/gate dung frozen C1 research control.
- Production wiring/API khong phai entry condition.
- Hardware gate dung cung fingerprint voi C1; production-equivalent chi danh
  gia trong campaign integration sau.
- C2 van phai re-triage va khong duoc dung stale Phase 6/R45 backlog.

## 2. Entry Gate

C2 khong duoc bat dau neu:

- C1 chua co terminal decision.
- Research-control code/config/hash chua freeze.
- Chua rerun triage bang control moi.
- Triage path/config van tro vao Phase 6/R45 artifact cu.
- Backlog Phase 4 moi co duoi 2 actionable cases.
- Benchmark environment chua duoc ghi fingerprint.

R45 5-case backlog chi la evidence lich su. C2 phai freeze backlog moi sau C1.

## 3. Algorithm Contract

Moi candidate bat buoc:

1. Retrieve frozen C1 research control top-50.
2. Giu nguyen top-9 control chunks.
3. Xet toi da mot chunk rank 11..50.
4. Promote chi khi router confidence va score margin deu qua threshold.
5. Khong promote neu query validity/transition/multi-hop hoac confidence thap.
6. Stable tie-break theo control rank va `chunk_id`.
7. Log promoted chunk, replaced chunk, features, margin va reason.

Cam:

- Reorder toan bo top-10.
- Replace hon mot chunk.
- Case-ID/Gold-aware rules.
- Network/external API.
- Promote cross-encoder mac dinh.

## 4. Ngan sach

| Round | Muc dich | Max variants |
|---|---|---:|
| C2-R0 | Re-triage, candidate availability | 0 |
| C2-R1 | Deterministic one-chunk promotion | 3 |
| C2-R2 | Margin calibration; optional local cross-encoder | 2 |
| C2-R3 | Lock final candidate | 1 |
| C2-RF | Fresh holdout | 1 candidate, 1 run |

Tran:

- Toi da 3 improvement rounds.
- Toi da 6 variant evaluations.
- Toi da 1 cross-encoder variant, chi o R2.
- Toi da 1 fresh holdout run.
- Toi da 2 ngay ky thuat.

## 5. Backlog Gate

Sau C1, dong bang `N` Phase 4 cases:

- Expected support co trong control rank 11..50.
- Khong phai validity/graph/multi-hop issue.
- Gold/evaluator da review neu co nghi ngo.

Candidate gate:

- Fix hoan toan it nhat `max(2, ceil(0.60 * N))` cases.
- Neu `N < 2`, close C2 la `not_needed`; khong tao experiment.

## 6. Full Quality Gate

So voi frozen C1 research control:

- All Recall@10 >= control.
- Mean Chunk Recall@10 >= control.
- Supporting Doc Recall@10 >= control.
- MRR@10 >= control.
- Empty-result rate <= control.
- Zero case regression.
- Zero domain/category regression.
- Ordered rank 1-9 thay doi: 0 query.
- Unrouted output khac control: 0 query.
- So replacement top-10: <= 1/query.
- Candidate backlog gate dat.

Answer gate sau retrieval pass:

- Required fact recall >= frozen answer baseline.
- Citation recall/precision >= frozen answer baseline.
- Refusal accuracy >= frozen answer baseline.
- Forbidden claim/internal leak = 0.
- Failed cases giam it nhat 1.
- Khong answer case moi fail.

## 7. SLA va Cross-Encoder

SLA:

- P95 <= 250 ms.
- P95 <= 2x frozen C1 control.
- Cung benchmark hardware fingerprint voi frozen C1 control.

Cross-encoder chi la conditional candidate o C2-R2:

- Local, deterministic, offline.
- Model/hash/cache duoc ghi.
- Chi score bounded candidate set.
- Khong duoc mac dinh promote.
- Loai ngay neu fail SLA, full Gold, zero-regression hoac reproducibility.
- Khong download model trong benchmark/final run.

## 8. Round Checklist

### C2-R0 - Re-triage

- [ ] Rerun control top-50.
- [ ] Dong bang N cases va ranks.
- [ ] Tao triage artifact moi; cam dung stale Phase 6/R45 triage path.
- [ ] Loai Phase 5/Gold/evaluator cases.
- [ ] Ghi backlog hash.
- [ ] Tao per-case opportunity report.

### C2-R1 - Deterministic variants

Toi da 3 variants:

1. Phrase margin.
2. Location/doc/article margin.
3. Calibrated combined margin.

Checklist:

- [ ] Router confidence doc.
- [ ] Max one replacement test.
- [ ] Margin/tie-break test.
- [ ] No-route identity test: output bang control.
- [ ] Full dev/validation regression report.

### C2-R2 - Calibration

- [ ] Chon mot deterministic candidate.
- [ ] Toi da 2 configs/candidates.
- [ ] Chi tune threshold/margin tren validation.
- [ ] Cross-encoder optional chiem toi da 1 variant.
- [ ] Khong them strategy family khac.

### C2-R3 - Lock

- [ ] Mot candidate.
- [ ] Freeze threshold, model/config va hashes.
- [ ] Rerun retrieval + answer eval.
- [ ] Fail thi close, khong co R4.

### C2-RF - Holdout

- [ ] Chi mo neu R3 pass retrieval + answer + SLA.
- [ ] Fresh holdout chay mot lan.
- [ ] Zero-regression bat buoc.
- [ ] Full tests va terminal decision.

## 9. Kill Conditions

1. Hai rounds lien tiep khong sua them case hoac subset gain < 0.10.
2. Bat ky round nao co >0 regression va next round khong co mot mitigation duy nhat.
3. Candidate can replace >1 chunk.
4. Hai configs lien tiep fail SLA.
5. Cross-encoder khong reproducible/offline.
6. Het 3 rounds/6 variants.
7. Fresh holdout bi mo truoc final confirmation.

Terminal decisions:

- `promote_conservative_rerank`
- `keep_c1_control`
- `c2_not_needed`
- `benchmark_invalid`

## 10. Tests

Unit:

- Router confidence and exclusions.
- One replacement invariant.
- Candidate rank 11..50 only.
- Margin threshold boundary.
- Stable tie-break.
- No-route identity.
- Zero-regression gate.
- Split leakage and CI exit.
- Cross-encoder offline/cache/SLA guard neu dung.

Integration:

- Tiny top-50 promotion corpus.
- Frozen backlog benchmark.
- Retrieval-to-answer context/citation path.
- Artifact completeness.

Commands:

```powershell
py -3 -m pytest tests/test_phase4_targeted_rerank.py tests/test_c2_conservative_rerank.py -q
py -3 -m pytest -q
git diff --check
```

## 11. Logging Contract

Moi run:

- `run_manifest.json`
- `experiment_registry.jsonl`
- `hypothesis.md`
- `promotion_decisions.jsonl`
- `metrics.json`
- `cases.csv`
- `regressions.md`
- `latency.json`
- `ci_gate.json`
- `decision.md`
- append-only `campaign.log`

Moi promotion decision ghi:

- query hash, route/confidence;
- control top-10/top-50 ranks;
- promoted/replaced chunk IDs;
- scorer/features/margin/threshold;
- latency va fallback reason.

## 12. Done Criteria

- [ ] C1 dependency/frozen research control duoc ghi.
- [ ] Backlog moi duoc triage va hash.
- [ ] Khong vuot 3 rounds/6 variants.
- [ ] Branch pass hoac dung dung kill condition.
- [ ] Neu pass: retrieval, answer, SLA va fresh holdout gates dat.
- [ ] Full tests pass.
- [ ] Co terminal decision va known limitations.
- [ ] Khong mo Phase 6.x.
