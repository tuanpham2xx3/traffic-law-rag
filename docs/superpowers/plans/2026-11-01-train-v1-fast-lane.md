# TRAIN V1 Fast-Lane Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Hoàn thiện dataset TRAIN v1 từ 120 substantive body gần TRAIN với controller, verifier, throughput gate và split/baseline có thể tái lập.

**Architecture:** Một builder chỉ đọc queue V1 và tạo controller revision mới gồm 12 batch cố định. Review receipt là append-only derivative; verifier dựng lại trạng thái từ source queue và receipt. Aggregate chỉ được materialize ở checkpoint 20/60/120; coverage 586 packet tiếp tục là tầng riêng.

**Tech Stack:** Python 3, JSON/JSONL, hashlib, pytest, Git.

**Spec:** `docs/superpowers/specs/2026-11-01-train-v1-fast-lane-design.md`

## Global Constraints

- Codex-only; provider calls = 0.
- Không sửa artifact lịch sử hoặc source bytes.
- Batch size = 10; checkpoint = 20/60/120.
- Throughput gate sau 20 verified body = tối thiểu 15 body/giờ.
- Tiến độ = verified body / 120, không dùng số body khớp cấu trúc.
- Gold/heldout/protected và exact current split phải được kiểm trước admission.

## Review Focus

- Heading hoặc locator không được tính thành answer unit độc lập.
- Exact quote có mặt nhưng fact rộng hơn quote phải bị blocked/revision pending.
- Một body có thể tạo zero hoặc nhiều unit; không ép one-body-one-unit.
- Resume không được reset trạng thái hoặc gửi lại body đã verified.
- Throughput tính từ timestamp hợp lệ; dữ liệu thiếu/sai không được báo PASS.

---

### Task 1: Deterministic fast-lane controller

**Files:**
- Create: `tools/data/question_pool_train_v1_controller.py`
- Create: `tests/test_question_pool_train_v1_controller.py`
- Create: `reports/question-pool-train-v1-fast-lane/controller-v1.jsonl`
- Create: `reports/question-pool-train-v1-fast-lane/summary.json`

**Interfaces:**
- Consumes: `reports/question-pool-source-universe-reconciliation-v1/train-candidate-review-queue-v1.jsonl`.
- Produces: `build_controller(rows) -> list[dict]` and `summarize_controller(rows) -> dict`.

- [ ] Write tests asserting exactly 120 substantive unmatched bodies, 12 deterministic batches of 10, all initial states `pending`, checkpoint targets 20/60/120, and no provider/admission claim.
- [ ] Run the focused test and verify RED because the controller module does not exist.
- [ ] Implement the minimal controller and CLI materialization.
- [ ] Run focused test and full relevant controller/source-universe verifier; verify GREEN.
- [ ] Commit Task 1.

### Task 2: Review receipt and state verifier

**Files:**
- Create: `tools/data/question_pool_train_v1_review.py`
- Create: `tests/test_question_pool_train_v1_review.py`
- Create: `reports/question-pool-train-v1-fast-lane/receipts/`

**Interfaces:**
- Consumes: controller row plus immutable review receipt.
- Produces: `validate_receipt(controller_row, receipt) -> list[str]` and `reduce_state(controller, receipts) -> list[dict]`.

- [ ] Test exact source/body identity, zero-or-more units, exact quote containment, Codex provenance, blocked disposition and resume idempotency.
- [ ] Verify RED.
- [ ] Implement validator/reducer without mutating controller or source queue.
- [ ] Verify GREEN and commit Task 2.

### Task 3: Progress, checkpoint and throughput gates

**Files:**
- Create: `tools/data/question_pool_train_v1_progress.py`
- Create: `tests/test_question_pool_train_v1_progress.py`

**Interfaces:**
- Consumes: reduced controller state and receipt timestamps.
- Produces: `compute_progress(rows) -> dict` with exact verified percentage, checkpoint state and throughput verdict.

- [ ] Test 0/20/60/120 states, malformed timestamps, below-15 STOP_NOT_MET and at-least-15 CONTINUE.
- [ ] Verify RED, implement, verify GREEN and commit Task 3.

### Task 4: Codex semantic review of 120 bodies

**Files:**
- Create: `reports/question-pool-train-v1-fast-lane/receipts/batch-001.jsonl` through `batch-012.jsonl`.
- Create: `reports/question-pool-train-v1-fast-lane/checkpoints/checkpoint-020.json`, `checkpoint-060.json`, `checkpoint-120.json`.

**Interfaces:**
- Consumes: controller batches and Task 2 contract.
- Produces: verified answer units or blocked dispositions, with exact quote/hash/source evidence.

- [ ] Review batches 1-2, reduce state, close checkpoint 20 and evaluate throughput.
- [ ] If throughput PASS, review batches 3-6 and close checkpoint 60.
- [ ] If checkpoint 60 PASS, review batches 7-12 and close checkpoint 120.
- [ ] Run state/source/hash/split/protected verifier and commit Task 4.

### Task 5: Dataset freeze and baseline gate

**Files:**
- Create: `reports/question-pool-train-v1-fast-lane/dataset/`
- Create: `reports/question-pool-train-v1-fast-lane/final-summary.json`
- Create: `reports/question-pool-train-v1-fast-lane/manifest.json`
- Modify: `docs/superpowers/plans/2026-10-30-question-pool-reconciliation.md`

**Interfaces:**
- Consumes: 120 final dispositions and current Gold/protected/source-group registries.
- Produces: frozen train/validation/test derivative, metrics, manifest and PASS/STOP_NOT_MET receipt.

- [ ] Exclude blocked/protected/Gold rows and build source-group-disjoint splits.
- [ ] Verify pair token limit, positive/partial/negative contract and deduplication.
- [ ] Run baseline with candidate retrieval, conditional reranking and end-to-end metrics separated.
- [ ] Record final PASS or exact STOP_NOT_MET; commit Task 5.
