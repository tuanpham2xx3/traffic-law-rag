# Traffic-RAG - Bounded Phase 4/5 Improvement Campaign

Ngay lap: 2026-06-27.

## 1. Quyet dinh dieu hanh

Day la campaign rieng de xu ly lai Phase 4 va Phase 5. Khong mo them Phase 6.x.

- Ten campaign: `R45 bounded improvement`.
- Baseline retrieval: `bm25_baseline`.
- Production promotion control: `bm25_safe_router`.
- `bm25_baseline` chi la research/reference control, khong duoc dung de promote.
- Baseline answer: `deterministic_context_expanded_v1` tu Phase 6.7.
- Benchmark chinh: Gold v2 approved, 120 cases; 105 cases retrieval-eligible.
- Backlog dong bang: 5 Phase 4 cases va 8 Phase 5 cases tu triage Phase 6.7.
- Toi da 3 vong cho Phase 4, 3 vong cho Phase 5, va 1 lan final confirmation.
- So variants toi da theo tung vong la 3, 2, 2; moi vong chi kiem tra mot gia thuyet chinh.
- Het ngan sach ma khong qua gate thi dong branch voi ket luan `not_promoted`.
- Khong tao Phase 6.8, 6.9 de tiep tuc sua retrieval.
- Final promotion chi dung fresh locked holdout; test cu da xem khong con la promotion gate.

## 2. Baseline va khoang cach hien tai

### 2.1 Retrieval baseline duoc phe duyet

| Metric | `bm25_baseline` | Phase 4 full candidate cu | Ket qua |
|---|---:|---:|---|
| All Recall@10 | 0.752 | 0.724 | Fail |
| Mean Chunk Recall@10 | 0.808 | 0.787 | Fail |
| Supporting Doc Recall@10 | 0.971 | 0.919 | Fail |
| MRR@10 | 0.673 | 0.595 | Fail |

Phase 4 targeted `phrase_overlap_rerank` da sua 4/6 case cu nhung lam giam full-set:

| Metric | Baseline trong run | Candidate |
|---|---:|---:|
| All Recall@10 | 0.752 | 0.724 |
| Chunk Recall@10 | 0.808 | 0.786 |
| Doc Recall@10 | 0.971 | 0.976 |
| MRR@10 | 0.673 | 0.655 |

Phase 5 `bm25_graph_validity_combo` co signal tren subset nhung regression rat lon:

| Metric | Baseline trong run | Candidate |
|---|---:|---:|
| All Recall@10 | 0.743 | 0.343 |
| Chunk Recall@10 | 0.802 | 0.384 |
| Doc Recall@10 | 0.933 | 0.881 |
| MRR@10 | 0.622 | 0.283 |

Chenh lech baseline giua cac report cu phai duoc xu ly o Round 0. Khong duoc so sanh/phe duyet khi baseline fingerprint va metric chua khop.

### 2.2 Answer baseline Phase 6.7

| Metric | Baseline |
|---|---:|
| Required fact recall | 0.748 |
| Citation recall | 0.874 |
| Citation precision | 0.892 |
| Refusal accuracy | 0.892 |
| Forbidden claim rate | 0.000 |
| Internal term leak rate | 0.000 |
| Failed cases | 33 |

## 3. Muc tieu va non-goals

### Muc tieu

1. Phase 4: day dung support dang o rank 11..50 vao top-10 ma khong pha cac case dang pass.
2. Phase 5: them validity/multi-hop support chi khi router co do tin cay cao.
3. Chon toi da mot retrieval candidate chung de rerun answer eval.
4. Dua ra mot quyet dinh ket thuc: `promote_candidate`, `keep_baseline`, hoac `blocked_by_external_requirement`.

### Khong lam

- Khong sua Gold de lam metric dep hon.
- Khong hard-code case ID, expected citation, required fact vao runtime.
- Khong tune lap lai tren test split.
- Khong dung subset win de promote.
- Khong mo GraphRAG/external graph hoac model moi trong cung campaign neu khong co phe duyet dependency rieng.
- Khong tiep tuc toi vong thu 4.

## 4. Governance benchmark

### Round 0 - Freeze truoc khi code

Checklist:

- [ ] Ghi SHA-256 cua 3 Gold files, corpus chunks, validity metadata va triage Phase 6.7.
- [ ] Dong bang danh sach 5 Phase 4 va 8 Phase 5 cases.
- [ ] Chay lai `bm25_baseline` bang mot harness duy nhat.
- [ ] Tach `research control` va `production control`; ghi ro control nao dung de promote.
- [ ] Sua harness de Round 0-3 khong load test split va khong chon candidate tren test.
- [ ] Bao dam Phase 5 khong ap validity override len control baseline.
- [ ] Gate fail phai tra exit code khac 0 trong che do CI.
- [ ] Giai thich moi sai lech baseline lon hon 0.001.
- [ ] Ghi Python version, dependency lock, CPU/GPU va command.
- [ ] Tao run manifest co git commit va dirty-worktree flag.

Split policy:

- `dev`: phan tich loi va phat trien rule/router.
- `validation`: chon variant va threshold.
- `legacy test`: contaminated evidence, chi dung tham khao va regression diagnostics.
- `fresh holdout`: do project/evaluator owner tao, khoa hash va chi mo mot lan trong final confirmation.
- Khong ai duoc tune dua tren tung case cua legacy test hay fresh holdout.

Gold/evaluator governance:

- Chi project owner hoac evaluator owner duoc phe duyet thay doi.
- Nguoi sua khong duoc tu phe duyet thay doi Gold/evaluator cua minh.
- Moi thay doi phai co reviewer identity, ly do, diff va hash moi trong manifest.

Neu khong the tao mot baseline tai lap, campaign dung o `benchmark_invalid`.

Repo hien tai chua dat cac dieu kien tren: hai script Phase 4/5 dang chon best
candidate tren tap Gold duoc truyen vao, va Phase 5 tao baseline sau khi ap
validity metadata. Day la blocker Round 0, khong phai mot vong cai tien.

## 5. Gate chinh xac

Tat ca gate duoi day la bat buoc, tru khi user phe duyet bang van ban mot trade-off cu the.

### 5.1 Retrieval promotion gate

Tren full Gold gate, so sanh voi production control `bm25_safe_router`:

| Gate | Yeu cau |
|---|---|
| All Recall@10 | >= baseline |
| Mean Chunk Recall@10 | >= baseline |
| Supporting Doc Recall@10 | >= baseline |
| MRR@10 | >= baseline |
| Empty-result rate | <= baseline |
| Previously passing -> failing | 0 case, khong co tolerance |

Subset gate:

| Branch | Yeu cau toi thieu |
|---|---|
| Phase 4, 5 cases | Them it nhat 3/5 case dat all expected support trong top-10 |
| Phase 5, 8 cases | Them it nhat 2/8 case dat all expected support, va mean chunk recall subset tang >= 0.20 |

Phase 5 noise gate:

- Trung binh khong qua 2 chunks them tren moi routed query.
- P95 khong qua 4 chunks them tren moi routed query.
- Moi expansion phai co typed edge, confidence va provenance.

Khong dat full-set gate thi subset gate khong co gia tri promote.

### 5.2 Answer promotion gate

Rerun full 120 cases voi candidate duy nhat da qua retrieval gate:

| Metric | Yeu cau |
|---|---|
| Required fact recall | >= 0.748 |
| Citation recall | >= 0.874 |
| Citation precision | >= 0.892 |
| Refusal accuracy | >= 0.892 |
| Forbidden claim rate | = 0 |
| Internal term leak rate | = 0 |
| Failed cases | < 33 |
| Phase 4/5 target answers fixed | >= 1 va khong tao failure moi |

### 5.3 Latency gate

Bat buoc:

- Avg retrieval latency phai duoc report.
- P95 retrieval latency <= 2.0x `bm25_safe_router` va <= 250 ms.
- Benchmark phai chay tren moi truong tuong duong production; khong dung may manh hon de pass gate.
- Memory peak va model/cache dependency phai duoc report.
- Manifest phai ghi fingerprint phan cung va cau hinh runtime de doi chieu.

## 6. Ngan sach va so vong toi da

| Branch | Vong | Muc dich | Gioi han |
|---|---|---|---|
| Chung | R0 | Freeze va reconcile baseline | 1 run package |
| Phase 4 | P4-R1 | Route-gated deterministic rerank | <= 3 variants |
| Phase 4 | P4-R2 | Mot cai tien scoring/routing dua tren failure R1 | <= 2 variants |
| Phase 4 | P4-R3 | Final Phase 4 candidate | <= 2 variants |
| Phase 5 | P5-R1 | High-confidence validity router | <= 3 variants |
| Phase 5 | P5-R2 | Typed relation expansion, budgeted replacement | <= 2 variants |
| Phase 5 | P5-R3 | Final Phase 5 candidate | <= 2 variants |
| Chung | RF | Combined retrieval + answer confirmation | 1 candidate, 1 test run |

Tong tran:

- Toi da 6 vong cai tien.
- Toi da 14 variant evaluations truoc final.
- Toi da 1 combined candidate.
- Toi da 1 lan final test evaluation.
- Moi branch toi da 2 ngay ky thuat hoac 3 vong, dieu kien nao den truoc thi dung.

## 7. Kill conditions va stop rules

Dung branch ngay khi mot trong cac dieu kien xay ra:

1. Hai vong lien tiep khong tang subset all-recall it nhat 0.10 hoac khong sua them case nao.
2. Mot vong lam full All Recall@10 hoac MRR@10 giam > 0.02.
3. Can hard-code case ID, expected citations hay Gold labels trong runtime.
4. Can thay corpus/Gold nhung chua co review rieng.
5. Khong tai lap duoc baseline trong tolerance 0.001.
6. Vuot latency gate ma khong co phuong an giam chi phi trong vong ke tiep.
7. Het 3 vong.

Khi dung:

- Ghi `not_promoted` va ly do.
- Giu `bm25_baseline`.
- Chuyen unresolved cases thanh known limitations.
- Khong mo Phase 6.x de tiep tuc cung mot gia thuyet.

## 8. Phase 4 execution

Gia thuyet uu tien: rerank chi nen kich hoat khi query router co do tin cay cao; cac query khac giu nguyen BM25 order.

### P4-R1

- Build feature/router khong dung Gold labels: definition intent, article/doc mention, legal phrase match.
- Rerank top-50 nhung chi thay toi da 3 vi tri trong top-10.
- Stable tie-break va log reason cho moi promoted chunk.
- Chay dev + validation; full metrics van phai report.

### P4-R2

- Chi sua mot failure mode tu R1.
- Uu tien calibrated lexical/location score deterministic.
- Cross-encoder khong phai candidate mac dinh va khong duoc mac dinh promote.
- Chi duoc benchmark cross-encoder khi deterministic, local, bounded-latency, khong external API va khong can network luc chay.
- Cross-encoder bi loai ngay neu P95 vuot 250 ms, vuot 2x production control, hoac fail bat ky full Gold gate nao.
- Cam tang candidate pool va doi scorer cung mot vong.

### P4-R3

- Lock threshold tren validation.
- Chon toi da 2 candidates.
- Khong xem/tune theo test.
- Candidate khong qua gate thi dong Phase 4.

## 9. Phase 5 execution

Gia thuyet uu tien: graph expansion cu that bai vi thay the top-10 qua manh; can route theo intent va replacement budget nho.

### P5-R1

- Router chi kich hoat cho temporal/validity/transition intent co confidence cao.
- Expansion chi them relation co type ro: effective date, transition, repeal/replace.
- Toi da 2 replacement trong top-10; seed top support khong bi loai.

### P5-R2

- Them typed same-article/cross-document relation cho multi-hop.
- Moi chunk them phai co `expansion_reason`, source edge va confidence.
- Toi da 3 expansion; khong dung combo broad expansion cu.

### P5-R3

- Lock router threshold va expansion budget tren validation.
- Chon toi da 2 candidates.
- Candidate khong qua gate thi dong Phase 5.

## 10. Final confirmation

Chi chay khi it nhat mot branch co candidate qua gate dev + validation.

1. Neu ca hai branch pass, compose route-gated candidate; neu composition regression thi chon branch co full-set metric tot hon.
2. Chay full retrieval tren frozen development Gold gate.
3. Chay full answer generation/eval mot lan.
4. Chay triage mot lan.
5. Chay focused tests va full tests.
6. Mo fresh locked holdout dung mot lan va chay final promotion gate.
7. Tao decision record.

Promotion chi xay ra khi retrieval, answer, safety, latency, zero-regression va fresh holdout gate deu pass.

## 11. Artifact bat buoc moi vong

- `run_manifest.json`: input hashes, git state, environment, command.
- `experiment_registry.jsonl`: hypothesis, parent run, config va outcome cua moi variant.
- `hypothesis.md`: mot gia thuyet, thay doi duoc phep, expected effect.
- `retrieval_report.json` va `summary.md`.
- `cases.csv`: per-case ranks, regressions, router decision.
- `router_report.md`: coverage, route reasons va false-routing review.
- Phase 5 them `expansion_noise.json`.
- `regressions.md`: moi case pass -> fail.
- `decision.md`: continue, stop, hay promote to next gate.
- Test output va machine-readable CI gate result.

Khong co du artifact thi vong khong duoc tinh la evidence va khong duoc tiep tuc.

## 12. Checklist hoan thanh campaign

- [ ] Round 0 baseline reconciled.
- [ ] Phase 4 dung do pass gate, hit kill condition, hoac het 3 vong.
- [ ] Phase 5 dung do pass gate, hit kill condition, hoac het 3 vong.
- [ ] Khong vuot 14 variant evaluations.
- [ ] Test split chi dung o final confirmation.
- [ ] Neu co candidate: full retrieval va answer gates da chay.
- [ ] Full test suite pass.
- [ ] Co decision record cuoi.
- [ ] Production default chi doi trong task promotion rieng.
- [ ] Unresolved cases duoc ghi known limitations; khong mo Phase 6.x moi.

## 13. Approved decision set

| Quyet dinh | Gia tri da khoa |
|---|---|
| Regression policy | Zero-regression tuyet doi |
| Production control | `bm25_safe_router` |
| Research reference | `bm25_baseline`, khong dung de promote |
| Latency | P95 <= 250 ms va <= 2x production control |
| Hardware | Moi truong benchmark tuong duong production |
| Cross-encoder | Chi la conditional P4-R2 candidate; local, deterministic, bounded, offline |
| Gold/evaluator approval | Project owner hoac evaluator owner; cam self-approval |
| Final test | Fresh locked holdout; legacy test khong dung promote |
| Phase budget | Toi da 3 rounds moi branch, 14 variants toan campaign |
| Phase naming | Khong mo Phase 6.x |

Bo quyet dinh nay da duoc project owner xac nhan ngay 2026-06-27. Moi thay
doi phai duoc ghi thanh decision amendment rieng; khong duoc noi long gate
trong luc experiment dang chay.
