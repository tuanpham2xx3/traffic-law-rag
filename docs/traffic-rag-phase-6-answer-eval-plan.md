# Traffic-RAG - Phase 6: Answer generation, citation, refusal evaluation

Ngay cap nhat: 2026-06-26.

## 1. Muc tieu

Phase 6 dung Gold v2 approved de do lop tra loi cuoi cung cua RAG:

- Sinh cau tra loi dua tren retrieved chunks.
- Gan citation dung voi nguon/chunk duoc lay vao context.
- Refuse dung khi cau hoi ngoai pham vi hoac thieu can cu.
- Khong dua forbidden claims.
- Khong lo thuat ngu noi bo nhu `chunk`, `indexed`, `corpus_v1`.

Phase nay khong doi production/default retrieval. Retrieval benchmark da chot `bm25_baseline` la baseline do duoc tot nhat cho Gold v2.

## 2. Nguyen tac quyet dinh neu Phase 6 fail

| Trieu chung | Ket luan so bo | Huong xu ly |
|---|---|---|
| Expected citation/chunk khong co trong top-k context | Loi retrieval/context | Kiem tra top-k, query, BM25; neu chunk co o candidate rong hon nhung rank thap thi quay lai Phase 4 rerank |
| Chunk dung co trong context nhung answer thieu fact | Loi generator/prompt/context formatting | Sua prompt, structured output, context packing |
| Citation dung co trong context nhung output cite sai/khong cite | Loi citation generation/sanitation | Sua schema citation, citation sanitation |
| Model them forbidden claim | Loi generator/prompt | Tang rule, refusal, grounding constraint |
| Refuse khi context du can cu | Over-refusal | Sua prompt/refusal policy |
| Khong refuse khi case unanswerable | Refusal miss | Sua refusal detector/prompt/template |
| Can them van ban lien quan, hieu luc, dan chieu | Loi multi-hop/validity | Quay lai Phase 5 graph/validity |

Cong thuc ngan:

- Khong co can cu trong context -> retrieval.
- Co can cu trong context nhung tra loi sai -> generation.
- Co can cu trong top-20/top-50 nhung khong len top-10 -> Phase 4 rerank.
- Can keo van ban lien quan/hieu luc/dan chieu -> Phase 5 graph/validity.

## 3. Pham vi

In scope:

- Tao answer-generation research harness.
- Reuse `bm25_baseline` de retrieve context.
- Tao response JSONL cho 120 Gold v2 cases.
- Mo rong answer evaluator de xuat JSON/MD/CSV/failure report.
- Them tests cho schema, citation sanitation, refusal va command-level smoke.
- Chay full benchmark tren Gold v2 approved.

Out of scope:

- Khong doi production/default retriever.
- Khong promote reranker trong Phase 6.
- Khong dung sealed test de tuning lap lai sau khi da ra ket luan; neu tuning tiep thi can tao sealed set moi.
- Khong them graph/validity layer tru khi report chung minh loi nam o retrieval multi-hop/validity.

## 4. Artifact hien co

| Artifact | Vai tro |
|---|---|
| `evals/gold/dev.yaml` | 70 Gold v2 cases |
| `evals/gold/validation.yaml` | 20 Gold v2 cases |
| `evals/gold/test.yaml` | 30 Gold v2 cases |
| `research/answer_eval.py` | Evaluator nen cho answer/citation/refusal |
| `research/gold_v2.py` | Loader, validator, `evaluate_answer` |
| `research/retrieval_ablation.py` | Retrieval variants, co `bm25_baseline` |
| `data/laws/chunks/corpus_v1_chunks.jsonl` | Context source |
| `data/laws/chunks/corpus_v1_bm25.json` | BM25 artifact |

## 5. Output moi can tao

| File/thu muc | Noi dung |
|---|---|
| `research/answer_generation.py` | Sinh responses JSONL tu Gold v2 + retriever + generator variant |
| `data/laws/eval/research/gold_v2_answer_phase6/` | Thu muc output benchmark |
| `responses.jsonl` | Output per case: answer, citations, refused, meta |
| `answer_eval_report.json` | Full evaluator report |
| `answer_eval_summary.md` | Bang tong ket de doc nhanh |
| `answer_eval_cases.csv` | Per-case metrics |
| `answer_eval_failures.md` | Failure buckets va case can xem |
| `tests/test_answer_generation.py` | Unit/smoke tests moi |

## 6. Response schema

Moi dong JSONL:

```json
{
  "id": "case_id",
  "answer": "Cau tra loi cho nguoi dung.",
  "citations": ["ND-168-2024::dieu_6::khoan_5::diem_a::0091"],
  "refused": false,
  "meta": {
    "variant": "deterministic_context_baseline",
    "retriever": "bm25_baseline",
    "top_k": 10,
    "retrieved_chunk_ids": ["..."],
    "removed_citations": [],
    "latency_ms": 0.0
  }
}
```

Bat buoc:

- `id` phai khop Gold case id.
- `answer` la string.
- `citations` la list string.
- `refused` la boolean.
- `citations` sau sanitation chi duoc nam trong context/retrieved citation ids hop le.
- `meta.retrieved_chunk_ids` phai ghi du de debug retrieval vs generation.

## 7. Cac buoc trien khai

### Step 1 - Inventory va thiet ke adapter

Checklist:

- [ ] Tim runtime/generator co san trong repo.
- [ ] Xac dinh co the reuse truc tiep `research.retrieval_ablation.search_variant` hay can tach helper.
- [ ] Xac dinh field citation canonical trong chunk metadata.
- [ ] Xac dinh mapping tu retrieved chunk sang citation id dung voi `expected_citations`.
- [ ] Viet skeleton `research/answer_generation.py`.

Acceptance:

- Chay duoc command `--help`.
- Load duoc 120 Gold v2 cases.
- Load duoc chunks/BM25 index.

Test:

```powershell
py -3 -m research.answer_generation --help
py -3 -m pytest tests/test_gold_v2.py -q
```

### Step 2 - Deterministic baseline

Checklist:

- [ ] Them variant `deterministic_context_baseline`.
- [ ] Answerable case: tao answer tu retrieved context theo cach deterministic.
- [ ] Unanswerable case: tra refusal template ngan gon.
- [ ] Ghi `retrieved_chunk_ids`, latency, top-k vao meta.
- [ ] Khong dung LLM o step nay.

Acceptance:

- Tao du 120 response rows.
- Khong missing response id.
- Khong crash voi refusal cases.

Command:

```powershell
py -3 -m research.answer_generation `
  --gold evals/gold/dev.yaml evals/gold/validation.yaml evals/gold/test.yaml `
  --variant deterministic_context_baseline `
  --out data/laws/eval/research/gold_v2_answer_phase6/responses.jsonl
```

Test:

```powershell
py -3 -m pytest tests/test_answer_generation.py -q
```

### Step 3 - Citation sanitation

Checklist:

- [ ] Lay allowed citation ids tu retrieved context.
- [ ] Loai citation ngoai allowed set.
- [ ] Ghi citations bi loai vao `meta.removed_citations`.
- [ ] Dam bao unanswerable case khong emit citation neu khong co expected/allowed basis.
- [ ] Them test citation hallucination bi remove.

Acceptance:

- Citation precision khong bi giam do citation ngoai context.
- Failure report co the phan biet `wrong_citation` va `missing_citation`.

Test:

```powershell
py -3 -m pytest tests/test_answer_generation.py tests/test_gold_v2.py -q
```

### Step 4 - Mo rong evaluator report

Checklist:

- [ ] Giu JSON report hien co cua `research/answer_eval.py`.
- [ ] Them writer Markdown summary.
- [ ] Them writer CSV per-case.
- [ ] Them failure buckets:
  - [ ] `missing_fact`
  - [ ] `wrong_citation`
  - [ ] `forbidden_claim`
  - [ ] `refusal_miss`
  - [ ] `over_refusal`
  - [ ] `internal_term_leak`
- [ ] Them metric theo split/domain/reasoning_type.

Acceptance:

- Chay evaluator tao du JSON/MD/CSV/failures.
- Missing responses lam command fail closed.
- Report doc duoc ma khong can mo JSON lon.

Command:

```powershell
py -3 -m research.answer_eval `
  --gold evals/gold/dev.yaml evals/gold/validation.yaml evals/gold/test.yaml `
  --responses data/laws/eval/research/gold_v2_answer_phase6/responses.jsonl `
  --out data/laws/eval/research/gold_v2_answer_phase6/answer_eval_report.json
```

Test:

```powershell
py -3 -m pytest tests/test_gold_v2.py -q
```

### Step 5 - Prompt/LLM generator variants

Checklist:

- [ ] Them adapter generator tach rieng voi deterministic baseline.
- [ ] Variant `llm_short_prompt_json`.
- [ ] Variant `llm_rules_prompt_json_sanitized`.
- [ ] Prompt cam lo thuat ngu noi bo.
- [ ] Prompt bat buoc refuse neu context thieu can cu.
- [ ] Output parse JSON; neu parse fail thi ghi failure co cau truc.
- [ ] Khong tune bang sealed test lap lai. Neu can tune, dung dev/validation va chot mot lan tren test.

Acceptance:

- LLM variant sinh JSONL hop schema.
- Citation sanitation van ap dung sau LLM.
- Co so sanh voi deterministic baseline.

Suggested variants:

| Variant | Muc dich |
|---|---|
| `deterministic_context_baseline` | Plumbing baseline |
| `llm_short_prompt_json` | Do prompt ngan |
| `llm_rules_prompt_json_sanitized` | Ung vien chinh |

### Step 6 - Full benchmark va ket luan

Checklist:

- [ ] Chay deterministic baseline tren 120 cases.
- [ ] Chay LLM variants neu adapter san sang.
- [ ] Xuat report cho moi variant.
- [ ] Lap bang so sanh variants.
- [ ] Doc failures top priority.
- [ ] Phan loai loi: generation vs retrieval vs rerank vs graph/validity.
- [ ] Viet decision note.

Acceptance:

- Co ket luan variant tot nhat.
- Co danh sach case fail va next action.
- Neu fail do rank thap: tao backlog Phase 4 rerank.
- Neu fail do multi-hop/validity: tao backlog Phase 5.
- Neu fail do prompt/citation/refusal: tiep tuc Phase 6 iteration.

## 8. Metrics va gate

| Metric | Cach doc | Gate de chot prompt/runtime |
|---|---|---|
| Required fact recall | Ty le required facts pass threshold | Cao hon deterministic baseline ro rang |
| Forbidden claim rate | Ty le forbidden claims bi trigger | Phai gan 0; voi legal/penalty nen = 0 |
| Citation recall | Expected citations duoc emit | Tang theo answer quality |
| Citation precision | Citation emit co dung expected/context | Cao; khong chap nhan citation ao |
| Refusal accuracy | Refuse dung answerable/unanswerable | Dac biet 15 refusal cases phai cao |
| Internal term leak rate | Co lo `chunk`, `indexed`, `corpus_v1` | = 0 |
| Missing response count | Case khong co output | = 0 |

Khong dat gate thi khong noi production.

## 9. Failure triage

Moi failed case can ghi:

- `case_id`
- `question`
- `reasoning_type`
- `answerable`
- `expected_citations`
- `retrieved_chunk_ids`
- `actual_citations`
- `missing_facts`
- `triggered_forbidden_claims`
- `refusal_expected`
- `refusal_actual`
- `suggested_next_action`

Suggested next action values:

- `fix_prompt`
- `fix_context_formatting`
- `fix_citation_sanitation`
- `fix_refusal_policy`
- `increase_top_k`
- `phase4_rerank_candidate`
- `phase5_graph_validity_candidate`
- `gold_case_review`

## 10. Tracking board

| ID | Work item | Owner | Status | Evidence |
|---|---|---|---|---|
| P6-01 | Inventory answer runtime va citation metadata | Codex | Todo | Notes in PR/report |
| P6-02 | Implement `research/answer_generation.py` skeleton | Codex | Todo | `--help` works |
| P6-03 | Implement deterministic baseline | Codex | Todo | 120-row `responses.jsonl` |
| P6-04 | Implement citation sanitation | Codex | Todo | Unit test pass |
| P6-05 | Extend answer evaluator report writers | Codex | Todo | JSON/MD/CSV/failures emitted |
| P6-06 | Add tests | Codex | Todo | `pytest` pass |
| P6-07 | Run full deterministic benchmark | Codex | Todo | Report in phase6 output dir |
| P6-08 | Add LLM variants if configured | Codex | Todo | Variant reports |
| P6-09 | Write Phase 6 decision note | Codex | Todo | MD decision file |

Status values:

- `Todo`
- `In progress`
- `Blocked`
- `Done`

## 11. Test plan

Unit tests:

- [ ] `load_cases` voi 3 split Gold v2.
- [ ] Response schema validation.
- [ ] Missing response fail closed.
- [ ] Citation sanitation removes citation outside context.
- [ ] Unanswerable case emits refusal.
- [ ] Internal term leak detector flags banned terms.
- [ ] Failure bucket classification.

Integration tests:

- [ ] Generate responses for a 2-case temp gold file.
- [ ] Evaluate generated responses.
- [ ] Write JSON/MD/CSV outputs.

Regression tests:

- [ ] Existing Gold v2 tests still pass.
- [ ] Retrieval tests still pass.
- [ ] Full test suite still pass.

Commands:

```powershell
py -3 -m pytest tests/test_gold_v2.py -q
py -3 -m pytest tests/test_retrieval_eval.py tests/test_research_ablation.py -q
py -3 -m pytest tests/test_answer_generation.py -q
py -3 -m pytest -q
```

## 12. Done criteria

Phase 6 duoc coi la xong khi:

- [ ] Co command sinh response benchmark tai lap duoc.
- [ ] Co command evaluate answer/citation/refusal tai lap duoc.
- [ ] Co report JSON/MD/CSV/failures cho 120 Gold v2 cases.
- [ ] Co ket luan variant/runtime tot nhat.
- [ ] Co failure triage ro neu chua dat gate.
- [ ] Full tests pass.
- [ ] Khong doi production/default retriever trong task nay.

## 13. Next sau Phase 6

Neu answer/citation/refusal dat:

1. Tao task production rieng de kiem tra runtime/app hien dung retriever nao.
2. Neu can, doi production default sang `bm25_baseline` voi regression tests va rollback note.
3. Noi answer runtime vao app/API neu chua co.

Neu khong dat:

1. Neu loi generation: lap Phase 6 iteration cho prompt/schema/sanitation/refusal.
2. Neu loi rank thap: tao task Phase 4 rerank.
3. Neu loi multi-hop/validity: tao task Phase 5 graph/validity.
4. Neu loi gold data: tao task review/correction rieng, khong sua am tham.
