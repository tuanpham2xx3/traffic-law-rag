# Traffic-RAG - Phase 6.5: Failure triage after deterministic answer evaluation

Ngay cap nhat: 2026-06-26.

## 1. Muc tieu

Phase 6 da tao duoc deterministic answer-evaluation harness tren Gold v2 approved. Phase 6.5 dung report do de phan loai that chinh xac cac loi con lai truoc khi quyet dinh:

- Quay lai Phase 4 rerank.
- Quay lai Phase 5 graph/validity/multi-hop.
- Tiep tuc Phase 6 prompt/schema/context formatting.
- Review Gold/evaluator.
- Hay moi sang Phase 7 source verification/cache.

Phase 6.5 khong phai phase them feature moi. Day la phase triage co bang chung.

## 2. Input

| Artifact | Vai tro |
|---|---|
| `data/laws/eval/research/gold_v2_answer_phase6/responses.jsonl` | Response deterministic baseline |
| `data/laws/eval/research/gold_v2_answer_phase6/answer_eval_report.json` | Full metrics va per-case failure data |
| `data/laws/eval/research/gold_v2_answer_phase6/answer_eval_cases.csv` | Bang per-case de loc nhanh |
| `data/laws/eval/research/gold_v2_answer_phase6/answer_eval_failures.md` | Failure report doc duoc |
| `data/laws/eval/research/gold_v2_answer_phase6/decision.md` | Ket luan Phase 6 |
| `evals/gold/dev.yaml`, `validation.yaml`, `test.yaml` | Gold v2 canonical |
| `data/laws/chunks/corpus_v1_chunks.jsonl` | Corpus chunks |

## 3. Hien trang tu Phase 6

Metrics:

| Metric | Value |
|---|---:|
| Gold cases | 120 |
| Evaluated cases | 120 |
| Missing responses | 0 |
| Required fact recall | 0.715 |
| Citation recall | 0.832 |
| Citation precision | 0.875 |
| Refusal accuracy | 0.875 |
| Internal term leak rate | 0.000 |
| Full tests | 86 passed |

Automatic suggested actions:

| Suggested action | Cases |
|---|---:|
| `none` | 72 |
| `phase5_graph_validity_candidate` | 24 |
| `fix_context_formatting_or_prompt` | 10 |
| `gold_case_or_evaluator_review` | 7 |
| `phase4_rerank_candidate` | 7 |

Phase 6.5 phai kiem chung cac nhan tu dong nay.

## 4. Output can tao

| File/thu muc | Noi dung |
|---|---|
| `research/answer_failure_triage.py` | Script triage failures tu Phase 6 report |
| `data/laws/eval/research/gold_v2_answer_phase6_triage/triage_report.json` | Full triage report |
| `data/laws/eval/research/gold_v2_answer_phase6_triage/triage_summary.md` | Summary doc duoc |
| `data/laws/eval/research/gold_v2_answer_phase6_triage/triage_cases.csv` | Per-case triage |
| `data/laws/eval/research/gold_v2_answer_phase6_triage/rerank_candidates.md` | Danh sach case Phase 4 candidate |
| `data/laws/eval/research/gold_v2_answer_phase6_triage/phase5_candidates.md` | Danh sach case Phase 5 candidate |
| `data/laws/eval/research/gold_v2_answer_phase6_triage/evaluator_review.md` | Case can review evaluator/Gold |
| `data/laws/eval/research/gold_v2_answer_phase6_triage/decision.md` | Ket luan Phase 6.5 |
| `tests/test_answer_failure_triage.py` | Tests cho triage logic |

## 5. Nguyen tac phan loai

### 5.1. Phase 4 rerank candidate

Mot case chi nen gan `phase4_rerank_candidate` khi:

- Case answerable.
- Expected citation/chunk khong nam trong top-10.
- Expected citation/chunk co trong top-20/top-50 BM25 candidate.
- Loi chinh la rank thap, khong phai thieu relation/validity.

Evidence can ghi:

- `expected_citations`
- `retrieved_top10`
- `expected_rank_top50`
- `best_expected_rank`
- `reasoning_type`
- `domain`

Neu expected citation khong vao top-50 thi khong goi la rerank candidate; do la retrieval/query/graph problem.

### 5.2. Phase 5 graph/validity candidate

Gan `phase5_graph_validity_candidate` khi:

- Case multi-hop/temporal/validity.
- Can nhieu supporting chunks/documents.
- Expected support thieu mot phan vi can cross-reference, hieu luc, thay the, bai bo, chuyen tiep.
- BM25 co the lay mot chunk dung nhung thieu supporting docs.

Evidence can ghi:

- So expected citations.
- So expected docs.
- Expected docs missed in top-k.
- Reasoning/domain.
- Whether partial support was retrieved.

### 5.3. Context formatting / prompt candidate

Gan `fix_context_formatting_or_prompt` khi:

- Expected citation/chunk da nam trong top-10.
- Deterministic baseline van missing fact/citation do support mapping/context assembly/prompt-like behavior.
- Hoac can context packing tot hon cho multiple facts trong cung chunk.

Evidence can ghi:

- Expected in top10: yes.
- Facts failed.
- Actual citations.
- Retrieved context order.

### 5.4. Gold/evaluator review

Gan `gold_case_or_evaluator_review` khi:

- Failure chi la `forbidden_claim`.
- Answer dang phu dinh/phan bac forbidden claim nhung token-overlap evaluator trigger.
- Required facts/citations/refusal deu pass.
- Hoac gold fact qua ngan/khong on dinh cho token recall.

Evidence can ghi:

- Triggered forbidden claims.
- Answer excerpt.
- Facts/citations pass status.

### 5.5. No action

Gan `none` khi:

- Khong co failure buckets.
- Hoac failure da duoc xac nhan la acceptable/known evaluator artifact va duoc ghi rieng trong decision.

## 6. Cac buoc trien khai

### Step 1 - Build triage script skeleton

Checklist:

- [ ] Tao `research/answer_failure_triage.py`.
- [ ] Load `answer_eval_report.json`.
- [ ] Load Gold v2 cases.
- [ ] Load chunks/BM25 index.
- [ ] For each failed case, rerun BM25 top-50.
- [ ] Ghi per-case fields vao memory report.

Acceptance:

- Command `--help` chay duoc.
- Script doc duoc 120 cases va report khong crash.

Command:

```powershell
py -3 -m traffic_eval.answer.failure_triage --help
```

### Step 2 - Rank-depth analysis

Checklist:

- [ ] Voi moi expected citation, tinh rank trong top-10/top-20/top-50.
- [ ] Ghi `expected_found_at_10`, `expected_found_at_20`, `expected_found_at_50`.
- [ ] Ghi `missing_expected_citations`.
- [ ] Ghi `best_expected_rank`.
- [ ] Xac nhan 7 case rerank candidate bang evidence top-50.

Acceptance:

- Moi failed answerable case co rank-depth evidence.
- Case `phase4_rerank_candidate` bat buoc co expected rank trong 11..50.

### Step 3 - Multi-hop/validity evidence

Checklist:

- [ ] Dem expected docs vs retrieved docs.
- [ ] Dem expected citations vs retrieved expected citations.
- [ ] Mark partial support.
- [ ] Tach validity domains va reasoning `multi_hop`, `temporal`.
- [ ] Xac nhan case nao nen Phase 5.

Acceptance:

- Moi case Phase 5 candidate co ly do cu the: `multi_hop_missing_support`, `validity_missing_doc`, `temporal_missing_context`, hoac `cross_reference_needed`.

### Step 4 - Evaluator/Gold review evidence

Checklist:

- [ ] Loc case chi co bucket `forbidden_claim`.
- [ ] Ghi triggered forbidden claims.
- [ ] Ghi answer excerpt.
- [ ] Ghi required facts/citation/refusal da pass hay chua.
- [ ] Danh dau `review_evaluator_overlap` neu co ve do token-overlap/negation.

Acceptance:

- Co file `evaluator_review.md`.
- Khong dua 7 case nay vao rerank/graph neu chi la evaluator artifact.

### Step 5 - Write reports

Checklist:

- [ ] `triage_report.json`
- [ ] `triage_cases.csv`
- [ ] `triage_summary.md`
- [ ] `rerank_candidates.md`
- [ ] `phase5_candidates.md`
- [ ] `evaluator_review.md`
- [ ] `decision.md`

Acceptance:

- Summary co bang count theo final action.
- Candidate files co case id, question, evidence, next step.

### Step 6 - Tests

Checklist:

- [ ] Unit test rank-depth classification.
- [ ] Unit test rerank candidate requires rank 11..50.
- [ ] Unit test missing top-50 is not rerank candidate.
- [ ] Unit test forbidden-only maps to evaluator review.
- [ ] Integration smoke voi tiny report/gold/chunks.

Command:

```powershell
py -3 -m pytest tests/test_answer_failure_triage.py -q
py -3 -m pytest -q
```

## 7. Triage output schema

Per-case row:

```json
{
  "case_id": "gqv2_...",
  "split": "dev",
  "domain": "vehicle_registration",
  "reasoning_type": "single_hop",
  "answerable": true,
  "failure_buckets": ["missing_fact", "missing_citation", "over_refusal"],
  "phase6_suggested_action": "phase4_rerank_candidate",
  "final_action": "phase4_rerank_candidate",
  "final_reason": "expected citation found at rank 18 in BM25 top50",
  "expected_citations": ["..."],
  "actual_citations": [],
  "retrieved_top10": ["..."],
  "expected_ranks_top50": {"...": 18},
  "best_expected_rank": 18,
  "expected_found_at_10": false,
  "expected_found_at_20": true,
  "expected_found_at_50": true,
  "expected_docs": ["..."],
  "retrieved_docs_top10": ["..."],
  "missed_expected_docs_top10": ["..."]
}
```

## 8. Decision gates

| Gate | Dieu kien |
|---|---|
| Rerank backlog | Chi tao neu co >=1 case expected citation rank 11..50 |
| Phase 5 backlog | Chi tao neu case co missing support/doc/validity/cross-ref evidence |
| Prompt/context backlog | Chi tao neu expected support da co trong top10 |
| Evaluator/gold review | Chi tao neu failure co dau hieu token-overlap/negation/gold fact qua ngan |
| Phase 7 ready | Chi khi da co decision ro cho tat ca failed cases |

## 9. Tracking board

| ID | Work item | Owner | Status | Evidence |
|---|---|---|---|---|
| P6.5-01 | Implement triage script skeleton | Codex | Done | `py -3 -m traffic_eval.answer.failure_triage --help` works |
| P6.5-02 | Add rank-depth top50 analysis | Codex | Done | `expected_ranks_top_depth` in report |
| P6.5-03 | Add Phase 5 evidence classifier | Codex | Done | `phase5_candidates.md` |
| P6.5-04 | Add evaluator/gold review classifier | Codex | Done | `evaluator_review.md` |
| P6.5-05 | Write triage reports | Codex | Done | JSON/MD/CSV emitted |
| P6.5-06 | Add tests | Codex | Done | `93 passed` |
| P6.5-07 | Run full triage on Phase 6 output | Codex | Done | `data/laws/eval/research/gold_v2_answer_phase6_triage/` |
| P6.5-08 | Write decision note | Codex | Done | `decision.md` |
| P6.5-09 | Decide next phase | Tuan/Codex | Done | Prioritize Phase 5; schedule Phase 4/context/evaluator backlogs |

## 10. Done criteria

Phase 6.5 xong khi:

- [x] Co command triage tai lap duoc.
- [x] Moi failed case Phase 6 co final action.
- [x] Co evidence top50 cho rerank candidates.
- [x] Co evidence missing support/docs cho Phase 5 candidates.
- [x] Co evaluator/gold review list rieng.
- [x] Co decision note noi ro lam Phase 4, Phase 5, tiep Phase 6, hay Phase 7.
- [x] Full tests pass.

## 11. Command du kien

```powershell
py -3 -m traffic_eval.answer.failure_triage `
  --gold evals/gold/dev.yaml evals/gold/validation.yaml evals/gold/test.yaml `
  --report data/laws/eval/research/gold_v2_answer_phase6/answer_eval_report.json `
  --chunks data/laws/chunks/corpus_v1_chunks.jsonl `
  --out-dir data/laws/eval/research/gold_v2_answer_phase6_triage `
  --top-k 10 `
  --rank-depth 50
```

Sau do:

```powershell
py -3 -m pytest tests/test_answer_failure_triage.py -q
py -3 -m pytest -q
```

## 12. Sau Phase 6.5

Neu rerank candidates co evidence manh:

1. Tao task Phase 4 rerank targeted.
2. Benchmark rerank tren candidate set va full Gold v2.
3. Khong promote neu chi cai thien 7 case nhung lam giam overall.

Neu Phase 5 candidates la nhom lon nhat:

1. Lam Phase 5 graph/validity/multi-hop.
2. Uu tien validity/cross-reference vi Phase 6.5 dang co nhieu case nhom nay.

Neu loi chu yeu la prompt/context:

1. Tiep Phase 6 voi context packing va LLM adapter.
2. Dung deterministic triage lam oracle de khong toi uu prompt khi context thieu.

Chi sang Phase 7 khi:

1. Da co decision/backlog ro cho cac fail Phase 6.
2. Khong con cau hoi lon ve retrieval/context blocking answer quality.

## 13. Ket qua trien khai 2026-06-26

Implemented:

- `research/answer_failure_triage.py`
- `tests/test_answer_failure_triage.py`
- Rank-depth analysis top-50 for expected citations.
- Final action classifier for Phase 4, Phase 5, context/prompt, evaluator review and accepted refusal artifacts.

Commands da chay:

```powershell
py -3 -m traffic_eval.answer.failure_triage --gold evals/gold/dev.yaml evals/gold/validation.yaml evals/gold/test.yaml --report data/laws/eval/research/gold_v2_answer_phase6/answer_eval_report.json --chunks data/laws/chunks/corpus_v1_chunks.jsonl --out-dir data/laws/eval/research/gold_v2_answer_phase6_triage --top-k 10 --rank-depth 50
py -3 -m pytest -q
```

Artifacts:

- `data/laws/eval/research/gold_v2_answer_phase6_triage/triage_report.json`
- `data/laws/eval/research/gold_v2_answer_phase6_triage/triage_summary.md`
- `data/laws/eval/research/gold_v2_answer_phase6_triage/triage_cases.csv`
- `data/laws/eval/research/gold_v2_answer_phase6_triage/rerank_candidates.md`
- `data/laws/eval/research/gold_v2_answer_phase6_triage/phase5_candidates.md`
- `data/laws/eval/research/gold_v2_answer_phase6_triage/evaluator_review.md`
- `data/laws/eval/research/gold_v2_answer_phase6_triage/context_prompt_candidates.md`
- `data/laws/eval/research/gold_v2_answer_phase6_triage/decision.md`

Final action counts:

| Final action | Cases |
|---|---:|
| `none` | 87 |
| `fix_context_formatting_or_prompt` | 11 |
| `phase5_graph_validity_candidate` | 9 |
| `gold_case_or_evaluator_review` | 7 |
| `phase4_rerank_candidate` | 6 |

Failed case actions:

| Final action | Failed cases |
|---|---:|
| `none` | 15 |
| `fix_context_formatting_or_prompt` | 11 |
| `phase5_graph_validity_candidate` | 9 |
| `gold_case_or_evaluator_review` | 7 |
| `phase4_rerank_candidate` | 6 |

Decision:

- Phase 6.5 is complete.
- Do not move directly to Phase 7 yet.
- Prioritize Phase 5 graph/validity because it is the largest confirmed actionable group.
- Create smaller follow-up backlogs for Phase 4 rerank candidates, context/prompt candidates and evaluator/Gold review.
- Full tests: `93 passed`.
