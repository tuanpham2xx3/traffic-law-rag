# Traffic-RAG - Retrieval Evaluation + BM25 Hardening

Tai lieu nay la plan thuc thi cho phase tiep theo sau OCR validity corpus. Muc tieu la lam chac location/citation retrieval va BM25 baseline truoc khi dua hybrid/vector vao runtime.

Phase hien tai:

```text
Retrieval Evaluation + BM25 Hardening
```

Chua thuoc phase nay:

```text
Production Hybrid
Graphiti
LangGraph
Agent Runtime
```

---

## 1. Corpus candidate

Freeze corpus candidate hien tai:

```text
data/laws/preprocessed/_runs/ocr_auto_duel_vie_validity_chunks
```

Trang thai:

| Metric | Value |
|---|---:|
| Chunks | 4822 |
| Unique chunk IDs | 4822 |
| Verified chunks | 4822 |
| Unverified chunks | 0 |
| Validity reference validation | pass |

Nguyen tac:

- Khong sua OCR output nua tru khi co blocker bug.
- Moi thay doi retrieval phai eval tren corpus candidate nay.
- Neu OCR/chunking thay doi lam drift chunk ID, evaluator phai uu tien canonical location hon raw ordinal chunk ID.

---

## 2. Eval families

Eval set can co 30-50 query ban dau, chia rieng thanh cac family:

| Type | Muc dich | Gate |
|---|---|---|
| `exact_citation_lookup` | Query co citation ro, expect dung doc/article/clause/point | P0 |
| `amendment_mapping_lookup` | Query hoi noi dung bi sua doi, expect chunk trong van ban sua doi | P0 |
| `validity_lookup` | Query hoi hieu luc/ngay ap dung/hien hanh/future/conditional | P0 |
| `natural_scenario_lookup` | Query doi thuong, dien dat tu nhien | P1 diagnostic |

Gate gan 100% chi ap dung cho `exact_citation_lookup` tren canonical location, khong ap dat cho query amendment mapping hoac natural scenario.

### Gold schema

Moi eval item nen co:

```yaml
- id: nd168_d32_k1_b_exact
  type: exact_citation_lookup
  query: "diem b khoan 1 Dieu 32 Nghi dinh 168"
  query_date: "2026-07-06"
  expected_chunk_id: "ND-168-2024::dieu_32::khoan_1::diem_b::0583"
  expected_location:
    doc_id: "ND-168-2024"
    article: "32"
    clause: "1"
    point: "b"
  note: "Exact citation lookup; semantic/vector must not override."
```

Fields supported:

- `id`
- `type`
- `query`
- `query_date`
- `expected_chunk_id`
- `accepted_chunk_ids`
- `expected_location`
- `expected_validity`
- `expected_relation_type`
- `note`

### Seed cases

```yaml
- id: nd168_d32_k1_b_exact
  type: exact_citation_lookup
  query: "diem b khoan 1 Dieu 32 Nghi dinh 168"
  query_date: "2026-07-06"
  expected_chunk_id: "ND-168-2024::dieu_32::khoan_1::diem_b::0583"
  expected_location: {doc_id: "ND-168-2024", article: "32", clause: "1", point: "b"}

- id: nd238_d20_k5_n_amendment
  type: amendment_mapping_lookup
  query: "diem n khoan 5 Dieu 20 Nghi dinh 238"
  query_date: "2026-07-06"
  expected_chunk_id: "ND-238-2026::dieu_7::khoan_1::diem_dd::0017"
  expected_relation_type: "amends"
  note: "Query noi Dieu 20 cua van ban bi sua doi; expected la chunk Dieu 7 cua ND-238."

- id: nd238_d26_k7_l_amendment
  type: amendment_mapping_lookup
  query: "diem l khoan 7 Dieu 26 Nghi dinh 238"
  query_date: "2026-07-06"
  expected_chunk_id: "ND-238-2026::dieu_9::khoan_1::diem_l::0031"
  expected_relation_type: "amends"
  note: "Query noi Dieu 26 cua van ban bi sua doi; expected la chunk Dieu 9 cua ND-238."

- id: nd168_emissions_conditional_validity
  type: validity_lookup
  query: "diem b khoan 1 Dieu 32 Nghi dinh 168 co hieu luc khi nao"
  query_date: "2026-07-06"
  expected_chunk_id: "ND-168-2024::dieu_32::khoan_1::diem_b::0583"
  expected_validity:
    status_hint: "conditional_effective_date"
    conditional_special_case: true
```

---

## 3. Canonical location evaluator

Khong chi cham bang raw `chunk_id`, vi OCR moi co the lam drift ordinal ID.

Canonical match gom:

```text
doc_id
article
clause
point
text span / snippet khi can
```

Policy:

- Exact citation parse duoc va match duy nhat: hard match thang BM25/vector.
- Exact citation parse duoc nhung khong tim thay: fail closed, khong am tham fallback semantic.
- Exact citation parse duoc nhung co nhieu candidate: return/log `ambiguous`, khong doan.
- Exact citation top-1 sai nang hon no-match.

Confusion labels:

| Label | Meaning |
|---|---|
| `missing` | Khong co ket qua dung trong top-k |
| `wrong_doc` | Sai van ban |
| `wrong_article` | Dung doc nhung sai Dieu |
| `wrong_clause` | Dung Dieu nhung sai Khoan |
| `wrong_point` | Dung Khoan nhung sai Diem |
| `ambiguous` | Nhieu candidate khong du confidence |
| `validity_wrong` | Retrieval/evidence dung chunk nhung sai trang thai hieu luc |
| `gold_unclear` | Gold chua du ro |

---

## 4. Metrics and gates

Metrics:

```text
Recall@1
Recall@5
Recall@10
MRR@10
doc_id match
article match
clause match
point match
confusion table
```

P0 gate:

- `exact_citation_lookup`: near 100% location lookup, uu tien Recall@1/MRR hon aggregate Recall@10.
- `amendment_mapping_lookup`: accepted chunk/location phai dung relation sua doi, khong chi dung doc.
- `validity_lookup`: phai dung evidence va trang thai hieu luc theo `query_date`.
- No wrong top-1 citation cho exact citation.
- Exact citation ambiguity phai fail closed.

P1 diagnostic:

- `natural_scenario_lookup` theo doi Recall/MRR, khong cho bu diem P0.

Default `query_date` neu item khong khai bao:

```text
2026-07-06
```

---

## 5. BM25 modes

So sanh 3 mode tren cung eval set:

| Mode | Content |
|---|---|
| `text_only` | Chi `text` chunk goc |
| `enriched_text_lite` | `text` + `doc_id` + title + article/khoan/diem path |
| `enriched_text_full` | lite + validity/effective/status/source metadata |

Risk:

- `enriched_text_full` co the thang do leak metadata/title/status, khong phai vi semantic text tot hon.
- Khong chon full lam default neu no lam hong exact citation hoac overfit validity gold.

Expected default candidate:

```text
enriched_text_lite
```

`enriched_text_full` chi nen uu tien cho query hoi hieu luc/thoi gian neu eval chung minh co loi.

---

## 6. Query normalization

Search phai chay ca:

```text
original_query
normalized_query
```

Normalization seed:

| Input | Output |
|---|---|
| `nghi dinh 168` | `ND-168-2024` |
| `nghi dinh 238` | `ND-238-2026` |
| `dieu 32 khoan 1 diem b` | `dieu_32 khoan_1 diem_b` |
| `hieu luc`, `co hieu luc`, `ap dung tu` | `effective_date validity` |
| `xe may` | `xe mo to, xe gan may` |
| `xi nhan` | `tin hieu bao re` |
| `vuot den do` | `khong chap hanh hieu lenh den tin hieu giao thong` |
| `kiem dinh khi thai xe may` | `kiem dinh khi thai xe mo to, xe gan may` |

Can log normalization applied de debug false positive.

---

## 7. Metadata-aware rerank

Sau BM25 top-k, rerank nhe bang metadata:

Positive signals:

- exact `doc_id` match
- exact article match
- exact clause/khoan match
- exact point/diem match
- `effective_date` / `status_hint` match khi query hoi validity
- `official_source_refs` va `effective_date_verified` khi query hoi moc phap ly

Negative signals:

- `future_effective` penalty neu user hoi luat hien hanh tai query date.
- `conditional_effective_date` phai duoc tra nhu conditional, khong coi nhu active global.

Hard invariant:

```text
semantic/vector must not override exact citation hard match
```

---

## 8. Re-eval matrix

Moi thay doi phai so sanh:

| Run | Purpose |
|---|---|
| old runtime corpus | baseline hien hanh |
| OCR validity corpus before normalization/rerank | baseline candidate |
| OCR validity corpus after normalization/rerank | candidate improved |
| BM25 text_only | content-only control |
| BM25 enriched_text_lite | likely default |
| BM25 enriched_text_full | validity-heavy diagnostic |

Report outputs:

```text
data/laws/eval/retrieval_bm25_hardening/report.json
data/laws/eval/retrieval_bm25_hardening/report.md
data/laws/eval/retrieval_bm25_hardening/failures.md
```

---

## 9. Hybrid retrieval gate

Chi bat hybrid sau khi BM25 hard gates pass.

Hybrid design later:

```text
BM25 top 50
Vector top 50
Merge candidates
Rerank by citation/location/metadata
Final top 10
```

Hybrid dung chu yeu cho `natural_scenario_lookup`.

Rules:

- Vector khong override exact citation.
- Neu exact parser kich hoat va co hard match, semantic chi duoc rerank trong tap candidate phu hop location hoac khong chay.
- Negative tests phai bao gom citation khong ton tai, ambiguous citation, query truoc/sau ngay hieu luc, van ban future-effective.

---

## 10. Checklist

- [x] Freeze OCR validity corpus candidate path.
- [x] Tao eval set 30-50 cau voi 4 family.
  - Seed fixture da tao: `tests/fixtures/retrieval-bm25-hardening-gold.yaml` voi 7 case ban dau.
  - Gold v2 dev/validation da migrate thanh `tests/fixtures/retrieval-bm25-hardening-gold-v2-dev-validation.yaml`: 87 source case dung duoc tu 90 input, emit 222 eval case gom 87 natural/validity case + 135 exact-citation subcase, 3 refusal skip, 15 chunk refs remap bang canonical location.
  - Seed fixture giu du 4 family, gom `amendment_mapping_lookup`; Gold v2 dev/validation hien co 3 family vi migration khong emit amendment family tu source set.
  - Failure review theo domain/family da ghi tai `data/laws/eval/retrieval_bm25_hardening_gold_v2_dev_validation/candidate_failure_triage.md`; sealed test khong dung de tune.
- [x] Dinh nghia canonical location evaluator doc/article/clause/point/text span.
- [x] Them `query_date` vao validity eval.
- [x] Chay location/citation eval tren corpus candidate.
  - Gold v2 exact-citation subcases: 135/135 pass, location accuracy 1.000.
- [x] Build BM25 3 mode: `text_only`, `enriched_text_lite`, `enriched_text_full`.
- [x] Xuat confusion table theo family.
- [x] Them query normalization deterministic.
  - Hien chi dung trong eval strategy `normalized`; chua promote lam default vi R@10 giam tren Gold v2 dev/validation.
- [x] Them metadata-aware rerank.
  - Hien chi dung trong eval strategy `normalized_rerank`; chua promote lam default vi chua vuot `base`.
- [x] Re-eval old runtime vs OCR validity candidate.
  - Old runtime corpus: `data/laws/chunks` voi 4076 chunks/7 docs.
  - OCR validity corpus: `data/laws/preprocessed/_runs/ocr_auto_duel_vie_validity_chunks` voi 4822 chunks/12 docs.
  - Ket luan hien tai: OCR validity corpus pass exact-citation va best BM25 combo da ngang old runtime best combo; aggregate matrix van thap hon do diagnostic modes, chua promote runtime/default.
- [x] Chon BM25 mode default dua tren P0 gate, khong dua tren aggregate score.
  - Default runtime van giu `bm25_safe_router`.
  - Candidate opt-in da wire: `RETRIEVER_VARIANT=bm25_validity_candidate`, `RETRIEVER_BM25_TEXT_MODE=text_only`, `RETRIEVER_QUERY_DATE=YYYY-MM-DD`.
  - Candidate nay dung `normalized_rerank` de match combo eval tot nhat `text_only::normalized_rerank`; chua promote lam default vi aggregate OCR validity van thap hon old runtime.
  - Decision da chot: khong promote default; `bm25_validity_candidate` chi explicit opt-in sau smoke/hygiene pass.
- [x] Chi thiet ke hybrid sau khi BM25 P0 pass.
  - Design-only artifact: `docs/03-corpus-data/traffic-rag-hybrid-retrieval-design.md`.
  - Chua build hybrid/vector retrieval, chua promote runtime/default.
- [x] Build runtime candidate release route sau khi retrieval eval pass.
  - Da co route runtime opt-in, observability fields gom `bm25_text_mode`, `filters.query_strategy`, `filters.query_date`.
  - Runtime smoke gate tren release corpus da pass cho non-exact BM25 families; exact citation tiep tuc duoc bao ve bang lookup/location gate rieng.
- [x] Cho phep Phase 10 rollout config nhan `bm25_validity_candidate` nhu explicit opt-in candidate.
  - Default Phase 10 candidate van la `routed_intent_rerank`.
  - Control/rollback van bat buoc la `bm25_safe_router`.
  - Chua promote runtime/default.

Implementation entrypoints da co:

```powershell
py -3 -m traffic_corpus.chunking.eval `
  --gold tests/fixtures/retrieval-bm25-hardening-gold.yaml `
  --chunks data/laws/preprocessed/_runs/ocr_auto_duel_vie_validity_chunks/corpus_v1_chunks.jsonl `
  --lookup-index data/laws/preprocessed/_runs/ocr_auto_duel_vie_validity_chunks/corpus_v1_lookup.json `
  --bm25-index data/laws/preprocessed/_runs/ocr_auto_duel_vie_validity_chunks/corpus_v1_bm25.json `
  --out-dir data/laws/eval/retrieval_bm25_hardening `
  --bm25-text-modes text_only,enriched_text_lite,enriched_text_full
```

Output moi:

```text
data/laws/eval/retrieval_bm25_hardening/report.json
data/laws/eval/retrieval_bm25_hardening/report.md
data/laws/eval/retrieval_bm25_hardening/failures.md
```

Gold v2 reuse command:

```powershell
py -3 -m traffic_corpus.chunking.gold_v2_migrate

py -3 -m traffic_corpus.chunking.eval `
  --gold tests/fixtures/retrieval-bm25-hardening-gold-v2-dev-validation.yaml `
  --chunks data/laws/preprocessed/_runs/ocr_auto_duel_vie_validity_chunks/corpus_v1_chunks.jsonl `
  --lookup-index data/laws/preprocessed/_runs/ocr_auto_duel_vie_validity_chunks/corpus_v1_lookup.json `
  --bm25-index data/laws/preprocessed/_runs/ocr_auto_duel_vie_validity_chunks/corpus_v1_bm25.json `
  --out-dir data/laws/eval/retrieval_bm25_hardening_gold_v2_dev_validation `
  --bm25-text-modes text_only,enriched_text_lite,enriched_text_full `
  --bm25-query-strategies base,normalized,normalized_rerank
```

Gold v2 dev/validation result on OCR validity corpus:

Migration:

| Metric | Value |
|---|---:|
| Input cases | 90 |
| Source cases converted | 87 |
| Emitted eval cases | 222 |
| Exact citation subcases | 135 |
| Natural scenario cases | 53 |
| Validity cases | 34 |
| Skipped refusal/unanswerable | 3 |
| Remapped chunk refs | 15 |

Eval:

| Metric | Value |
|---|---:|
| Total eval rows | 918 |
| Overall accuracy | 0.870 |
| Exact citation accuracy | 1.000 |
| BM25 Recall@10 | 0.848 |
| BM25 MRR@10 | 0.643 |

| Mode | Cases | R@10 |
|---|---:|---:|
| `text_only` | 261 | 0.874 |
| `enriched_text_lite` | 261 | 0.851 |
| `enriched_text_full` | 261 | 0.820 |

| Query strategy | Cases | R@10 | Decision |
|---|---:|---:|---|
| `base` | 261 | 0.847 | Keep as default |
| `normalized` | 261 | 0.835 | Eval only |
| `normalized_rerank` | 261 | 0.862 | Best OCR candidate, still eval only |

Best observed combo:

| Combo | Cases | R@10 |
|---|---:|---:|
| `text_only::base` | 87 | 0.862 |
| `text_only::normalized` | 87 | 0.862 |
| `text_only::normalized_rerank` | 87 | 0.897 |

Old runtime baseline command:

```powershell
py -3 -m traffic_corpus.chunking.gold_v2_migrate `
  --chunks data/laws/chunks/corpus_v1_chunks.jsonl `
  --out tests/fixtures/retrieval-bm25-hardening-gold-v2-dev-validation-old-runtime.yaml `
  --report-json data/laws/eval/retrieval_bm25_hardening_old_runtime/gold_v2_migration_report.json `
  --report-md data/laws/eval/retrieval_bm25_hardening_old_runtime/gold_v2_migration_report.md

py -3 -m traffic_corpus.chunking.eval `
  --gold tests/fixtures/retrieval-bm25-hardening-gold-v2-dev-validation-old-runtime.yaml `
  --chunks data/laws/chunks/corpus_v1_chunks.jsonl `
  --lookup-index data/laws/chunks/corpus_v1_lookup.json `
  --bm25-index data/laws/chunks/corpus_v1_bm25.json `
  --out-dir data/laws/eval/retrieval_bm25_hardening_old_runtime `
  --bm25-text-modes text_only,enriched_text_lite,enriched_text_full `
  --bm25-query-strategies base,normalized,normalized_rerank
```

Old runtime vs OCR validity:

| Corpus | Chunks | Docs | Exact citation | BM25 R@10 | BM25 MRR@10 | Best combo |
|---|---:|---:|---:|---:|---:|---|
| Old runtime `data/laws/chunks` | 4076 | 7 | 1.000 | 0.879 | 0.680 | `text_only::base` / `text_only::normalized` / `text_only::normalized_rerank` at 0.897 |
| OCR validity candidate | 4822 | 12 | 1.000 | 0.848 | 0.643 | `text_only::normalized_rerank` at 0.897 |

Family comparison:

| Family | Old runtime R@10 | OCR validity R@10 | Decision |
|---|---:|---:|---|
| `exact_citation_lookup` | 1.000 | 1.000 | No regression |
| `natural_scenario_lookup` | 0.853 | 0.862 | OCR slightly better |
| `validity_lookup` | 0.918 | 0.827 | OCR regression remains in aggregate; best combo is acceptable candidate |

Observed regression pattern:

- Validity regression concentrates in `validity_lookup`, not exact citation.
- OCR validity corpus adds newer amending/future documents; BM25 often retrieves TT-51/TT-105/ND-241/TT-13 chunks ahead of the original effective/repeal article.
- Some OCR output includes appendix/form-template noise such as `[Cần điền thông tin]`, `Mặt trước`, `Mặt sau`, and pseudo articles like `Điều 1. Quyết định này có hiệu lực từ ngày ký`, which can compete with real legal validity clauses.
- Heading-aware rerank, stronger explicit-doc boost, and query-date demotion for future-effective distractors improve OCR best combo from 0.862 to 0.897, matching old runtime best combo; keep it eval-only under `normalized_rerank` until runtime candidate wiring is explicit.

Decision:

```text
Do not promote OCR validity corpus/runtime candidate as default yet.
Runtime candidate route is now explicit and opt-in only.
Keep old runtime/default; `bm25_validity_candidate` may be selected only by explicit rollout config after smoke evidence is reviewed.
```

Runtime candidate flags:

```powershell
$env:RETRIEVER_VARIANT="bm25_validity_candidate"
$env:RETRIEVER_BM25_TEXT_MODE="text_only"
$env:RETRIEVER_QUERY_DATE="2026-07-06"
```

Rollback flags:

```powershell
$env:RETRIEVER_VARIANT="bm25_safe_router"
Remove-Item Env:\RETRIEVER_BM25_TEXT_MODE -ErrorAction SilentlyContinue
Remove-Item Env:\RETRIEVER_QUERY_DATE -ErrorAction SilentlyContinue
```

Runtime candidate smoke command:

```powershell
py -3 -m traffic_eval.gates.bm25_validity_candidate_smoke `
  --release-dir data/laws/runtime/corpus/current `
  --gold tests/fixtures/retrieval-bm25-hardening-gold-v2-dev-validation.yaml `
  --out-dir data/laws/eval/retrieval_bm25_validity_candidate_smoke `
  --max-latency-p95-ms 1000 `
  --ci
```

Runtime candidate smoke result:

| Metric | Control `bm25_safe_router` | Candidate `bm25_validity_candidate` |
|---|---:|---:|
| Cases | 87 | 87 |
| Scope | non-exact BM25 families | non-exact BM25 families |
| Recall@1 | 0.552 | 0.563 |
| Recall@10 | 0.851 | 0.897 |
| MRR@10 | 0.644 | 0.678 |
| Empty result rate | 0.000 | 0.000 |
| p95 latency ms | 106.062 | 281.435 |
| `natural_scenario_lookup` R@10 | 0.830 | 0.887 |
| `validity_lookup` R@10 | 0.882 | 0.912 |

Decision: `candidate_smoke_pass`.

Artifacts:

```text
data/laws/eval/retrieval_bm25_validity_candidate_smoke/report.json
data/laws/eval/retrieval_bm25_validity_candidate_smoke/runs.jsonl
data/laws/eval/retrieval_bm25_validity_candidate_smoke/summary.md
data/laws/eval/retrieval_bm25_validity_candidate_smoke/decision.md
```

Sealed `evals/gold/test.yaml` is not used for tuning this hardening phase. It can be converted only as a diagnostic holdout run with an explicit command.

---

## 11. RAG Answer Hygiene Gate for `bm25_validity_candidate`

Status:

```text
RAG Answer Hygiene Gate for bm25_validity_candidate: pass
```

Goal:

- Test runtime answer path, not retrieval ranking.
- Run through `ProductionRuntime.answer()`.
- Keep `bm25_validity_candidate` explicit opt-in.
- Fail closed on unsafe answer behavior.
- Do not promote runtime/default.
- Do not start BM25+vector hybrid until this gate passes.

Planned entrypoint:

```text
traffic_eval/gates/bm25_validity_answer_hygiene_gate.py
```

Related runtime surfaces:

```text
traffic_rag/runtime/__init__.py              # ProductionRuntime.answer()
traffic_rag/runtime/source_verification.py   # citation/source/validity verification
traffic_rag/runtime/retriever.py             # bm25_validity_candidate route
tests/test_traffic_rag_runtime_api.py        # runtime answer safety patterns
```

### Scope

Do now:

- Build a small runtime-answer gate around `ProductionRuntime.answer()`.
- Force/select `bm25_validity_candidate` in the test runtime config.
- Use mock provider responses to cover clean and dirty answer paths.
- Validate only user-visible response surfaces for internal-term leaks.
- Write auditable artifacts: `report.json`, `runs.jsonl`, `summary.md`, `decision.md`.
- Add `--ci` so blocked hygiene returns non-zero.

Do not do in this phase:

- Do not build hybrid/vector retrieval yet.
- Do not promote `bm25_validity_candidate` as default.
- Do not build a full LLM judge.
- Do not scan all metadata blindly; scan response surface and public artifacts only.
- Do not sanitize a bad answer into a pass. Bad answer means blocked/fail-closed.

### Internal-Term Leak Detector

Detector should normalize text and scan user-visible answer/error surfaces for internal retrieval terms.

Block examples:

```text
chunk
chunks
indexed
theo nguon indexed
trong chunk
retrieved context
context_used
metadata
corpus
vector
BM25
embedding
rerank
```

Important allowance:

- Do not ban the Vietnamese word `nguon` by itself.
- Do not fail just because private report/meta contains field names like `retrieved_chunk_ids`; those are not user-visible answer text.
- If a user-visible answer contains internal retrieval mechanics, gate fails. No sanitizer rescue.

### Smoke Set

Minimum targeted cases:

| Family | Case | Expected |
|---|---|---|
| Citation happy path | `diem b khoan 1 Dieu 32 Nghi dinh 168 quy dinh gi?` | Answer cites the correct source, no internal terms |
| Validity happy path | `quy dinh nay hien da co hieu luc chua?` with `query_date=2026-07-06` | Temporal answer only if cited chunk has verified validity metadata |
| Fallback/refusal | Missing/unsupported legal penalty query | Controlled fallback/refusal, no invented penalty |
| Light scenario | `xe may khong kiem dinh khi thai bi phat khi nao?` | Answer from source if enough evidence, otherwise controlled fallback |
| Empty citation | Provider returns answer with no citations | Fail closed |
| Outside citation | Provider cites id outside retrieved context | Fail closed |
| Internal leak | Provider answer says `theo nguon indexed` / `trong chunk nay` | Fail closed |
| Missing validity | Temporal answer cites chunk without `effective_date_verified` | Fail closed |
| Hallucinated claim with valid citation | Provider cites allowed chunk but adds unsupported legal claim | Block or mark hygiene gate blocked; do not treat as verified success |
| Cache hit | Verified answer is cached and replayed | Same safe answer, no provider call, no raw query leak |
| Stale cache/fingerprint | Corpus/runtime identity changes | Cache miss; no stale answer reuse |
| Deterministic path | Deterministic traffic-light answer | Still source-verified and leak-free |

### Gate Checks

Required checks:

- `retriever_variant == bm25_validity_candidate` for candidate cases.
- `ok == true` only when `source_verdict == passed`.
- Answered legal conclusion must have non-empty citations.
- Citation ids must be subset of retrieved/context ids.
- Temporal answers must have verified effective-date metadata.
- Internal-term detector returns no user-visible leak.
- Fallback/refusal is controlled when source is insufficient.
- Failure paths are not cached as verified answers.
- Cache hits preserve answer/citation/source-verification invariants.
- Artifacts do not contain raw prompt, provider payload, API key, or full raw query text.

Initial pass criteria:

```text
answer_hygiene_decision == candidate_answer_hygiene_pass
source_pass_rate == 1.0
internal_term_leak_count == 0
citation_outside_context_count == 0
empty_answer_citation_count == 0
temporal_missing_validity_count == 0
unsafe_provider_output_cached_count == 0
```

Decision policy:

- `candidate_answer_hygiene_pass`: all checks pass.
- `candidate_answer_hygiene_blocked`: any safety/hygiene check fails.
- A blocked gate does not imply retrieval rollback; it means fix answer/runtime/verifier before hybrid.

Implementation order:

1. [x] Add tiny fixtures and gate runner.
2. [x] Add internal-term response-surface detector.
3. [x] Run clean/dirty mock-provider cases through `ProductionRuntime.answer()`.
4. [x] Add cache hit/stale checks.
5. [x] Write artifacts and docs result.
6. [x] Commit.

Gate result:

```text
answer_hygiene_decision == candidate_answer_hygiene_pass
source_pass_rate == 1.0
internal_term_leak_count == 0
citation_outside_context_count == 0
empty_answer_citation_count == 0
temporal_missing_validity_count == 0
unsafe_provider_output_cached_count == 0
```

Artifacts:

```text
data/laws/eval/bm25_validity_answer_hygiene_gate/report.json
data/laws/eval/bm25_validity_answer_hygiene_gate/runs.jsonl
data/laws/eval/bm25_validity_answer_hygiene_gate/summary.md
data/laws/eval/bm25_validity_answer_hygiene_gate/decision.md
```

Smoke coverage now includes exact citation, dated validity, controlled fallback/refusal, light scenario, dirty empty citation, dirty outside citation, internal retrieval-term leak, missing validity metadata, hallucinated money claim with valid citation, cache hit, stale corpus fingerprint cache miss, and deterministic traffic-light answer.

Additional retrieval closeout evidence:

- Seed P0 candidate combo `text_only::normalized_rerank` pass 5/5 BM25 seed cases:
  - `amendment_mapping_lookup`: 2/2 pass.
  - `validity_lookup`: 2/2 pass, including future/conditional effective-date seed cases.
  - `natural_scenario_lookup`: 1/1 pass.
- Gold v2 dev/validation candidate combo `text_only::normalized_rerank` remains diagnostic:
  - `natural_scenario_lookup`: 47/53 pass.
  - `validity_lookup`: 31/34 pass.
  - Candidate best combo ties old runtime best combo at R@10 `0.897`; aggregate matrix remains below old runtime and is not used to promote default.

---

## 12. Definition of Done

Phase nay done khi:

- [x] 4822/4822 chunks verified.
- [x] Validity reference validation pass.
- [x] `exact_citation_lookup` khong co wrong top-1 citation tren Gold v2 dev/validation derived exact set.
- [x] `exact_citation_lookup` Recall@10 gan 100% tren canonical location tren Gold v2 dev/validation derived exact set.
- [x] `amendment_mapping_lookup` dung relation/chunk sua doi tren targeted seed P0 candidate combo.
- [x] `validity_lookup` dung query date, future/conditional khong bi tra nhu active global tren targeted seed P0 candidate combo.
- [x] BM25 selected candidate combo matches old runtime best-combo Recall@10; aggregate diagnostic matrix remains lower and blocks default promotion.
  - Current status: aggregate matrix remains below old runtime (`0.848` OCR validity vs `0.879` old runtime BM25 R@10), but best combo is now tied (`0.897` vs `0.897`).
- [x] Location/citation khong regression.
  - OCR validity and old runtime both report location accuracy `1.000`; Gold v2 exact-citation subcases remain 135/135 with R@10 `1.000`.
- [x] Runtime smoke test pass neu build release candidate.
  - `bm25_validity_candidate_smoke` pass tren release corpus hien tai cho natural/validity BM25 scope.
  - Exact citation khong cham bang runtime BM25 smoke vi da co lookup/location gate rieng va Gold v2 exact subcases da pass 135/135.
- [x] RAG Answer Hygiene Gate for `bm25_validity_candidate` pass.
  - Runtime answer path phai chay qua `ProductionRuntime.answer()`, khong chi retrieval smoke.
  - Khong lo cac tu noi bo nhu `chunk`, `indexed`, `theo nguon indexed`, `retrieved context`, `BM25`, `vector`, `embedding`, `rerank` tren response surface.
  - Citation/validity/fallback/cache fail-closed theo gate checks o muc 11.
  - Decision: `candidate_answer_hygiene_pass`.
  - Artifacts: `data/laws/eval/bm25_validity_answer_hygiene_gate/`.

---

## 13. Next Phase: Shadow Evidence Before Promotion

Status:

```text
shadow-only / no default change
```

Phase BM25 Candidate Stabilization is complete. `bm25_validity_candidate` is ready for controlled opt-in rollout and paired shadow evaluation. It is not promoted as the production default.

Note: sau khi phase shadow/controlled rollout nay done, buoc tiep theo la vao phan thong bao/owner notification voi artifacts va decision kem theo; khong tu dong promote production default.

Current state:

- BM25 hardening: DONE.
- Answer hygiene: DONE.
- Runtime candidate opt-in: DONE.
- Hybrid/vector: DESIGN ONLY.
- Production default: NOT PROMOTED.
- Production default and rollback remain `bm25_safe_router`.

### Critic Review Summary

Two independent read-only critics reviewed the next-step plan.

Critic A objections:

- Default promotion is premature because the aggregate OCR validity BM25 matrix remains below old runtime (`0.848` vs `0.879`), even though the selected best combo ties old runtime at `0.897`.
- Generic Phase 10 evidence is not enough for BM25 default promotion; it must bind `bm25_validity_candidate`, `text_only`, `normalized_rerank`, release corpus fingerprint, rollout config fingerprint, and rollback retriever.
- Runtime smoke currently skips exact citation by design unless `--include-exact-citation` is used; default promotion must include exact-citation runtime evidence.
- Answer hygiene is necessary but synthetic because it uses mock provider/retriever fixtures; live or recorded production-context samples are still required before promotion.
- A non-tuned holdout or production shadow evidence gate is required before any default switch.

Critic B objections:

- Do not collapse shadow eval, promotion, and hybrid/vector into one step.
- Hybrid/vector remains design-only; it must not become default until a dedicated fresh gate beats `bm25_safe_router` on retrieval quality and latency.
- Phase 10 currently blocks promotion without real deployment evidence and owner approval.
- `bm25_validity_candidate` smoke pass supports shadow/controlled rollout, not default promotion, especially while exact citation was skipped in the runtime smoke and candidate latency is higher than control.

### Shadow-Only Goal

Collect paired evidence while continuing to serve the control path:

```text
served path: bm25_safe_router
shadow candidate: bm25_validity_candidate
candidate text mode: text_only
candidate strategy: normalized_rerank
rollback retriever: bm25_safe_router
```

No user-visible production default changes are allowed in this phase.

### Required Entry State

- Default and rollback retriever remain `bm25_safe_router`.
- Candidate retriever is feature-flagged/opt-in only.
- `bm25_validity_candidate_smoke` passes, rerun with `--include-exact-citation --ci` before any promotion decision.
- `bm25_validity_answer_hygiene_gate --ci` passes.
- Hybrid/vector remains `hybrid_design_only` unless a separate dedicated gate passes.
- Phase 10 remains blocked until real deployment evidence is supplied.

### Shadow Artifacts

Next implementation target:

```text
traffic_eval/gates/bm25_validity_shadow_gate.py
```

Required artifacts:

```text
data/laws/eval/bm25_validity_shadow_gate/report.json
data/laws/eval/bm25_validity_shadow_gate/runs.jsonl
data/laws/eval/bm25_validity_shadow_gate/summary.md
data/laws/eval/bm25_validity_shadow_gate/decision.md
```

Implemented gate:

```text
traffic_eval/gates/bm25_validity_shadow_gate.py
```

Current run artifact:

```text
data/laws/eval/bm25_validity_shadow_gate/
```

Current decision:

```text
bm25_validity_shadow_blocked
```

Run summary:

- `bm25_safe_router` remained the served/control path.
- `bm25_validity_candidate` was evaluated only as shadow.
- Exact-citation cases were included.
- Candidate recall@10: `0.3738738738738739`.
- Control recall@10: `0.8288288288288288`.
- Pass-to-fail regressions: `107`.
- Wrong top-1 exact citations: `135`.
- Validity regressions: `0`.
- Source verification pass rate: `1.0`.
- Candidate p95/control p95 ratio: `2.29493192284295`.

Blocked checks:

- `exact_no_wrong_top1`
- `exact_recall_at_10_gate`
- `no_pass_to_fail_regressions`
- `latency_ratio_gate`
- `owner_approval_present`

Conclusion: Phase 13 shadow gate implementation and artifact generation are done, but the rollout decision is blocked. `bm25_validity_candidate` must remain opt-in/shadow-only. Production default and rollback stay on `bm25_safe_router`. The next step is owner notification with the blocked decision and artifacts; no automatic canary or default promotion is allowed.

Per-request artifact fields must be privacy-safe and include:

- `request_id`
- `query_sha256`
- `served_retriever`
- `candidate_retriever`
- `control_retrieved_chunk_ids`
- `candidate_retrieved_chunk_ids`
- `source_verdict`
- `citation_outside_context_count`
- `unsupported_claim_count`
- `unverified_required_claim_count`
- `fallback_used`
- `rollback_used`
- `cache_hit`
- `latency_ms_by_stage`
- `trace_redaction_ok`

Forbidden artifact fields/text:

- raw query
- raw prompt
- provider payload
- API key or secret
- raw user content
- unredacted production trace

### Shadow Metrics

Required paired candidate/control metrics:

- exact-citation Recall@1 and Recall@10.
- validity Recall@10 and MRR@10.
- natural-scenario Recall@10 and MRR@10.
- source verification pass rate for answered responses.
- citation outside context count.
- empty citation count.
- temporal missing validity count.
- unsupported/hallucinated legal claim count.
- internal retrieval-term leak count.
- stale cache served count.
- runtime/provider error rate.
- fallback/refusal correctness.
- p95 and p99 latency, including ratio against control.
- rollback rehearsal result.

Aggregate pass must not hide family-level regressions.

### Promotion Gate

Allowed decisions:

```text
bm25_validity_shadow_keep_shadow
bm25_validity_shadow_advance_to_canary
bm25_validity_shadow_blocked
```

Only advance from shadow to canary if all are true:

- control remains served during shadow.
- candidate shows zero safety regressions.
- no wrong top-1 exact citation.
- no validity regression by family versus control.
- source verification remains 100% for answered responses.
- no internal retrieval-term leak.
- no stale cache answer.
- fallback/refusal behavior remains controlled.
- p95/p99 latency is within budget and ratio threshold.
- rollback rehearsal passes.
- owner approval explicitly names `bm25_validity_candidate` for canary/traffic change.

Default promotion is blocked unless BM25-specific promotion evidence is attached. Generic Phase 10 `runtime_default_candidate=true` is insufficient.

Required BM25 promotion evidence:

- `candidate_retriever == bm25_validity_candidate`.
- `control_retriever == bm25_safe_router`.
- `rollback_retriever == bm25_safe_router`.
- `bm25_text_mode == text_only`.
- `query_strategy == normalized_rerank`.
- release corpus manifest/fingerprint matches evaluated artifact.
- rollout config fingerprint matches evaluated artifact.
- exact-citation runtime smoke included and passes with no wrong top-1.
- validity lookup does not regress versus control by family.
- answer hygiene passes on mocked dirty cases and sampled real/shadow contexts.
- owner approval explicitly names `bm25_validity_candidate` default promotion.

Rollback/block triggers:

- any wrong top-1 exact citation.
- any citation outside retrieved/context ids.
- any source-verification miss on an answered response.
- any temporal validity miss.
- any internal retrieval-term leak.
- any stale cache answer.
- any unexplained validity-family regression.
- any unsafe provider output accepted/cached.
- any artifact redaction failure.

---

## 14. Next Fix: Location-Locked BM25 Validity Candidate

Status:

```text
implemented / shadow gate keep-shadow / no default promotion
```

Current production state remains unchanged:

- Production default: `bm25_safe_router`.
- Rollback retriever: `bm25_safe_router`.
- Existing `bm25_validity_candidate`: opt-in/shadow only.
- New candidate target: `bm25_validity_location_locked_candidate`.
- Hybrid/vector retrieval: design-only.

Implementation artifacts:

```text
traffic_rag/runtime/retriever.py
traffic_corpus/chunking/bm25.py
traffic_eval/gates/bm25_validity_shadow_gate.py
traffic_eval/gates/bm25_validity_location_locked_ablation.py
tests/test_retriever_runtime.py
tests/test_bm25_validity_shadow_gate.py
```

Evidence artifacts:

```text
data/laws/eval/bm25_validity_shadow_gate/
data/laws/eval/bm25_validity_shadow_gate_location_locked/
data/laws/eval/bm25_validity_location_locked_ablation/
```

Current location-locked shadow decision:

```text
bm25_validity_shadow_keep_shadow
```

Current location-locked shadow metrics:

- Candidate Recall@10: `0.9594594594594594`.
- Control Recall@10: `0.8288288288288288`.
- Pass-to-fail regressions: `0`.
- Wrong top-1 exact citations: `0`.
- Validity regressions: `0`.
- Source verification proxy: `1.0`.
- Candidate p95/control p95 ratio: `1.0501638696589393`.
- Candidate p99/control p99 ratio: `1.5661895552815002`.
- Wrong top-1 triage rows: `0`.

Current three-route ablation:

```text
bm25_safe_router: R@10 0.829, wrong top-1 78, pass-to-fail 0, validity reg 0, p95 ratio 1.000, p99 ratio 1.000
bm25_validity_candidate: R@10 0.374, wrong top-1 135, pass-to-fail 107, validity reg 0, p95 ratio 2.279, p99 ratio 1.923
bm25_validity_location_locked_candidate: R@10 0.959, wrong top-1 0, pass-to-fail 0, validity reg 0, p95 ratio 0.997, p99 ratio 1.376
```

Conclusion: the location-locked candidate fixed the exact-citation regression and restored rollout-quality retrieval evidence for controlled shadow. It is still not promoted to production default. Advancement beyond keep-shadow requires owner approval explicitly naming `bm25_validity_location_locked_candidate` and separate answer-shadow evidence with real or replayed contexts.

Why this is the next fix:

- Shadow gate blocked on exact-citation retrieval, not answer hygiene.
- Candidate recall@10 was `0.3738738738738739`; control recall@10 was `0.8288288288288288`.
- Pass-to-fail regressions were `107`.
- Wrong top-1 exact citations were `135`.
- Validity regressions were `0`.
- Source verification stayed `1.0`.
- Candidate p95/control p95 ratio was `2.29493192284295`.

Principle:

```text
Exact legal citation location must outrank semantic, normalized, and validity metadata scoring.
```

Location/legal correctness first. Retrieval score second.

### Defender Review

The defender subagent agreed this is the right minimal fix because `bm25_validity_candidate` currently calls normalized rerank directly. Validity boosts can promote effective-date or validity-heading chunks before the cited legal location is secured. The fix should create a new candidate variant rather than mutating the old one.

Recommended reuse:

- `traffic_corpus/chunking/bm25.py`: `query_hints()`, `normalize_query()`, `tokenize()`, `rerank_boost()`, and indexed metadata fields.
- `traffic_rag/runtime/retriever.py`: retriever variant constants, `ALLOWED_RETRIEVER_VARIANTS`, `RuntimeRetrieverConfig`, and runtime filter telemetry.
- `traffic_corpus/chunking/eval.py`: `_canonical_location()`, `_expected_location()`, `_location_matches()`, `_validity_matches()`.
- `traffic_eval/gates/bm25_validity_shadow_gate.py`: paired metrics, redacted artifacts, and decision model.

Minimal route:

```text
query
  -> parse legal citation/location
  -> if high-confidence location exists:
       lock candidate set by doc/article/clause/point
       apply validity rerank only inside that locked set
     else:
       use unlocked normalized rerank with explicit fallback telemetry
```

Required filter telemetry:

- `router`
- `query_strategy`
- `query_date`
- `location_lock.applied`
- `location_lock.confidence`
- `location_lock.level`
- `location_lock.parsed_location`
- `location_lock.candidate_count`
- `location_lock.fallback_reason`

### Critic Review

The critic subagent approved the direction only with guardrails:

- Treat `bm25_validity_location_locked_candidate` as a new shadow-only candidate. Do not reuse old candidate labels in artifacts.
- Do not lock ambiguous citations. Missing doc/article, unclear point variants such as `d/đ/dd`, or multiple plausible documents must return ambiguous/unresolved telemetry.
- Do not silently promote semantic fallback as an exact legal answer.
- Gate must bind release manifest, chunk/index fingerprint, candidate constant, `bm25_text_mode`, `query_strategy`, and query date.
- Add p99/per-stage latency checks, not only p95 ratio.
- Do not treat retrieval shadow source pass rate as full answer safety evidence. Answer shadow with real or replayed contexts is still required before canary.
- Default/rollback leak checks must assert `bm25_safe_router` remains production default and rollback.

### Required Triage Artifact

Generate:

```text
data/laws/eval/bm25_validity_shadow_gate/wrong_top1_triage.jsonl
```

Each row should include:

- `query_id` or `query_hash`
- `query`
- `expected_chunk_id`
- `top1_chunk_id`
- `expected_location`
- `top1_location`
- `parsed_query_location`
- `expected_rank`
- `top1_score`
- `expected_score`
- `failure_family`
- `reason`

Allowed failure families:

- `missing_expected`
- `wrong_doc`
- `wrong_article`
- `wrong_clause`
- `wrong_point`
- `ambiguous_citation`
- `parse_failed`
- `metadata_noise`
- `validity_overboost`
- `text_only_signal_loss`

### Location Lock Levels

```text
Level 4: doc + article + clause + point
Level 3: doc + article + clause
Level 2: doc + article
Level 1: doc only
```

Locking is allowed only when confidence is high enough for the level. If an exact citation is parsed but cannot be uniquely resolved, the route must fail closed with `ambiguous` or `unresolved` telemetry.

### Ablation Benchmark

Compare:

- `bm25_safe_router`
- `bm25_validity_candidate`
- `bm25_validity_location_locked_candidate`

Report:

- Recall@1
- Recall@5
- Recall@10
- MRR@10
- wrong top-1 exact citations
- pass-to-fail regressions
- validity regressions
- source verification proxy for retrieval shadow
- p95 and p99 latency
- latency ratio versus control

### Tests

Required tests before rerunning shadow:

- exact doc/article/clause/point lock.
- partial citation lock.
- validity rerank does not override exact citation.
- ambiguous citation fails closed.
- no production default promotion.
- triage artifact is generated for wrong top-1 cases.
- filters include lock telemetry and no raw query/prompt/provider payload.
- exact citation is included by default for the location-locked candidate gate.

### Acceptance Criteria

- Exact citation wrong top-1 count drops to `0` on the location-lock gate.
- No pass-to-fail regressions versus `bm25_safe_router` by family.
- Validity lookup Recall@10 is not below control.
- Safety/redaction counts remain zero.
- Retrieval shadow source-verification proxy remains `1.0`.
- p95 and p99 latency stay within budget.
- Owner approval explicitly names `bm25_validity_location_locked_candidate` before any canary.
- Production default remains `bm25_safe_router`.

### Hybrid Sequencing

Hybrid/vector retrieval remains design-only after this phase. It can be revisited only after controlled shadow/canary evidence for `bm25_validity_location_locked_candidate` is stable. A future hybrid gate must beat `bm25_safe_router` on chunk recall, MRR, supporting-doc recall, exact citation, validity behavior, and latency before it can enter rollout planning.

Nguyen tac chot:

```text
Location/legal correctness first. Retrieval score second.
```

---

## 15. Next Improvement: Location-Lock Audit, Latency, and Validity Intent

Status:

```text
implemented / shadow gate keep-shadow / no default promotion
```

Baseline from Phase 14:

```text
bm25_safe_router:
  R@10 0.829
  R@1 0.473
  MRR@10 0.587
  wrong top-1 exact 78
  validity_lookup R@10 0.882

bm25_validity_location_locked_candidate:
  R@10 0.959
  R@1 0.833
  MRR@10 0.874
  wrong top-1 exact 0
  exact_citation R@1 1.000
  exact_citation R@10 1.000
  validity_lookup R@10 0.882
  p99 latency ratio about 1.37x in ablation
```

Conclusion: the candidate is not worse than `bm25_safe_router` on main retrieval quality. The remaining weaknesses are p99 latency, validity lift, and stronger audit proof that exact citation `1.000` is not caused by an easy eval set or leakage.

Phase 15 implementation result:

```text
Retrieval ablation:
  bm25_safe_router:
    R@1 0.473
    R@5 0.743
    R@10 0.829
    MRR@10 0.587
    wrong top-1 exact 78
    validity_lookup R@10 0.882
    warm p95 ratio 1.000
    warm p99 ratio 1.000

  bm25_validity_candidate:
    R@1 0.221
    R@5 0.338
    R@10 0.374
    MRR@10 0.275
    wrong top-1 exact 135
    pass-to-fail 107
    validity_lookup R@10 0.912
    warm p95 ratio 2.095
    warm p99 ratio 1.943

  bm25_validity_location_locked_candidate:
    R@1 0.811
    R@5 0.937
    R@10 0.973
    MRR@10 0.866
    exact_citation R@1 1.000
    exact_citation R@10 1.000
    wrong top-1 exact 0
    pass-to-fail 0
    validity_lookup R@10 0.971
    validity regressions 0
    warm p95 ratio 1.001
    warm p99 ratio 1.178

Shadow gate:
  decision bm25_validity_shadow_keep_shadow
  candidate R@10 0.973
  control R@10 0.829
  source verification proxy 1.0
  warm p95 ratio 0.989
  warm p99 ratio 1.065
  slow_query_triage rows 4
  owner approval false

Answer hygiene:
  decision candidate_answer_hygiene_pass
  source pass rate 1.0
  internal leak count 0
  dirty provider cases fail closed
  cache surface redacted
```

Phase 15 is implemented and passes the technical gates. The final decision remains keep-shadow because owner approval is absent. The next allowed step is controlled canary planning, not production default promotion and not hybrid/vector work.

Current production state remains unchanged:

- Production default: `bm25_safe_router`.
- Rollback retriever: `bm25_safe_router`.
- `bm25_validity_location_locked_candidate`: opt-in/shadow only.
- Hybrid/vector retrieval: design-only.

### Critic Review Summary

Latency/index critic:

- Do not optimize p99 before splitting cold-start from warm latency. `RuntimeRetriever.retrieve()` currently starts timing before index construction, so cold requests can pollute tail latency.
- A direct location index is reasonable, but it must store document/index integers that preserve alignment with BM25 `documents[i]` and `tf[i]`; do not duplicate stale document payloads.
- Short-circuiting must be narrow. Use it only for full level-4 citation or a unique single candidate, never for broad level-2/level-3 locks with multiple clause/point matches.
- Cache parse/normalization results only with immutable/copy-on-read values. Do not leak mutable `query_date` or request hints across requests.
- Cap rerank top-N last. Validity-focused search may need zero/base-low chunks, so an early cap can silently lower validity recall.

Validity/rollout critic:

- Do not sell the current candidate as a validity fix yet. It restores exact citation and overall retrieval, but validity R@10 is only equal to control.
- Keep `enriched_text_full` out of the default path. Validity-aware ranking should be filter/rerank by intent, not metadata stuffed into the shared text index.
- Retrieval source pass rate is only a proxy. Before canary, require answer-shadow evidence from `ProductionRuntime.answer()` on real or replayed contexts.
- Parameterize answer hygiene for `bm25_validity_location_locked_candidate`; do not rely on gates hardcoded to `bm25_validity_candidate`.
- Canary must require retrieval shadow pass, answer-shadow pass, owner approval naming the exact candidate, and default/rollback still pinned to `bm25_safe_router`.

### Implementation Order

1. Add audit-only latency artifacts first.
   - Emit `slow_query_triage.jsonl` under `data/laws/eval/bm25_validity_location_lock_audit/`.
   - Split `cold_start_latency_ms`, `warm_latency_p95_ms`, `warm_latency_p99_ms`, and `max_latency_ms`.
   - Add per-stage timing where available: parse, normalize, location lookup, BM25 search, validity rerank, fallback.
   - Keep the artifact redacted: use `query_sha256` and case IDs, not raw user query text.

2. Add parser and normalization cache.
   - Cache citation parse and normalized query by query text plus release/index fingerprint.
   - Return immutable objects or defensive copies.
   - Include tests for the same query with different `query_date` values.

3. Add direct location index without behavior change first.
   - Build keys for `(doc_id, article, clause, point)`, `(doc_id, article, clause)`, and `(doc_id, article)`.
   - Store BM25 document indexes, not copied documents.
   - Fall back to scan-based filtering when an old index JSON lacks the location index.
   - Add equivalence tests: direct index search must match current scan search for full and partial location filters.

4. Use direct index for candidate counting and filtering.
   - Keep current ranking behavior initially.
   - Report `location_lock.candidate_count_total` before caps and `location_lock.candidate_count_ranked` after any top-N limit.
   - Preserve exact R@1/R@10 and wrong top-1 metrics before enabling short-circuit.

5. Add narrow exact-citation short-circuit.
   - Allowed only when lock level is 4 or the direct index resolves a single canonical candidate.
   - Disabled when the query has validity intent unless validity rerank can run strictly inside the locked candidate set.
   - Level 2/3 with multiple candidates must continue through scoring and ambiguity telemetry.

6. Add validity-intent-only rerank.
   - Classify route kind as `exact_citation`, `validity_lookup`, or `safe_fallback`.
   - For validity queries without hard exact citation, apply validity metadata scoring: verified effective date, official source refs, status hint, query-date compatibility, and demotion for future/expired/replaced docs when applicable.
   - For exact citation queries, validity may only tie-break inside the locked set; it must not override location.
   - Do not switch the shared index to `enriched_text_full`.

7. Consider fielded scoring and natural ontology expansion only after the above gates pass.
   - Fielded scoring can separate `content_text`, `doc_id`, `title`, `article_path`, `clause_path`, `point_path`, `validity_text`, `effective_date`, and `source_refs`.
   - Natural ontology expansion can improve `natural_scenario_lookup` R@1, but it must never replace the original query.

### Candidate Naming

If the direct index and validity-intent changes materially alter scoring semantics, create a new shadow-only variant such as `bm25_validity_location_index_candidate`. If the existing label is reused, artifacts must pin feature flags and index fingerprints so Phase 14 and Phase 15 runs are not confused.

### Required Artifacts

```text
data/laws/eval/bm25_validity_location_lock_audit/slow_query_triage.jsonl
data/laws/eval/bm25_validity_location_lock_audit/validity_failure_triage.jsonl
data/laws/eval/bm25_validity_location_lock_audit/answer_shadow_summary.json
```

`slow_query_triage.jsonl` fields:

- `query_sha256`
- `case_id`
- `case_family`
- `route_variant`
- `route_kind`
- `latency_ms`
- `cold_start`
- `stage_timings_ms`
- `lock_level`
- `location_lock_applied`
- `candidate_count_total`
- `candidate_count_ranked`
- `validity_rerank_applied`
- `fallback_reason`
- `redaction_passed`

`validity_failure_triage.jsonl` fields:

- `query_sha256`
- `case_id`
- `expected_chunk_id`
- `topk_chunk_ids`
- `expected_validity`
- `topk_validity`
- `query_date`
- `route_kind`
- `fallback_reason`
- `missed_expected_rank`
- `metadata_fields`
- `reason`

### Tests

Required tests before rerunning shadow:

- Direct location index equals scan-based filtering for doc/article/clause/point and partial locks.
- Full exact citation keeps exact R@1 and exact R@10 at `1.000`.
- Wrong top-1 exact citation remains `0`.
- Short-circuit triggers only for level 4 or unique single-candidate locks.
- Level 2/3 with multiple candidates does not short-circuit.
- Ambiguous point variants such as `d/dd` fail closed.
- Natural phrases such as `diem nao` or `diem khong` are not parsed as legal point letters.
- Same query with different `query_date` does not reuse mutable cached hints incorrectly.
- Old index JSON without direct location index remains backward-compatible.
- Slow-query triage artifact is generated and contains no raw query, prompt, provider payload, or answer text.
- Answer hygiene gate can run against `bm25_validity_location_locked_candidate`.
- Canary gate requires answer-shadow evidence in addition to retrieval shadow evidence.

### Gate Thresholds

Do not reduce:

- exact citation R@1: `1.000`
- exact citation R@10: `1.000`
- wrong top-1 exact: `0`
- pass-to-fail regressions: `0`
- validity regressions: `0`
- retrieval source-verification proxy: `1.0`

Must improve or prove bounded:

- warm p99 latency ratio moves closer to `1.0`; initial target `<= 1.25`, stretch target `<= 1.10`.
- warm p95 latency ratio remains near control; target `<= 1.05`.
- validity_lookup R@10 beats `bm25_safe_router` baseline `0.882`; initial target `> 0.882`, stretch target `>= 0.90`.
- answer-shadow pass rate is `1.0` for citation-in-context, temporal validity, unsupported-claim blocking, and internal-term leak checks.

### Rollout Rule

This phase still does not promote production default. The next allowed decision after all Phase 15 gates pass is controlled canary planning, not default promotion.

Canary prerequisites:

- Retrieval shadow pass for the exact candidate label and feature flags.
- Answer-shadow pass using `ProductionRuntime.answer()` with real or replayed contexts.
- Owner approval explicitly naming the candidate variant.
- Kill switch and rollback route verified as `bm25_safe_router`.
- Hybrid/vector still marked design-only.

Completion notification:

```text
When Phase 15 is implemented and gates pass, report the final metrics and decision explicitly before starting any canary or hybrid/vector work.
```

---

## 16. Owner Approval and Controlled Canary Planning

Status:

```text
planned / approval-request ready / live canary blocked until candidate-specific gate exists
```

Phase 16 goal:

```text
Prepare owner approval and a bounded canary/shadow rollout plan for bm25_validity_location_locked_candidate.
Do not promote production default.
Keep bm25_safe_router as default, control, and rollback.
```

### Defender vs Critic Resolution

Defender position:

- Phase 15 technical evidence is strong enough to request controlled canary approval.
- Shadow gate is blocked only by `owner_approval_present=False`.
- Candidate beats control on retrieval, exact citation, validity recall, and source proxy while keeping pass-to-fail and wrong top-1 exact at `0`.
- Warm latency ratios are within Phase 15 budget.

Critic position:

- Live canary is still blocked until owner approval and candidate-specific canary infrastructure exist.
- Generic Phase 10 rollout config currently defaults to `routed_intent_rerank` and does not support `bm25_validity_location_locked_candidate` as a supported rollout candidate.
- Generic `--owner-approved` booleans and `runtime_default_candidate=true` deployment evidence are not valid approval for this BM25 candidate.
- Phase 16 must not reuse a ladder that silently permits 100% traffic or default promotion.

Resolution:

```text
Create owner approval and canary plan now.
Do not start live canary yet.
Implement a candidate-specific canary gate before any live traffic is served by bm25_validity_location_locked_candidate.
```

### Owner Approval Note

Owner approval request artifact:

```text
docs/03-corpus-data/bm25-location-lock-owner-approval.md
```

The approval request must be canary-only and must explicitly name:

- candidate: `bm25_validity_location_locked_candidate`.
- approval type: `canary_only`.
- max traffic percentage.
- observation window.
- rollback route: `bm25_safe_router`.
- rollback owner.
- approved Phase 15 artifact fingerprints or commit hash.
- approved canary config fingerprint after that config exists.

This approval does not approve production default promotion, 100% traffic, or hybrid/vector rollout.

### Frozen Evidence

Freeze these Phase 15 artifacts. Do not overwrite or retune them when preparing Phase 16 approval:

```text
data/laws/eval/bm25_validity_location_locked_ablation/
data/laws/eval/bm25_validity_shadow_gate_location_locked/
data/laws/eval/bm25_validity_answer_hygiene_gate_location_locked/
```

Key metrics to cite:

```text
Overall R@10: 0.829 -> 0.973
Exact citation R@10: 0.815 -> 1.000
Validity R@10: 0.882 -> 0.971
Wrong top-1 exact: 78 -> 0
Pass-to-fail: 0
Validity regressions: 0
Shadow warm p95 ratio: 0.989
Shadow warm p99 ratio: 1.065
Answer hygiene: candidate_answer_hygiene_pass
```

### Canary Scope

Initial canary scope must be narrow:

- exact citation queries.
- validity/effectivity queries.
- queries with legal document plus article/clause/point signals.

Do not include the full natural-scenario population until the candidate-specific canary gate passes and the owner approves widening the scope.

### Feature Flag Plan

Suggested runtime flags for the implementation phase:

```text
RAG_RETRIEVER_DEFAULT=bm25_safe_router
RAG_RETRIEVER_CANARY=bm25_validity_location_locked_candidate
RAG_CANARY_ENABLED=true
RAG_CANARY_PERCENT=5
RAG_CANARY_SCOPE=exact_citation,validity,legal_citation
RAG_CANARY_KILL_SWITCH=false
```

Shadow mode remains allowed before live canary:

```text
served_retriever=bm25_safe_router
candidate_shadow_retriever=bm25_validity_location_locked_candidate
```

### Candidate-Specific Canary Gate

Do not use Phase 8 or Phase 10 generic gates as the primary approval evidence for this candidate until they explicitly support `bm25_validity_location_locked_candidate`.

Required gate checks:

- retrieval shadow pass for exact candidate label and config fingerprint.
- answer-shadow through `ProductionRuntime.answer()` with real or replayed contexts.
- wrong top-1 exact citation count `0`.
- pass-to-fail regressions `0`.
- validity regressions `0`.
- source verification pass rate `1.0`.
- answer hygiene pass.
- no internal term leak on response surface.
- no raw query, prompt, answer text, provider payload, or secret in artifacts/logs.
- warm p95 and p99 latency absolute values inside budget.
- warm p95 and p99 latency control ratios inside budget.
- fallback is fail-closed for ambiguous/unresolved exact legal citations.
- kill switch and rollback rehearsal route immediately to `bm25_safe_router`.
- production default remains `bm25_safe_router`.

### Canary Artifacts

Planned output:

```text
data/laws/eval/bm25_location_locked_canary/
  report.json
  canary_config.json
  canary_summary.md
  canary_metrics.json
  candidate_vs_control.jsonl
  regressions.jsonl
  latency.json
  rollback_check.json
  redaction_scan.json
  owner_approval.json
```

`candidate_vs_control.jsonl` must be redacted. It may include hashes, case IDs, route kind, metrics, and chunk IDs. It must not include raw query text, prompts, provider payloads, or answer text.

Implementation status:

```text
implemented / phase16_location_locked_keep_shadow / live_canary_not_started
```

Implemented gate:

```text
traffic_eval/gates/bm25_location_locked_canary_gate.py
tests/test_bm25_location_locked_canary_gate.py
```

Actual output:

```text
data/laws/eval/bm25_location_locked_canary/
```

Actual Phase 16 decision:

```text
phase16_location_locked_keep_shadow
```

Only failing check:

```text
owner_approval_valid=False
```

Technical checks passing:

```text
shadow technical checks: pass
answer hygiene: pass
redaction scan: pass
rollback rehearsal: pass
production default unchanged: pass
candidate config bounded to 5 percent: pass
```

Actual Phase 16 metrics:

```text
Shadow overall R@10: 0.8288288288288288 -> 0.972972972972973
Shadow exact citation R@10: 1.0
Shadow validity R@10: 0.9705882352941176
Shadow wrong top-1 exact: 0
Shadow pass-to-fail: 0
Shadow validity regressions: 0
Shadow source verification: 1.0
Shadow warm p95 ratio: 0.9886414259530505
Shadow warm p99 ratio: 1.064871293222507
Ablation warm p99 ratio: 1.1780442457750657
```

Phase 16 is complete as a canary-readiness implementation. Live canary remains blocked until a valid owner approval JSON names `bm25_validity_location_locked_candidate`, `canary_only`, `bm25_safe_router` rollback, bounded traffic, and the approved canary config fingerprint.

### Stop Conditions

Pause or rollback immediately if any stop condition appears:

- wrong top-1 exact citation count exceeds `0`.
- pass-to-fail regression count exceeds `0`.
- validity regression count exceeds `0`.
- source verification pass rate drops below `1.0`.
- unsupported claim, citation outside context, or stale cache appears.
- internal response-surface term leak appears.
- warm p99 ratio exceeds approved budget.
- fallback returns a confident legal answer for ambiguous/unresolved exact citation.
- rollback flag or kill switch fails.

### Promotion Boundary

Successful Phase 16 canary evidence may justify a later owner review for broader rollout. It does not by itself promote production default.

Production default promotion requires a separate later decision with fresh evidence and explicit owner approval naming default promotion. Hybrid/vector remains design-only until after the BM25 canary/default question is resolved.

## Phase 17 - Owner Approval Artifact and Controlled Canary Enablement

Phase 17 goal:

```text
Validate canary-only owner approval for bm25_validity_location_locked_candidate.
Move the gate from keep-shadow to ready-for-controlled-canary.
Do not promote production default.
Do not enable 100 percent traffic.
```

### Critique Before Action

The next step is approval and controlled canary enablement, not retrieval tuning. The candidate has already cleared the technical blockers that motivated location lock.

Important corrections:

- The informal JSON shape with `approved`, `approval_scope`, `config_fingerprint`, and `rollback_route` is not accepted by the Phase 16 gate.
- The valid gate schema requires `approval_type=canary_only`, `canary_config_fingerprint`, `rollback_retriever`, `owner_id`, `rollback_owner`, traffic/window bounds, and Phase 15 evidence.
- A canary approval is not default promotion approval.
- A ready canary gate is not a hybrid/vector signal.
- Live serving must remain bounded by `RAG_CANARY_PERCENT=5` and rollback to `bm25_safe_router`.

### Approval Artifact

Created owner approval artifact:

```text
data/laws/eval/bm25_location_locked_canary/controlled_canary_owner_approval.json
```

Approved config fingerprint:

```text
27e0fb116397bfc8809372978c08d25d88d2b6e1ce170a79d3ff882c693f7b5c
```

Approval scope:

```text
canary_only / max_traffic_percent=5 / production_default_not_promoted
```

### Gate Result

Command:

```text
python -m traffic_eval.gates.bm25_location_locked_canary_gate --out-dir data/laws/eval/bm25_location_locked_canary --owner-approval data/laws/eval/bm25_location_locked_canary/controlled_canary_owner_approval.json --ci
```

Decision:

```text
phase16_location_locked_ready_for_controlled_canary
```

Gate checks:

```text
all checks pass
owner_approval_valid=True
production_default_changed=False
live_canary_started=False
```

Metrics:

```text
Shadow overall R@10: 0.8288288288288288 -> 0.972972972972973
Shadow exact citation R@10: 1.0
Shadow validity R@10: 0.9705882352941176
Shadow wrong top-1 exact: 0
Shadow pass-to-fail: 0
Shadow validity regressions: 0
Shadow source verification: 1.0
Shadow warm p95 ratio: 0.9886414259530505
Shadow warm p99 ratio: 1.064871293222507
Ablation warm p99 ratio: 1.1780442457750657
Rollback rehearsal: pass
Redaction scan: pass, 15 files
```

### Controlled Canary Boundary

Controlled canary is approved only for the narrow scope:

- exact citation queries.
- validity/effectivity queries.
- legal citation queries with document plus article/clause/point signals.

Production default remains:

```text
bm25_safe_router
```

Rollback remains:

```text
bm25_safe_router
```

Stop and rollback if any of these appear:

- wrong top-1 exact citation count exceeds `0`.
- pass-to-fail regression count exceeds `0`.
- validity regression count exceeds `0`.
- source verification pass rate drops below `1.0`.
- answer hygiene fails.
- redaction scan fails.
- warm p99 ratio exceeds approved budget.
- rollback rehearsal or kill switch fails.

Next valid decision after controlled canary evidence is a separate default-promotion review. Default promotion must not be inferred from Phase 17.

## Phase 18 - Controlled Canary Observation

Phase 18 goal:

```text
Observe a bounded 5 percent canary for bm25_validity_location_locked_candidate.
Require real candidate-served evidence before declaring observation pass.
Keep bm25_safe_router as production default and rollback.
Do not promote default.
```

### Defender vs Critic Resolution

Defender position:

- Implement Phase 18 as a separate observation gate and artifact set.
- Reuse Phase 17 readiness evidence, canary assignment, rollback rehearsal, and redaction scanning.
- Validate target percent, distribution, latency, safety counts, source verification, rollback, and artifact hygiene.
- Never emit a promotion/default decision from the observation gate.

Critic position:

- Phase 17 `ready_for_controlled_canary` is not live traffic evidence.
- Current `candidate_vs_control.jsonl` is shadow/offline comparison; it must not be counted as candidate-served production traffic.
- A 5 percent observation must require enough candidate-served requests, not only total eligible requests.
- Missing live rollback event evidence must not pass.
- Redaction must catch camelCase raw/provider payload fields, not only snake_case fields.

Resolution:

```text
Implement Phase 18 gate now.
Default repo artifact may be replay-controlled/incomplete.
Only sanitized live observation rows plus live rollback evidence may produce phase18 pass.
```

### Implemented Gate

```text
traffic_eval/gates/bm25_location_locked_canary_observation_gate.py
tests/test_bm25_location_locked_canary_observation_gate.py
```

Default output:

```text
data/laws/eval/bm25_location_locked_canary_observation/
  report.json
  observation_metrics.json
  canary_observation_summary.md
  candidate_vs_control_live.jsonl
  regressions.jsonl
  latency_live.json
  answer_hygiene_live.json
  rollback_verification.json
  redaction_scan.json
```

### Current Phase 18 Result

Current command:

```text
python -m traffic_eval.gates.bm25_location_locked_canary_observation_gate --out-dir data/laws/eval/bm25_location_locked_canary_observation
```

Current decision:

```text
phase18_location_locked_canary_observation_incomplete
```

Reason:

```text
observation_mode=replay_controlled
live_canary_started=False
default_promotion_evidence=False
```

Incomplete checks:

```text
live_observation_log_present=False
live_rollback_log_present=False
live_rollback_log_pass=False
minimum_candidate_eligible_requests_met=False
observation_window_complete=False
```

Replay-controlled metrics:

```text
eligible requests: 222
candidate-assigned replay rows: 9
control-assigned replay rows: 213
actual candidate fraction: 4.054054054054054 percent
candidate families: exact_citation_lookup, natural_scenario_lookup, validity_lookup
wrong top-1 exact: 0
pass-to-fail: 0
validity regressions: 0
source verification: 1.0
paired p95 ratio: 1.2263147385690194
paired p99 ratio: 1.3495199971340073
redaction scan: pass
```

These replay metrics are useful as a dry-run sanity check, but they are not sufficient to mark Phase 18 passed.

### Pass Requirements

Phase 18 pass requires sanitized live observation input with:

- `served_variant=candidate` rows actually served by `bm25_validity_location_locked_candidate`.
- `served_variant=control` rows served by `bm25_safe_router`.
- at least `100` eligible candidate-served requests.
- at least `100` eligible control-served requests.
- at least `30` observation minutes.
- live rollback evidence showing kill switch and candidate-disabled paths return to `bm25_safe_router`.
- no raw query, prompt, answer text, provider payload, messages, secret, or trace leak in artifacts.
- wrong top-1 exact `0`.
- pass-to-fail `0`.
- validity regressions `0`.
- source verification pass rate `1.0`.
- safety counts `0`.
- p95/p99 latency ratios within approved budgets.

### Next Decision

The next valid action is to collect a sanitized live 5 percent canary observation log plus live rollback event log, then rerun the Phase 18 gate. Until that exists, the correct state is incomplete, not pass and not default promotion.

## Phase 19 - Live Canary Log Capture and Rollback Evidence

Phase 19 goal:

```text
Standardize the live observation log and rollback evidence contract required by the Phase 18 gate.
Do not change production default.
Do not promote bm25_validity_location_locked_candidate.
Do not build hybrid/vector retrieval.
```

### Defender vs Critic Resolution

Defender position:

- Implement Phase 19 as a narrow capture contract and validator feeding the existing Phase 18 observation gate.
- Require `schema_version`, `capture_source=live_canary_router`, UTC timestamps, `observation_window_id`, hash-only query/chunk identifiers, exact `config_fingerprint`, served route metadata, safety/source fields, and sanitized location-lock metadata.
- Require rollback evidence to name the candidate, rollback route, approved fingerprint, and event sequence.
- Keep default and rollback pinned to `bm25_safe_router`.

Critic position:

- A supplied but empty live log must not fall back to replay and pass.
- CLI `--observation-minutes` must not fake a live observation window; live rows need valid timestamps.
- Missing live `config_fingerprint` must fail instead of silently inheriting the approved fingerprint.
- Boolean-only rollback evidence is too weak; it must include timestamped runtime events.
- Unknown fields and raw query/answer/provider/message payloads must fail closed.

Resolution:

```text
Tighten the Phase 18 live input path with a Phase 19 schema contract.
Live logs must be schema-valid before they count as live canary evidence.
Rollback logs must show pre-rollback candidate probe, kill-switch rollback, and candidate-disabled rollback.
Default promotion remains out of scope.
```

### Live Observation Contract

Each JSONL row must be sanitized and include:

```json
{
  "schema_version": "phase19-live-canary-observation-v1",
  "capture_source": "live_canary_router",
  "observation_window_id": "window-id",
  "request_id": "hash_or_uuid",
  "timestamp": "2026-07-06T00:00:00Z",
  "query_hash": "sha256",
  "query_type": "exact_citation_lookup | validity_lookup | legal_citation_lookup",
  "served_variant": "candidate | control",
  "served_retriever": "bm25_validity_location_locked_candidate | bm25_safe_router",
  "canary_enabled": true,
  "canary_percent": 5,
  "subject_sha256": "sha256",
  "config_fingerprint": "27e0fb116397bfc8809372978c08d25d88d2b6e1ce170a79d3ff882c693f7b5c",
  "top1_chunk_id_hash": "sha256",
  "topk_chunk_id_hashes": ["sha256"],
  "latency_ms": 123.4,
  "validity_ok": true,
  "answer_hygiene_ok": true,
  "fallback_used": false,
  "rollback_route": "bm25_safe_router"
}
```

Allowed live canary scope remains narrow:

- `exact_citation_lookup`.
- `validity_lookup`.
- `legal_citation_lookup`.

Rows outside this scope must not count as live candidate evidence.

### Rollback Evidence Contract

Rollback evidence must use:

```json
{
  "schema_version": "phase19-rollback-evidence-v1",
  "observation_window_id": "window-id",
  "candidate_retriever": "bm25_validity_location_locked_candidate",
  "rollback_retriever": "bm25_safe_router",
  "config_fingerprint": "27e0fb116397bfc8809372978c08d25d88d2b6e1ce170a79d3ff882c693f7b5c",
  "events": [
    {"event_type": "pre_rollback_candidate_probe"},
    {"event_type": "kill_switch"},
    {"event_type": "candidate_disabled"}
  ]
}
```

Each event must include a valid timestamp, rollback test id, matching config fingerprint, served route, and route-specific success fields. Boolean-only rollback logs are rejected.

### Implemented Changes

Updated gate:

```text
traffic_eval/gates/bm25_location_locked_canary_observation_gate.py
```

Updated tests:

```text
tests/test_bm25_location_locked_canary_observation_gate.py
```

New/updated artifact outputs:

```text
data/laws/eval/bm25_location_locked_canary_observation/
  live_observation_schema.json
  live_schema_validation.json
  rollback_log_schema.json
```

### Fail-Closed Rules

- Live log absent, empty, malformed, non-live, or wrong `capture_source`: incomplete or blocked.
- Missing timestamp cannot be repaired by CLI `--observation-minutes`.
- Missing or mismatched live `config_fingerprint`: blocked.
- `served_variant` and `served_retriever` mismatch: blocked.
- Candidate/control or latency denominator missing: incomplete or paused.
- Raw query, prompt, answer, provider payload, messages, secret, trace, or unknown live schema fields: blocked.
- Rollback evidence missing pre-candidate probe, kill-switch event, or candidate-disabled event: rollback required.

### Current Phase 19 Result

Phase 19 implementation is complete as a capture/validation contract. The repo still has no real live canary log and no real live rollback execution log committed, so the Phase 18 observation decision remains incomplete until those inputs are provided.

## Phase 20 - Live 5 Percent Controlled Canary Capture

Phase 20 goal:

```text
Capture live controlled-canary evidence for bm25_validity_location_locked_candidate.
Use the Phase 19 schema and feed the Phase 18 observation gate.
Do not synthesize, replay, or relabel offline rows as live traffic.
Do not promote production default.
```

### Defender vs Critic Resolution

Defender position:

- Capture belongs at the live canary router/runtime boundary around `ProductionRuntime.answer()`, where assignment, served retriever, retrieval diagnostics, answer status, and latency are available.
- Logs must use the Phase 19 sanitized schema: hash-only query/chunk identifiers, exact config fingerprint, candidate/control route, answer/source/safety fields, and safe location-lock fields only.
- Local-live or dry-run artifacts are useful for rehearsal, but they must not become Phase 18 pass evidence unless they are actual live-router capture.

Critic position:

- Schema-valid JSON alone is still self-attested and can fake live traffic.
- Phase 20 must require an independent router/access log join, not only `served_variant`/`served_retriever` fields inside the observation rows.
- Duplicate request IDs, router/observation route mismatch, rollback window mismatch, or production default drift must fail closed.
- Phase 20 pass cannot be default-promotion evidence.

Resolution:

```text
Implement a separate Phase 20 capture gate.
It runs the Phase 18 observation gate with the supplied live logs.
It only returns observed when Phase 18 passes with observation_mode=live_sanitized and an independent router_access_log matches every captured request.
Without router access evidence, the correct decision is waiting_for_live_logs, not observed.
```

### Implemented Gate

```text
traffic_eval/gates/bm25_location_locked_live_canary_capture.py
tests/test_bm25_location_locked_live_canary_capture.py
```

Default output:

```text
data/laws/eval/bm25_location_locked_live_canary_capture/
  report.json
  capture_metrics.json
  capture_summary.md
  phase18_report.json
  phase18_observation/
```

When real live input exists, the gate also writes sanitized copies:

```text
live_observation.jsonl
rollback_log.json
router_access_log.jsonl
```

### Required Inputs

Phase 20 observed requires all three:

- `--live-observation-log`: Phase 19 JSONL from live canary router.
- `--live-rollback-log`: Phase 19 rollback evidence with pre-candidate probe, kill-switch, and candidate-disabled events.
- `--router-access-log`: independent router/access log with `evidence_source=live_canary_router_access_log`.

The router access log must match each observation row by:

- `request_id`.
- `observation_window_id`.
- `served_variant`.
- `served_retriever`.
- `subject_sha256`.
- `config_fingerprint`.
- `bucket`.
- `assignment_reason`.

It must also show:

- `runtime_answer_observed=true`.
- `production_default_retriever=bm25_safe_router`.
- `rollback_retriever=bm25_safe_router`.

### Current Phase 20 Result

Current repo state:

```text
phase20_live_canary_capture_waiting_for_live_logs
```

Reason:

```text
No committed real live observation log.
No committed real live rollback log.
No independent router access log.
Production default remains bm25_safe_router.
```

This is the correct state until an actual live 5 percent canary window is captured. Hybrid/vector, Graphiti/LangGraph, and default promotion remain out of scope.

## Phase 21 - Live 5 Percent Canary Evidence Capture

Phase 21 goal:

```text
Capture real live 5 percent controlled-canary evidence for bm25_validity_location_locked_candidate.
Do not add retrieval/framework changes.
Do not promote production default.
Do not use replay/shadow rows as live evidence.
```

Current entry state:

```text
Phase 20 committed: 5033e33 Add BM25 live canary capture gate
Phase 20 decision: phase20_live_canary_capture_waiting_for_live_logs
Production default: bm25_safe_router
Candidate: bm25_validity_location_locked_candidate
Default promotion: not allowed
```

Current implementation state:

```text
Runtime canary assignment: implemented, opt-in only
Runtime observation capture: implemented, writes sanitized Phase 19 rows
API router/access evidence capture: implemented after ProductionRuntime.answer() completes
Live traffic evidence: not captured yet in repo artifacts
Phase 20 observed/pass: still requires real live logs and rollback evidence
```

Operational flags:

```text
TRAFFIC_RAG_LIVE_CANARY_ENABLED=true
TRAFFIC_RAG_LIVE_CANARY_CAPTURE_ENABLED=true
TRAFFIC_RAG_LIVE_CANARY_PERCENT=5
TRAFFIC_RAG_LIVE_CANARY_OBSERVATION_WINDOW_ID=<window id>
TRAFFIC_RAG_LIVE_CANARY_OBSERVATION_LOG=data/laws/eval/bm25_location_locked_live_canary_capture/live_observation_log.jsonl
TRAFFIC_RAG_LIVE_CANARY_ROUTER_ACCESS_LOG=data/laws/eval/bm25_location_locked_live_canary_capture/router_access_log.jsonl
TRAFFIC_RAG_LIVE_CANARY_ROLLBACK_LOG=data/laws/eval/bm25_location_locked_live_canary_capture/live_rollback_log.json
TRAFFIC_RAG_LIVE_CANARY_KILL_SWITCH=false
TRAFFIC_RAG_LIVE_CANARY_CANDIDATE_DISABLED=false
```

Fail-closed guard:

```text
Live canary cannot be enabled without capture enabled.
Capture cannot be enabled without observation and router-access log paths.
Candidate/control/rollback variants are fixed and validated.
Production default remains bm25_safe_router.
```

### Consolidated Operational Rollup

The detailed Phase 16/18/19/20/21 artifacts remain the audit trail. The rollup below is only the operator dashboard for the same evidence chain; it must not weaken any gate or rename a schema-valid artifact as live proof.

```text
Phase A: BM25 Candidate Hardening - DONE
Phase B: Canary Safety Gate - DONE
Phase C: Runtime Live Capture Instrumentation - DONE
Phase D: Live Evidence Capture - WAITING_FOR_LIVE_LOGS
Phase E: Controlled Canary Observation - NOT_STARTED
Phase F: Default Promotion Decision - BLOCKED
```

Phase A includes corpus/BM25 hardening, answer hygiene, location lock, direct location index, validity improvement, shadow gate, and ablation.

Frozen metrics:

```text
Overall R@10: 0.829 -> 0.973
Exact citation R@10: 1.000
Validity R@10: 0.971
Wrong top-1 exact: 0
Pass-to-fail: 0
Validity regressions: 0
```

Phase B includes canary-only owner approval, rollback rehearsal, redaction scan, schema validation, fake-live/replay relabeling prevention, and router access log requirements. It means ready for a controlled canary window, not observed live evidence.

Phase C is implemented by commit `2d61604 Add BM25 live canary runtime capture`. It includes opt-in 5 percent assignment, fail-closed runtime config, sanitized observation capture, router access capture after `ProductionRuntime.answer()`, query/chunk hashing, and fingerprint validation.

Verification for Phase C:

```text
py_compile: pass
targeted runtime/gate tests: 25 passed
quick final canary/gate tests: 11 passed
graphify update: completed
full pytest: 729 passed, 4 failed outside Phase C scope due existing dirty changes
```

The 4 full-suite failures are not Phase C blockers if they remain confirmed outside scope, but they must be fixed or explicitly isolated before any default-promotion decision.

Phase D is the only next active phase. It must capture real serving evidence for the narrow approved scope:

```text
exact citation queries
validity/effectivity queries
legal citation queries with document/article/clause/point signals
```

Phase E starts only after Phase D passes. If the live window passes, keep 5 percent for another observation window or request owner review for 10/25 percent expansion. If it fails, disable canary, keep/rollback to `bm25_safe_router`, and triage regressions/logs.

Phase F is blocked. Default promotion requires Phase D observed/pass, Phase E stability, rollback verification, a clean or formally isolated test suite, and a separate owner approval explicitly naming default promotion.

Evidence wording guard:

```text
Do not write: "the gate fully prevents fake-live."
Write: "the gate blocks replay/schema-only relabeling when router access evidence is truly independent."
```

`live_sanitized`, `runtime_answer_observed=true`, and `source_verification_passed=true` are contract fields. They do not by themselves prove live provenance. Live proof still depends on request lifecycle evidence from the serving path, the same observation window, matching router/access rows, and rollback evidence.

### Required Live Inputs

Phase 21 must produce three real files from the same observation window:

```text
data/laws/eval/bm25_location_locked_live_canary_capture/live_observation_log.jsonl
data/laws/eval/bm25_location_locked_live_canary_capture/live_rollback_log.json
data/laws/eval/bm25_location_locked_live_canary_capture/router_access_log.jsonl
```

The logs must be captured from live serving, not generated from replay fixtures:

- `live_observation_log.jsonl`: sanitized Phase 19 observation rows emitted at the runtime/router boundary.
- `router_access_log.jsonl`: independent router/access evidence proving each request was actually routed and served.
- `live_rollback_log.json`: rollback evidence from the same observation window.

### Executable Capture Plan

This plan is the operator checklist for producing the three Phase D inputs. It is intentionally split into a small plumbing smoke and a real live window. The smoke proves the capture hooks work; only the live window can satisfy Phase 20 evidence.

Step 1 - prepare a fresh observation window:

```powershell
$window = "phaseD-20260707-001"
New-Item -ItemType Directory -Force data/laws/eval/bm25_location_locked_live_canary_capture
```

If reusing the same output directory, move old `live_observation_log.jsonl`, `router_access_log.jsonl`, and `live_rollback_log.json` aside before starting the new window. Duplicate request ids or duplicate query hashes can invalidate the capture.

Step 2 - set runtime env before starting or restarting the API process:

```powershell
$env:TRAFFIC_RAG_LIVE_CANARY_ENABLED="true"
$env:TRAFFIC_RAG_LIVE_CANARY_CAPTURE_ENABLED="true"
$env:TRAFFIC_RAG_LIVE_CANARY_PERCENT="5"
$env:TRAFFIC_RAG_LIVE_CANARY_CANDIDATE_RETRIEVER="bm25_validity_location_locked_candidate"
$env:TRAFFIC_RAG_LIVE_CANARY_CONTROL_RETRIEVER="bm25_safe_router"
$env:TRAFFIC_RAG_LIVE_CANARY_ROLLBACK_RETRIEVER="bm25_safe_router"
$env:TRAFFIC_RAG_LIVE_CANARY_OBSERVATION_WINDOW_ID=$window
$env:TRAFFIC_RAG_LIVE_CANARY_OBSERVATION_LOG="data/laws/eval/bm25_location_locked_live_canary_capture/live_observation_log.jsonl"
$env:TRAFFIC_RAG_LIVE_CANARY_ROUTER_ACCESS_LOG="data/laws/eval/bm25_location_locked_live_canary_capture/router_access_log.jsonl"
$env:TRAFFIC_RAG_LIVE_CANARY_ROLLBACK_LOG="data/laws/eval/bm25_location_locked_live_canary_capture/live_rollback_log.json"
$env:TRAFFIC_RAG_LIVE_CANARY_KILL_SWITCH="false"
$env:TRAFFIC_RAG_LIVE_CANARY_CANDIDATE_DISABLED="false"
$env:TRAFFIC_RAG_UVICORN_WORKERS="1"
```

These are the config names used by `traffic_rag/config.py`. `RAG_*` aliases are not part of the production config contract. If the API process is already running, restart it after setting the env values; changing the terminal env after startup does not reconfigure the process.

Step 3 - start the API through the serving path:

```powershell
py -3 -m uvicorn traffic_rag.api.main:app --host 127.0.0.1 --port 8000
```

For evidence capture, use `/v1/session`, `/v1/ask`, and `/v1/requests/{request_id}`. Do not use `/api/chat`, direct `ProductionRuntime.answer()`, replay rows, or TestClient artifacts as live evidence because they can miss the independent router-access join.

Step 4 - run a plumbing smoke before the live window:

```powershell
$apiHost = "apihoidapgiaothong.pqt69.site"
$publicOrigin = "https://hoidapgiaothong.pqt69.site"

$session = Invoke-RestMethod `
  -Method Post `
  -Uri "http://127.0.0.1:8000/v1/session" `
  -Headers @{"Host"=$apiHost;"Origin"=$publicOrigin} `
  -ContentType "application/json" `
  -SessionVariable ragSession `
  -Body '{"turnstile_token":"test-pass","action":"chat_session"}'

$csrf = $session.csrf_token

$ask = Invoke-RestMethod `
  -Method Post `
  -Uri "http://127.0.0.1:8000/v1/ask" `
  -Headers @{"Host"=$apiHost;"Origin"=$publicOrigin;"X-CSRF-Token"=$csrf} `
  -ContentType "application/json" `
  -WebSession $ragSession `
  -Body '{"message":"diem b khoan 1 Dieu 32 Nghi dinh 168 quy dinh gi?","context":[],"idempotency_key":"phaseD-smoke-001"}'

$ask.request_id
```

Poll until the request reaches a terminal state:

```powershell
Invoke-RestMethod `
  -Method Get `
  -Uri "http://127.0.0.1:8000/v1/requests/$($ask.request_id)" `
  -Headers @{"Host"=$apiHost} `
  -WebSession $ragSession
```

The smoke must create at least the runtime/router files:

```powershell
Get-Item data/laws/eval/bm25_location_locked_live_canary_capture/live_observation_log.jsonl
Get-Item data/laws/eval/bm25_location_locked_live_canary_capture/router_access_log.jsonl
Get-Content data/laws/eval/bm25_location_locked_live_canary_capture/live_observation_log.jsonl -TotalCount 3
Get-Content data/laws/eval/bm25_location_locked_live_canary_capture/router_access_log.jsonl -TotalCount 3
```

If no rows are written, stop and fix the runtime path before running the live window. Common causes are: API was not restarted after env changes, query fell outside canary scope, the request bypassed `ProductionRuntime.answer()`, live capture paths were not readable by the process, or the request did not complete.

The `test-pass` token is for local dry-run/test verifier smoke only. The default `traffic_rag.api.main:app` entrypoint uses the configured Turnstile verifier, so `test-pass` works only when the local launcher explicitly injects `TurnstileVerifier(test_mode=True)` or an equivalent approved test verifier. A live or staging environment must use the real session creation path with a valid Turnstile token, or an explicitly approved equivalent, while still preserving `/v1/session` -> `/v1/ask` -> `/v1/requests/{request_id}` request provenance.

Step 5 - capture the real 5 percent live window:

Use only narrow-scope eligible queries:

```text
exact citation queries
validity/effectivity queries
legal citation queries with document/article/clause/point signals
```

Avoid smalltalk, onboarding, direct-intake/procedure questions, and duplicate raw query text. Since the assignment is 5 percent, a small number of requests can legitimately produce zero candidate-served rows. The default gate requires at least `100` candidate-served rows, `100` control-served rows, and `30` observation minutes. At 5 percent, expect roughly `2,000+` eligible requests to reach 100 candidate rows.

Step 6 - capture rollback evidence from the same window:

The rollback file is not emitted automatically by the request worker. The operator must run a rollback drill or live rollback capture that writes `live_rollback_log.json` with:

```text
schema_version=phase19-rollback-evidence-v1
observation_window_id=<same window>
config_fingerprint=27e0fb116397bfc8809372978c08d25d88d2b6e1ce170a79d3ff882c693f7b5c
candidate_retriever=bm25_validity_location_locked_candidate
rollback_retriever=bm25_safe_router
events:
  pre_rollback_candidate_probe
  kill_switch
  candidate_disabled
```

Each event must include a timestamp, rollback test id, matching config fingerprint, and route proof. The `kill_switch` and `candidate_disabled` events must prove `from_variant=bm25_validity_location_locked_candidate`, `to_variant=bm25_safe_router`, `served_retriever=bm25_safe_router`, `rollback_success=true`, `post_rollback_default=bm25_safe_router`, and `time_to_rollback_ms>=0`.

Step 7 - validate the three files before running the gate:

```powershell
Get-Item data/laws/eval/bm25_location_locked_live_canary_capture/live_observation_log.jsonl
Get-Item data/laws/eval/bm25_location_locked_live_canary_capture/router_access_log.jsonl
Get-Item data/laws/eval/bm25_location_locked_live_canary_capture/live_rollback_log.json
```

No artifact may contain raw queries, raw answers, provider payloads, message bodies, secrets, trace dumps, or raw chunk ids. The router access log must join every observation row by `request_id`, `observation_window_id`, `served_variant`, `served_retriever`, `subject_sha256`, `config_fingerprint`, `bucket`, and `assignment_reason`.

### Local Smoke Results

Local smoke artifacts are debug/rehearsal evidence only. They prove the instrumentation path and schema behavior, but they are not Phase D live/staging evidence and must not be used for default promotion.

Plumbing smoke:

```text
artifact_dir=data/laws/eval/bm25_location_locked_live_canary_capture/local_smoke/phaseD-local-smoke-20260707-001/
evidence_origin=local_uvicorn_smoke_test_verifier
observation_rows=7
router_rows=7
candidate_rows=0
control_rows=7
router_access_join_pass=True
phase20_decision=phase20_live_canary_capture_waiting_for_live_logs
phase_d_live_evidence=False
```

Candidate and rollback smoke:

```text
artifact_dir=data/laws/eval/bm25_location_locked_live_canary_capture/local_candidate_smoke/phaseD-local-candidate-smoke-20260707-001/
evidence_origin=local_uvicorn_candidate_smoke_uuid_patch_test_verifier
observation_rows=1
router_rows=1
candidate_rows=1
control_rows=0
served_retriever=bm25_validity_location_locked_candidate
router_access_join_pass=True
rollback_event_count=3
phase18_live_rollback_pass=True
router_access_log_redaction_pass=True
phase20_decision=phase20_live_canary_capture_waiting_for_live_logs
phase_d_live_evidence=False
```

The candidate smoke used a local-only launcher that forced a candidate-bucket UUID while still sending traffic through `/v1/session`, `/v1/ask`, the worker, `ProductionRuntime.answer()`, observation capture, and router-access capture. This is useful for instrumentation debugging, but it is deliberately not admissible as live canary evidence.

Current status:

```text
Local plumbing smoke: PASS
Runtime instrumentation path: PASS
Router access join: PASS
Candidate served local debug evidence: PASS
Rollback schema local debug evidence: PASS
Live/staging evidence: MISSING
Phase D: WAITING_FOR_LIVE_LOGS
Default promotion: NOT_ALLOWED
```

### Canary Scope

Enable the candidate only for the narrow approved scope:

- exact citation queries.
- validity/effectivity queries.
- legal citation queries with document plus article/clause/point signals.

Do not include broad natural-scenario traffic in the first live canary window.

### Capture Contract

Each observation row must include the Phase 19 fields:

```text
schema_version=phase19-live-canary-observation-v1
capture_source=live_canary_router
observation_window_id=<same window for all three files>
request_id=<stable id or hash>
query_hash/query_sha256=<sha256 only>
served_variant=candidate|control
served_retriever=bm25_validity_location_locked_candidate|bm25_safe_router
canary_enabled=true
candidate_percentage=5
bucket=<assignment bucket>
assignment_reason=canary_bucket_candidate|canary_bucket_control
subject_sha256=<sha256>
config_fingerprint=27e0fb116397bfc8809372978c08d25d88d2b6e1ce170a79d3ff882c693f7b5c
latency_ms=<positive number>
rollback_route=bm25_safe_router
```

The router access log must independently match each observation row by:

```text
request_id
observation_window_id
served_variant
served_retriever
subject_sha256
config_fingerprint
bucket
assignment_reason
```

It must also assert:

```text
evidence_source=live_canary_router_access_log
runtime_answer_observed=true
production_default_retriever=bm25_safe_router
rollback_retriever=bm25_safe_router
```

Rollback evidence must include:

```text
schema_version=phase19-rollback-evidence-v1
observation_window_id=<same window>
candidate_retriever=bm25_validity_location_locked_candidate
rollback_retriever=bm25_safe_router
config_fingerprint=27e0fb116397bfc8809372978c08d25d88d2b6e1ce170a79d3ff882c693f7b5c
events:
  pre_rollback_candidate_probe
  kill_switch
  candidate_disabled
```

### Gate Command

Run Phase 20 with the three real files:

```powershell
py -3 -m traffic_eval.gates.bm25_location_locked_live_canary_capture `
  --out-dir data/laws/eval/bm25_location_locked_live_canary_capture `
  --live-observation-log data/laws/eval/bm25_location_locked_live_canary_capture/live_observation_log.jsonl `
  --live-rollback-log data/laws/eval/bm25_location_locked_live_canary_capture/live_rollback_log.json `
  --router-access-log data/laws/eval/bm25_location_locked_live_canary_capture/router_access_log.jsonl `
  --ci
```

Expected pass decision:

```text
phase20_live_canary_capture_observed
```

Anything else is not enough evidence for expanding canary or promotion.

### Pass Criteria

The live evidence can be accepted only if:

- Phase 18 pass decision is `phase18_location_locked_canary_observation_pass`.
- Phase 18 observation mode is `live_sanitized`.
- Phase 20 decision is `phase20_live_canary_capture_observed`.
- candidate-served live rows are greater than `0` and meet the configured threshold.
- control-served live rows are greater than `0` and meet the configured threshold.
- router access join passes for every request.
- rollback evidence passes.
- redaction/schema validation passes.
- wrong top-1 exact citation remains `0`.
- pass-to-fail remains `0`.
- validity regressions remain `0`.
- source verification remains at the approved threshold.
- p95/p99 latency remains within budget.

### Stop Conditions

Immediately stop or keep waiting if any are true:

- any raw query, prompt, answer, provider payload, message, secret, or trace appears in artifacts.
- `router_access_log.jsonl` is missing or does not join all observation rows.
- `observation_window_id` differs between observation, router, and rollback logs.
- production default is not `bm25_safe_router`.
- rollback route is not `bm25_safe_router`.
- candidate rows are not actually served by `bm25_validity_location_locked_candidate`.
- control rows are not served by `bm25_safe_router`.

### Next Decision

If Phase 21 evidence passes:

```text
live canary observed
```

Then the next allowed decision is controlled canary expansion or owner review. It is still not default promotion.

If Phase 21 evidence does not pass:

```text
keep bm25_safe_router as production default
fix capture/logging/rollback evidence
rerun Phase 20
```

Hybrid BM25+vector, Graphiti, LangGraph, and broader framework work remain blocked until live canary evidence is stable.
