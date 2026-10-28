# Balanced Legal Reranker Dataset Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Dựng edition train reranker có ít nhất 350 proposition/aspect độc lập và tối đa 550 query từ inventory toàn corpus, cân bằng theo nội dung và có validation/test độc lập.

**Architecture:** Candidate-v5 được chuyển thành inventory bất biến ở cấp proposition. Split theo component quan hệ nguồn được khóa trước; allocator chọn proposition theo floor topic, breadth theo điều và capacity thật. Author/judge/negative mining chạy sau allocation; learning curve quyết định edition production.

**Tech Stack:** Python 3.12, JSON/JSONL, tokenizer v2 pair 384, BM25/dense/current reranker, Gemini qua 9router cho Silver review, pytest, ONNX Runtime.

**Spec:** `docs/superpowers/specs/2026-10-28-balanced-legal-reranker-dataset-design.md`

## Execution readiness checkpoint — 2026-10-28

- Design/spec and task gates are implementation-ready.
- The plan-specific harness is implemented in `tools/ops/stage_harness.py`, `tools/ops/balanced_dataset_supervisor.py`, and `tools/ops/balanced_dataset_pipeline.json`.
- It provides a machine-readable stage registry, dependency/hash preflight, single-process lock, atomic checkpoint ledger, PASS/STOP gate validation, resume semantics, implemented-prefix execution, and command/artifact/metric recording.
- `validate` intentionally reports every missing stage implementation without writing the ledger. `run` executes the implemented prefix and stops at the first missing stage, so each task can be added and resumed without weakening later gates.
- A supervisor may run implemented deterministic stages, but must not fabricate missing code, silently rewrite pinned artifacts, or turn an ordinary failure into PASS.

**Readiness verdict:** `PASS_HARNESS`; Task 1 and Task 2 implementations are present.
Live task results are recorded in `reports/reranker-balanced-v1/PROGRESS.md` and
the active edition ledger. The active corrected registry is
`tools/ops/balanced_dataset_pipeline_v2.json` (ledger `execution-ledger-v2.json`):
P1 v1 is preserved but held after independent review found a missing amendment
edge and omitted table source nodes. This plan is an execution identity input: after the
first run, append checkpoints to that progress file instead of rewriting this
plan and invalidating the edition identity.

## Global Constraints

- Không ghi đè frozen299, candidate-v5, relations-v2 hoặc manifest đã pin.
- Gold/validation/test không được dùng cho train positive, negative hay prompt example.
- Topic suy ra từ proposition; cấm dùng `doc_id` làm nhãn cuối.
- Candidate hỗ trợ một phần là `partial`, không phải negative.
- Mọi query/positive đạt actual pair 384 bằng tokenizer v2.
- 550 là target có feasibility gate, không phải quota phải lấp.
- Mỗi API stage phải có budget manifest và request/token upper bound sau khi biết packet count.
- Review Codex/Gemini chỉ chứng nhận source consistency Silver, không phải expert legal certification.
- Mỗi checkpoint ghi command, hash, metric, gate và commit; train/deploy đóng tới Task 8.
- Mỗi stage CLI nhận đúng một `--harness-execution-id`; `gate.json` phải echo
  `execution_id` đó. Mọi artifact dữ liệu chính trong Interfaces phải được khai
  báo ở pipeline registry, không chỉ `summary/manifest/gate`.

## Review Focus

- Văn bản sửa đổi bị tách split khỏi văn bản gốc → Task 2 test component closure.
- Topic heuristic theo `doc_id` lọt lại → Task 3 test topic independence.
- Điều nghèo nội dung bị paraphrase để đủ quota → Task 4 test proposition uniqueness.
- Hard negative hỗ trợ một required fact → Task 6 test partial rejection.
- Macro tăng nhưng nhóm GPLX/phí giảm → Task 8 test per-stratum regression.

---

### Task 1: Canonical legal-unit inventory

**Files:**
- Create: `tools/data/build_legal_proposition_inventory.py`
- Test: `tests/test_legal_proposition_inventory.py`
- Output: `reports/reranker-balanced-v1/P0-inventory/`

**Interfaces:** `build_inventory(corpus, relations, tokenizer) -> InventoryResult`; xuất `articles.jsonl`, `legal-unit-candidates.jsonl`, `row-dispositions.jsonl`, `summary.json`, `manifest.json`. Task này chỉ tạo candidate cấu trúc; Task 3 mới tạo proposition ngữ nghĩa.

- [ ] Viết test fail cho 507 family, 5.015 canonical chunks, heading/reference boundaries, appendix/form và disposition đủ 5.616 rows.
- [ ] Chạy test, expected FAIL vì builder chưa tồn tại.
- [ ] Implement inventory offline, giữ quote/page/source hash; không gọi API.
- [ ] Chạy test và inventory thật. `PASS_INVENTORY` chỉ khi mọi chunk có disposition và số liệu khớp candidate-v5.
- [ ] Commit Task 1.

### Task 2: Rebuilt relationship graph và split

**Files:**
- Create: `tools/data/build_balanced_source_split.py`
- Test: `tests/test_balanced_source_split.py`
- Output: `reports/reranker-balanced-v1/P1-split/`

**Interfaces:** `build_relation_graph(...) -> RelationGraph`; `assign_component_splits(graph, registries) -> SplitResult`; xuất relation evidence, component registry, split decisions và unresolved list. `relations-v2` là reference input.

- [ ] Test fail: canonical family, exact/near duplicate body, quan hệ gốc–sửa đổi–bãi bỏ–hướng dẫn và citation reference phải đóng component; Gold không thể thành train.
- [ ] Rebuild relation edition mới từ candidate-v5 và registries; không kế thừa boolean eligibility của relations-v2.
- [ ] Implement graph closure; xử lý hoặc quarantine 140 unassigned, 10 corrected-origin và 5 conflict.
- [ ] Verify không overlap source group/family/body hash giữa train/validation/test.
- [ ] Gate `PASS_SPLIT` hoặc `STOP_NOT_MET_SPLIT`; commit.

### Task 3: Proposition extraction và taxonomy

**Files:**
- Create: `tools/data/prepare_proposition_review.py`
- Create: `tools/data/run_proposition_review.py`
- Test: `tests/test_proposition_review.py`
- Output: `reports/reranker-balanced-v1/P2-propositions/`

**Interfaces:** xuất proposition đã review gồm actor/action/conditions/exceptions/outcome/topic/intent/validity và raw provenance; xuất immutable `taxonomy-v1.json`.

- [ ] Test schema, validity enum, query historical/source-relative và test topic không đổi khi chỉ đổi `doc_id`.
- [ ] Chuẩn bị immutable pilot 2 proposition/topic, có bảng, sửa đổi, multi-condition và thiếu context.
- [ ] Author/judge độc lập; Codex review toàn pilot. PASS ≥90%, 0 wrong-source accept.
- [ ] Nếu fail, revision prompt/schema và chạy lại đúng một lần; fail lần hai → `STOP_NOT_MET_TAXONOMY`.
- [ ] Chạy wave toàn inventory trong budget; audit raw → export; commit.
- [ ] Trước wave, ghi budget manifest từ packet count; không reset counter khi revision prompt.

### Task 4: Feasibility và constrained allocation

**Files:**
- Create: `tools/data/allocate_balanced_reranker_dataset.py`
- Test: `tests/test_balanced_reranker_allocation.py`
- Output: `reports/reranker-balanced-v1/P3-allocation/`

**Interfaces:** nhận taxonomy-v1 hash; xuất nested `slots-150/300/450/550.json`, coverage matrix và feasibility report, tách `coverage_units` khỏi `training_queries`.

- [ ] Test edition550 có floor 35 units và 50 queries/topic, query range 9–22%; subset thật sự `S150 ⊂ S300 ⊂ S450 ⊂ S550`, có đủ topic; breadth-first, max 2 query/unit và max 6/article.
- [ ] Test không có demand log thì mọi hệ số demand bằng nhau.
- [ ] Test demand input chỉ nhận aggregate đã ẩn danh, reject IP/session/raw chat.
- [ ] Implement deterministic allocator, ghi disposition cho mọi proposition.
- [ ] Taxonomy hash đổi → invalidate allocation. Dưới 350 units → `STOP_NOT_MET_FEASIBILITY`, không gọi author. Có ≥350 units nhưng <550 query → `PASS_ALLOCATION_BOUNDED_N` và chạy các subset đến N. Đủ550 → `PASS_ALLOCATION_550`.
- [ ] Review mọi cap exception và mẫu phân tầng; commit.

### Task 5: Query authoring và positive verification

**Files:**
- Create: `tools/data/run_balanced_query_authoring.py`
- Test: `tests/test_balanced_query_authoring.py`
- Output: `reports/reranker-balanced-v1/P4-queries/`

**Interfaces:** xuất natural query, facts, verified positives, pair-384 audit và quarantine; train/validation/test dùng output root, prompt examples và reviewer queue tách biệt.

- [ ] Test standalone, tình huống, typo/slang, multi-intent và resolved follow-up.
- [ ] Pin exact runtime query contract. Follow-up lưu raw turn/context và resolved query thật mà reranker nhận.
- [ ] Khóa heldout allocation trước: validation ≥70, test ≥100; không dùng query/answer heldout làm train prompt example.
- [ ] Pilot 10/topic; review đủ 70. PASS ≥90%, 0 wrong-source và 0 incomplete broad-list accept.
- [ ] Chạy bounded waves; mỗi wave audit raw, semantic dedup và phân bố.
- [ ] Hai wave liên tiếp thêm <20% novel accepted trong một topic → dừng topic đó, ghi nguyên nhân.
- [ ] Commit accepted Silver và quarantine riêng.

### Task 6: Multi-positive và verified negatives

**Files:**
- Create: `tools/data/mine_balanced_reranker_pairs.py`
- Test: `tests/test_balanced_reranker_pairs.py`
- Output: `reports/reranker-balanced-v1/P5-pairs/`

**Interfaces:** xuất positives, partials, unlabeled và 4–6 candidate negatives/query kèm raw verdict.

- [ ] Test sai điểm/chủ thể/phương tiện/ngưỡng/ngoại lệ và alternate positive.
- [ ] Mine BM25+dense+reranker; judge từng candidate với từng required fact.
- [ ] Gate tối thiểu 2 verified negatives/query, mục tiêu 4–6; partial/uncertain không export negative.
- [ ] Review toàn high-risk/disputed và mẫu ngẫu nhiên phân tầng; commit.

### Task 7: Freeze dataset editions

**Files:**
- Create: `tools/data/freeze_balanced_reranker_dataset.py`
- Test: `tests/test_freeze_balanced_reranker_dataset.py`
- Output: `reports/reranker-balanced-v1/P6-freeze/`

**Interfaces:** xuất nested train editions và heldout đã author/review độc lập từ Task 5, coverage matrices, HTML review và manifests.

- [ ] Dựng verdict lại từ raw; reject string boolean và stale fact revision.
- [ ] Verify không source component/query family/proposition giao nhau giữa split.
- [ ] Map lại từng frozen299 vào proposition mới; chỉ tái dùng query text nếu rejudge topic/scope/validity PASS.
- [ ] Báo macro/micro distribution theo topic, intent, điều, văn bản, phương tiện, risk và style.
- [ ] `PASS_DATASET` chỉ khi mọi mẫu qua source/scope/token/dedup/negative/provenance.
- [ ] Commit frozen edition; chưa mark train-ready.

### Task 8: Baseline và learning curve

**Files:**
- Create: `tools/eval/run_balanced_reranker_learning_curve.py`
- Test: `tests/test_balanced_reranker_learning_curve.py`
- Output: `reports/reranker-balanced-v1/P7-learning-curve/`

**Interfaces:** xuất Stage A candidate retrieval, Stage B conditional reranker, Stage C end-to-end; models 150/300/450/550, metrics và resource report.

- [ ] Test candidate-pool identity, metric denominators, retrieval-miss/reranker-miss separation và per-topic regression gate.
- [ ] Freeze same-protocol baseline predictions/hashes.
- [ ] Train nested subsets trên Colab; export ONNX/INT8 và verify parity.
- [ ] Stage A đo Recall@10/@20; Stage B đo conditional MRR@10/nDCG@10; Stage C đo end-to-end, all-hit, document mismatch, citation, latency/RAM.
- [ ] Dùng validation chọn edition/checkpoint; khóa lựa chọn rồi mới chạy test một lần.
- [ ] Chọn edition nhỏ nhất đạt non-inferiority margin 1 điểm macro nDCG@10 bằng paired bootstrap 95% CI, không topic trọng yếu giảm >2 điểm và wrong-accept vẫn 0.
- [ ] Commit model hash và kết quả.

### Task 9: Independent closeout

**Files:**
- Create: `tools/ops/close_balanced_reranker_dataset.py`
- Create: `reports/reranker-balanced-v1/FINAL_REPORT.md`
- Update: `reports/reranker-ready-20261025/COVERAGE_EXPANSION_PLAN.md` chỉ bằng link/trạng thái.

- [ ] Fresh review code, leakage, toàn high-risk và random stratified samples.
- [ ] Chạy test mới + parser/source/split/reranker validators; chạy `graphify update .`.
- [ ] Ghi exact metrics, usage, limitations và decision `PASS_TRAIN`, `RESEARCH_ONLY` hoặc `STOP_NOT_MET`.
- [ ] Commit closeout. Deploy cần release plan riêng.

## Stop rules

- Lỗi thường phải chẩn đoán, sửa bằng revision và chạy tiếp trong budget.
- Chỉ dừng tại gate: unresolved split, taxonomy pilot fail hai lần, thiếu proposition capacity, provider/budget hết, hoặc evaluation không đạt regression threshold.
- STOP giữ toàn artifact và số tối đa thật; không nới split/topic/source/negative để ép pass.

## Decision flow

1. Inventory hoặc relation/split chưa kín → sửa/revision tại Task 1–2, chưa gọi LLM.
2. Taxonomy pilot fail → sửa một revision; fail lần hai → dừng taxonomy.
3. `<350` coverage units → dừng và mở plan bổ sung nguồn/context riêng.
4. `>=350` units nhưng `<550` queries → author/train edition N, learning curve kết thúc ở N.
5. `>=550` valid queries → chạy đủ 150/300/450/550.
6. Learning curve plateau → chọn edition nhỏ nhất đạt non-inferiority; không tiếp tục tăng chỉ vì còn dữ liệu.
7. Validation đạt nhưng test fail → `RESEARCH_ONLY`; không chỉnh model theo test, tạo protocol/test revision mới cho vòng nghiên cứu sau.
