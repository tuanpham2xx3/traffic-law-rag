# Traffic-RAG - Phase 5: Graph, validity, multi-hop retrieval plan

Ngay cap nhat: 2026-06-26.

## 1. Muc tieu

Phase 5 xu ly nhom loi con lai sau Phase 6.5 ma BM25 top-k khong keo du can cu phap ly:

- Quan he giua cac van ban.
- Hieu luc, ngay bat dau hieu luc, chuyen tiep.
- Cross-reference giua dieu/khoan/diem.
- Multi-hop can nhieu supporting chunks/documents.

Phase 5 khong thay production/default retrieval ngay. Day la research/eval implementation tren Gold v2 approved.

## 2. Ly do uu tien Phase 5 truoc Phase 7

Phase 6.5 da triage 120 case:

| Final action | Cases |
|---|---:|
| `none` | 87 |
| `fix_context_formatting_or_prompt` | 11 |
| `phase5_graph_validity_candidate` | 9 |
| `gold_case_or_evaluator_review` | 7 |
| `phase4_rerank_candidate` | 6 |

Trong cac nhom actionable retrieval/context, Phase 5 la nhom lon nhat va co rui ro phap ly cao hon rerank don thuan.

## 3. Candidate cases tu Phase 6.5

Nguon: `data/laws/eval/research/gold_v2_answer_phase6_triage/phase5_candidates.md`

| Case | Split | Domain | Reasoning | Best expected rank | Van de |
|---|---|---|---|---:|---|
| `gqv2_mh_online_new_vehicle_registration_conditions` | dev | vehicle_registration | multi_hop | n/a | thieu 3 can cu Luat TTATGTDB ve nguon goc, so huu, nghia vu tai chinh |
| `gqv2_new_dev_003_old_license_continues` | dev | validity_license | single_hop | 28 | hieu luc/chuyen tiep GPLX cu |
| `gqv2_new_dev_012_recovery_test_authorities` | dev | license_points_recovery | single_hop | 24 | can keo 2 khoan cung Dieu 4 TT-65 |
| `gqv2_new_dev_013_road_law_effective_date` | dev | validity_effective_date | single_hop | 15 | ngay hieu luc Luat Duong bo |
| `gqv2_new_dev_027_self_drive_rental_and_road_eligibility` | dev | driver_license | multi_hop | n/a | can Luat Duong bo + Luat TTATGTDB |
| `gqv2_val_042_license_expired_or_withdrawn` | validation | validity_license | multi_hop | 22 | GPLX het han/bi thu hoi + dieu kien tham gia giao thong |
| `gqv2_val_046_delayed_traffic_rule` | validation | traffic_rules | temporal | 19 | quy dinh co hieu luc cham |
| `gqv2_slot_052` | test | validity_effective_date | temporal | 28 | ND-165 ngay hieu luc va ap dung truoc hieu luc |
| `gqv2_slot_073` | test | validity_transition | adversarial | 34 | bien 5 so va bien so dinh danh/chuyen tiep |

## 4. Pham vi

In scope:

- Tao lightweight graph/validity expansion layer cho research.
- Extract relation/cross-reference tu corpus chunks va metadata co san.
- So sanh BM25 baseline voi variants co graph/validity expansion.
- Chay benchmark tren 120 Gold v2 va subset Phase 5 candidates.
- Do effect len Phase 6 deterministic answer eval neu context cai thien.

Out of scope:

- Khong doi production/default retriever.
- Khong dung external GraphRAG/LightRAG truoc khi lightweight local baseline co metric.
- Khong tune tren sealed test lap lai; test split chi dung de report decision da chot.
- Khong sua Gold data am tham.

## 5. Artifacts hien co

| Artifact | Vai tro |
|---|---|
| `research/retrieval_ablation.py` | BM25 variants va report retrieval |
| `research/phase4_retrieval.py` | Phase 4 retrieval framework co BM25 baseline |
| `research/answer_generation.py` | Phase 6 deterministic answer responses |
| `research/answer_eval.py` | Answer/citation/refusal evaluator |
| `research/answer_failure_triage.py` | Phase 6.5 triage source |
| `data/laws/chunks/corpus_v1_chunks.jsonl` | Corpus chunks |
| `data/laws/metadata/validity_overrides.yaml` | Validity metadata hien co |
| `evals/gold/dev.yaml`, `validation.yaml`, `test.yaml` | Gold v2 approved |

## 6. Output moi can tao

| File/thu muc | Noi dung |
|---|---|
| `research/phase5_graph_validity.py` | Benchmark variants graph/validity |
| `research/graph_validity.py` | Helper index/expansion neu can tach |
| `tests/test_phase5_graph_validity.py` | Tests cho relation extraction/expansion/metrics |
| `data/laws/eval/research/gold_v2_phase5_graph_validity/phase5_report.json` | Full report |
| `data/laws/eval/research/gold_v2_phase5_graph_validity/phase5_summary.md` | Summary |
| `data/laws/eval/research/gold_v2_phase5_graph_validity/phase5_cases.csv` | Per-case |
| `data/laws/eval/research/gold_v2_phase5_graph_validity/phase5_failures.md` | Failures |
| `data/laws/eval/research/gold_v2_phase5_graph_validity/decision.md` | Decision |

## 7. Variants can benchmark

| Variant | Mo ta |
|---|---|
| `bm25_baseline` | Baseline da approved |
| `bm25_plus_same_article_neighbors` | Them chunk cung Dieu/Khoan gan expected candidate |
| `bm25_plus_cross_ref_regex` | Them chunk duoc nhac trong text qua regex Dieu/Khoan/van ban |
| `bm25_plus_validity_effective` | Boost/expand chunks hieu luc, dieu khoan chuyen tiep |
| `bm25_plus_doc_role_validity` | Khi query co hieu luc/chuyen tiep, them chunks cuoi van ban va validity metadata |
| `bm25_graph_validity_combo` | Ket hop same-article, cross-ref, validity expansion |

Khong can variant qua phuc tap ban dau. Muc tieu la chung minh graph/validity co keo dung support khong.

## 8. Metrics

Retrieval metrics:

- Any Recall@10.
- All Recall@10.
- Mean relevant chunk recall@10.
- Supporting doc recall@10.
- MRR@10.
- Phase5-candidate exact support recall.
- Added-context noise: so chunks them vao nhung khong expected.

Answer metrics rerun sau retrieval:

- Required fact recall.
- Citation recall/precision.
- Refusal accuracy.
- Internal term leak.

Latency:

- Avg ms.
- P95 ms.
- Added context count.

## 9. Cac buoc trien khai

### Step 1 - Inventory validity/cross-reference data

Checklist:

- [ ] Doc `data/laws/metadata/validity_overrides.yaml`.
- [ ] Inspect article_path va heading_chain trong chunks.
- [ ] Xac dinh pattern text ve hieu luc: `co hieu luc`, `ke tu ngay`, `bai bo`, `thay the`, `chuyen tiep`.
- [ ] Xac dinh pattern cross-ref: `Điều X`, `khoản Y Điều X`, `điểm a khoản Y Điều X`, kem van ban neu co.
- [ ] Lap danh sach signal cho 9 candidate cases.

Acceptance:

- Co notes trong summary ve signal nao duoc dung.
- Khong hard-code theo case id.

### Step 2 - Build lightweight graph/validity index

Checklist:

- [ ] Tao `GraphValidityIndex`.
- [ ] Map `doc_id -> chunks`.
- [ ] Map `doc_id/article/clause/point -> chunk_id`.
- [ ] Map same article neighbors.
- [ ] Extract cross-ref edges tu chunk text/enriched_text.
- [ ] Index validity/effective/repeal/transition chunks.

Acceptance:

- Lookup article/clause/point deterministic.
- Cross-ref extraction co test.
- Validity topic query co the lay chunks hieu luc/chuyen tiep.

### Step 3 - Expansion strategies

Checklist:

- [ ] Same-article expansion.
- [ ] Cross-ref regex expansion.
- [ ] Validity/effective expansion.
- [ ] Multi-hop doc expansion for expected doc role/implements_laws signal.
- [ ] Deduplicate va cap top-k sau expansion.
- [ ] Track added chunk reason.

Acceptance:

- Moi added chunk co `expansion_reason`.
- Khong duplicate chunk.
- Top-k final on dinh va deterministic.

### Step 4 - Benchmark retrieval

Checklist:

- [ ] Chay all 120 Gold v2 retrieval-eligible cases.
- [ ] Chay subset 9 Phase 5 candidate cases.
- [ ] So sanh variants voi `bm25_baseline`.
- [ ] Ghi summary JSON/MD/CSV/failures.

Acceptance:

- Variant chi pass neu khong giam overall metric quan trong qua nguong.
- Candidate subset phai cai thien ro rang.

Suggested command:

```powershell
py -3 -m traffic_eval.retrieval.phase5_graph_validity `
  --gold evals/gold/dev.yaml evals/gold/validation.yaml evals/gold/test.yaml `
  --chunks data/laws/chunks/corpus_v1_chunks.jsonl `
  --triage data/laws/eval/research/gold_v2_answer_phase6_triage/triage_report.json `
  --out-dir data/laws/eval/research/gold_v2_phase5_graph_validity `
  --top-k 10
```

### Step 5 - Rerun Phase 6 deterministic answer eval with best Phase 5 context

Checklist:

- [ ] Neu retrieval variant cai thien, tao responses bang context variant moi.
- [ ] Rerun answer_eval.
- [ ] So sanh voi Phase 6 baseline.

Acceptance:

- Phai cai thien Phase 5 candidate answer/citation/refusal metrics.
- Khong lam xau refusal cases.

### Step 6 - Tests

Checklist:

- [ ] Unit test article key parser.
- [ ] Unit test same-article expansion.
- [ ] Unit test cross-ref extraction.
- [ ] Unit test validity/effective query expansion.
- [ ] Unit test dedupe/order.
- [ ] Integration smoke benchmark tiny chunks/gold.

Commands:

```powershell
py -3 -m pytest tests/test_phase5_graph_validity.py -q
py -3 -m pytest -q
```

## 10. Decision gates

| Gate | Yeu cau |
|---|---|
| Candidate improvement | 9 Phase 5 candidate cases phai cai thien support recall/citation recall ro rang |
| Overall safety | Full Gold v2 metric khong giam dang ke so voi `bm25_baseline` |
| Noise control | Added-context noise duoc report; khong them qua nhieu chunks khong lien quan |
| Latency | Avg/P95 khong tang bat hop ly voi local deterministic layer |
| Tests | Full tests pass |
| Production | Khong doi production neu chua co task rieng |

## 11. Tracking board

| ID | Work item | Owner | Status | Evidence |
|---|---|---|---|---|
| P5-01 | Inventory validity/cross-ref signals | Codex | Done | Candidate notes and metadata inspection |
| P5-02 | Implement graph/validity index | Codex | Done | `research/graph_validity.py`, unit tests |
| P5-03 | Implement expansion strategies | Codex | Done | Phase 5 variants in report |
| P5-04 | Benchmark retrieval variants | Codex | Done | JSON/MD/CSV report |
| P5-05 | Rerun answer eval with best context | Codex | Skipped | Retrieval gate failed; answer rerun would not be promoted |
| P5-06 | Add tests | Codex | Done | `103 passed` |
| P5-07 | Write decision note | Codex | Done | `decision.md` |
| P5-08 | Decide Phase 4/6/7 follow-up | Tuan/Codex | Done | Do not promote; consider route-gated future iteration |

## 12. Done criteria

Phase 5 xong khi:

- [x] Co command benchmark tai lap duoc.
- [x] Co report retrieval variants tren Gold v2.
- [x] Co report rieng cho 9 Phase 5 candidates.
- [x] Co answer-eval rerun neu retrieval cai thien. Skipped vi retrieval gate failed.
- [x] Co decision ro: promote research variant, reject, hay can iteration.
- [x] Full tests pass.
- [x] Khong doi production/default retriever.

## 14. Ket qua trien khai 2026-06-26

Implemented:

- `research/graph_validity.py`
- `research/phase5_graph_validity.py`
- `tests/test_phase5_graph_validity.py`

Commands da chay:

```powershell
py -3 -m traffic_eval.retrieval.phase5_graph_validity --gold evals/gold/dev.yaml evals/gold/validation.yaml evals/gold/test.yaml --chunks data/laws/chunks/corpus_v1_chunks.jsonl --triage data/laws/eval/research/gold_v2_answer_phase6_triage/triage_report.json --out-dir data/laws/eval/research/gold_v2_phase5_graph_validity --top-k 10 --candidate-k 50
py -3 -m pytest -q
```

Artifacts:

- `data/laws/eval/research/gold_v2_phase5_graph_validity/phase5_report.json`
- `data/laws/eval/research/gold_v2_phase5_graph_validity/phase5_summary.md`
- `data/laws/eval/research/gold_v2_phase5_graph_validity/phase5_cases.csv`
- `data/laws/eval/research/gold_v2_phase5_graph_validity/phase5_failures.md`
- `data/laws/eval/research/gold_v2_phase5_graph_validity/decision.md`

Result:

| Item | Value |
|---|---:|
| Gold retrieval cases | 105 |
| Phase 5 candidates | 9 |
| Best overall variant | `bm25_baseline` |
| Best candidate variant | `bm25_graph_validity_combo` |
| Phase 5 gate passed | `False` |
| Full tests | `103 passed` |

Candidate subset:

| Variant | All R@10 | Chunk R@10 | Doc R@10 | MRR@10 |
|---|---:|---:|---:|---:|
| `bm25_baseline` | 0.000 | 0.000 | 0.667 | 0.000 |
| `bm25_graph_validity_combo` | 0.111 | 0.148 | 0.833 | 0.123 |

Overall regression:

| Variant | All R@10 | Chunk R@10 | Doc R@10 | MRR@10 |
|---|---:|---:|---:|---:|
| `bm25_baseline` | 0.743 | 0.802 | 0.933 | 0.622 |
| `bm25_graph_validity_combo` | 0.343 | 0.384 | 0.881 | 0.283 |

Decision:

- Phase 5 lightweight graph/validity has useful signal on candidate subset but causes unacceptable full-set regression.
- Do not promote Phase 5 variant.
- Keep `bm25_baseline`.
- Future Phase 5 iteration should constrain expansion to query types with high confidence or use route-gated graph expansion, then rerun full Gold v2.

## 13. Sau Phase 5

Neu Phase 5 cai thien ro:

1. Tao task production rieng neu can noi graph/validity layer vao runtime.
2. Sau do xu ly 6 case Phase 4 rerank targeted.
3. Rerun Phase 6 answer eval.

Neu Phase 5 khong cai thien:

1. Quay lai xem query rewriting/context packing.
2. Chi thu GraphRAG/LightRAG/external graph neu lightweight layer that bai co ly do ro.
3. Khong sang Phase 7 neu retrieval/context van la blocker chinh.
