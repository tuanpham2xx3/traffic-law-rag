# TRAIN V1 Fast-Lane Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Hoàn thiện dataset TRAIN v1 từ 120 substantive body gần TRAIN với controller, verifier, throughput gate và split/baseline có thể tái lập.

**Architecture:** Một builder chỉ đọc queue V1 và tạo controller revision mới gồm 12 batch cố định. Review receipt là append-only derivative; verifier dựng lại trạng thái từ source queue và receipt. Aggregate chỉ được materialize ở checkpoint 20/60/120; coverage 586 packet tiếp tục là tầng riêng.

**Tech Stack:** Python 3, JSON/JSONL, hashlib, pytest, Git.

**Spec:** `docs/superpowers/specs/2026-11-01-train-v1-fast-lane-design.md`

## Current execution result (2026-11-01)

- Semantic review reached 120/120 dispositions (100% review completion): 114 source-supported bodies, 6 blocked, 125 answer units. Provider calls: 0.
- Source text and body hash match the pinned source inventory for 120/120. In the current workspace base chunk build, text matches for 120/120 but the source-record `content_hash` matches only 43/120; the other 77 require a hash-pinned rebind before admission.
- Exact current split: 116 quarantine, 4 marked `train` with `train_admitted=false`, 0 admitted.
- Current V72 family join: all 16 candidate families are quarantined as source/scope; direct exact-family overlap with `gold_reserved` is 0. Protected-scope clearance is still not certified. Quarantine is not proof of Gold leakage.
- Final gate: `STOP_NOT_MET_CURRENT_SPLIT`. No dataset rows were added and no baseline was run on these bodies.
- Detailed receipt: `reports/question-pool-train-v1-fast-lane/final-summary.json`; machine audit: `reports/question-pool-train-v1-fast-lane/checkpoints/audit-v1.json`.
- Continuation from this STOP gate is defined in `docs/superpowers/plans/2026-11-01-train-v1-completion.md`; Luna should start at Task 1 there and must not treat this fast-lane checkpoint as project completion.
- The initial review-wave files `receipts/batch-001.jsonl` and `receipts/batch-002.jsonl` group 20 and 40 bodies respectively. The canonical controller-batch receipt partition is `receipts/controller-batches/batch-001.jsonl` through `batch-012.jsonl` (10 each).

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

- [x] Write tests asserting exactly 120 substantive unmatched bodies, 12 deterministic batches of 10, all initial states `pending`, checkpoint targets 20/60/120, and no provider/admission claim.
- [x] Run the focused test and verify RED because the controller module does not exist.
- [x] Implement the minimal controller and CLI materialization.
- [x] Run focused test and full relevant controller/source-universe verifier; verify GREEN.
- [x] Commit Task 1 (`de9fa82f`).

### Task 2: Review receipt and state verifier

**Files:**
- Create: `tools/data/question_pool_train_v1_review.py`
- Create: `tests/test_question_pool_train_v1_review.py`
- Create: `reports/question-pool-train-v1-fast-lane/receipts/`

**Interfaces:**
- Consumes: controller row plus immutable review receipt.
- Produces: `validate_receipt(controller_row, receipt) -> list[str]` and `reduce_state(controller, receipts) -> list[dict]`.

- [x] Test exact source/body identity, zero-or-more units, exact quote containment, Codex provenance, blocked disposition and resume idempotency.
- [x] Verify RED.
- [x] Implement validator/reducer without mutating controller or source queue.
- [x] Verify GREEN; included in the current scoped checkpoint commit.

### Task 3: Progress, checkpoint and throughput gates

**Files:**
- Create: `tools/data/question_pool_train_v1_progress.py`
- Create: `tests/test_question_pool_train_v1_progress.py`

**Interfaces:**
- Consumes: reduced controller state and receipt timestamps.
- Produces: `compute_progress(rows) -> dict` with exact verified percentage, checkpoint state and throughput verdict.

- [x] Test 0/20/60/120 states, malformed timestamps, below-15 STOP_NOT_MET and at-least-15 CONTINUE.
- [x] Verify RED, implement and verify GREEN; included in the current scoped checkpoint commit.

### Task 4: Codex semantic review of 120 bodies

**Files:**
- Create: `reports/question-pool-train-v1-fast-lane/receipts/batch-001.jsonl` through `batch-012.jsonl`.
- Create: `reports/question-pool-train-v1-fast-lane/checkpoints/checkpoint-020.json`, `checkpoint-060.json`, `checkpoint-120.json`.

**Interfaces:**
- Consumes: controller batches and Task 2 contract.
- Produces: verified answer units or blocked dispositions, with exact quote/hash/source evidence.

- [x] Review all 120 controller bodies and create immutable Codex receipts; checkpoints 20/60/120 reached.
- [x] Run state/source/hash/split/protected audit. Semantic review passed, but source hash rebind, current split admission and complete protected-scope closure remain unmet; see exact audit counts above.
- [x] Record `STOP_NOT_MET_CURRENT_SPLIT`; no candidate was admitted or promoted.

### Task 5: Dataset freeze and baseline gate

**Files:**
- Create: `reports/question-pool-train-v1-fast-lane/dataset/`
- Create: `reports/question-pool-train-v1-fast-lane/final-summary.json`
- Create: `reports/question-pool-train-v1-fast-lane/manifest.json`
- Modify: `docs/superpowers/plans/2026-10-30-question-pool-reconciliation.md`

**Interfaces:**
- Consumes: 120 final dispositions and current Gold/protected/source-group registries.
- Produces: frozen train/validation/test derivative, metrics, manifest and PASS/STOP_NOT_MET receipt.

- [ ] Build a new hash-pinned, source-group-disjoint split after reconciling the 16 families against exact current chunks and Gold/heldout relations. **Blocked:** current exact split admits 0/120; 77 source-record content hashes need rebind.
- [ ] Verify pair token limit, positive/partial/negative contract and deduplication after split admission.
- [ ] Run candidate retrieval, conditional reranking and end-to-end baseline after split admission.
- [x] Record final `STOP_NOT_MET_CURRENT_SPLIT` in `final-summary.json` and `manifest-v1.json`; no TRAIN data was created.
