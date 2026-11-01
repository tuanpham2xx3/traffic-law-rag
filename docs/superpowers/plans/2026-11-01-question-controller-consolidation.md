# Question Controller Consolidation Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Dựng một controller câu hỏi hiện hành duy nhất, migrate bộ merged100 qua gate có thể kiểm chứng và chấm dứt việc gọi mapping trung gian là TRAIN pass.

**Architecture:** Một artifact registry phân loại edition cũ; một migration builder tạo question lifecycle rows từ các parent hash-pinned; một verifier fail-closed chứng nhận source/unit/label/token/split/protected gates. Pilot 5 câu phải đạt trước khi cùng pipeline xử lý 100 câu. Ledger613, V72 và merged100 giữ bất biến.

**Tech Stack:** Python 3.12, pytest, JSON/JSONL, SHA-256, các verifier/relation-map hiện có.

**Spec:** `docs/superpowers/specs/2026-11-01-question-controller-consolidation-design.md`

## Global Constraints

- Provider calls = 0; không dùng 9Router, Gemini hoặc LLM judge.
- Không mở nội dung Gold/test; chỉ dùng registry/hash/family metadata đã được phép.
- Không sửa byte ledger613, V72, merged100 hoặc historical reports.
- Chỉ `reports/question-pool-controller-v2/current-controller.json` được dùng để báo số TRAIN hiện hành.
- Không dùng từ `pass` đơn lẻ; báo riêng `source_valid`, `gate_valid`, `train_admitted`, `blocked`.
- Mọi output revision là immutable và có manifest pin cả input lẫn output.
- Mỗi task dùng TDD, chạy RED trước GREEN, commit đúng phạm vi và không stage file dirty ngoài task.

## Review Focus

- Artifact cũ có flag `PASS` nhưng registry không `CURRENT`: không được vào metric; test ở Task 1.
- String `"false"` hoặc thiếu boolean: verifier phải reject; test ở Task 2.
- Family/chunk parent thay đổi sau parser revision: verdict cũ phải invalid; test ở Task 3.
- Candidate partial bị gán negative hoặc duplicate nội dung: admission phải fail; test ở Task 4.
- Exact split thiếu dù admission boolean true: câu phải `BLOCKED`; test ở Task 5.

---

### Task 1: Artifact registry và current pointer

**Files:**
- Create: `tools/data/question_controller_v2_registry.py`
- Create: `tests/test_question_controller_v2_registry.py`
- Create: `reports/question-pool-controller-v2/artifact-registry-v1/`

**Interfaces:**
- Produces: `build_registry(entries: list[dict]) -> dict`, `verify_registry(path: Path) -> dict`.
- Registry entries gồm `artifact_path`, `artifact_sha256`, `role`, `status`, `superseded_by`, `reason`.

- [ ] Viết test fail cho nhiều hơn một controller `CURRENT`, artifact hash drift và historical artifact bị tính metric.
- [ ] Chạy `py -3.12 -m pytest tests/test_question_controller_v2_registry.py -q`; xác nhận RED vì module chưa tồn tại.
- [ ] Implement registry; đánh dấu V72/merged100/ledger613 là immutable parents, v5/v6 là `INVALIDATED_DO_NOT_USE`, v7 và parser candidate là historical inputs; chưa tạo TRAIN admission.
- [ ] Chạy test; yêu cầu PASS và `provider_calls == 0`.
- [ ] Pin output manifest và kiểm staged Git blob hash trước commit.
- [ ] Commit: `Add authoritative question artifact registry`.

### Task 2: Lifecycle schema và fail-closed verifier

**Files:**
- Create: `tools/data/question_controller_v2_contract.py`
- Create: `tests/test_question_controller_v2_contract.py`

**Interfaces:**
- Produces: `classify_question(row: dict) -> str`, `verify_question_row(row: dict) -> list[str]`.
- Booleans: `source_valid`, `gate_valid`, `train_admitted`; terminal dispositions: `TRAIN_ADMITTED`, `BLOCKED`.

- [ ] Viết test fail cho boolean sai kiểu, thiếu parent hash, `TRAIN_ADMITTED` thiếu một gate, blocker rỗng và metric dùng state trung gian.
- [ ] Chạy test và xác nhận RED.
- [ ] Implement contract với tập gate cố định: source, unit, labels, pair384, split witness, protected scope, controller admission.
- [ ] Chạy test; yêu cầu PASS.
- [ ] Commit: `Add fail closed question lifecycle contract`.

### Task 3: Ledger derivative và label integrity

**Files:**
- Create: `tools/data/question_controller_v2_units.py`
- Create: `tests/test_question_controller_v2_units.py`
- Create: `reports/question-pool-controller-v2/bounded-ledger-r1/`

**Interfaces:**
- Produces: `build_ledger_derivative(parent_units: list[dict], proposals: list[dict]) -> LedgerRevision`.
- Parent ledger hash và mỗi new/revised unit phải lưu source quote/hash, canonical family, reviewer và disposition.

- [ ] Viết test fail bảo đảm ledger613 byte/hash bất biến, unit trùng bị reject, fact revision có ID mới, hai ND-67 facts có source-backed unit riêng.
- [ ] Viết test fail để partial-as-negative và duplicate passage negative bị reject.
- [ ] Chạy test và xác nhận RED.
- [ ] Implement derivative; không sửa unit cũ, không nâng proposal thành unit nếu quote/family/source hash lệch.
- [ ] Chạy test; yêu cầu PASS và ledger parent vẫn đúng hash pin.
- [ ] Commit: `Create bounded unit ledger derivative`.

### Task 4: Pilot 5 migration builder

**Files:**
- Create: `tools/data/question_controller_v2_migrate.py`
- Create: `tests/test_question_controller_v2_migrate.py`
- Create: `reports/question-pool-controller-v2/pilot5-v1/`

**Interfaces:**
- Consumes: registry, lifecycle contract, bounded-ledger-r1, merged100 v3, ND-156 appendix candidate v1 và current split/relation registries.
- Produces: `migrate_questions(question_ids: list[str], inputs: MigrationInputs) -> list[dict]`.

- [ ] Pin đúng năm ID/hash trong spec; test fail nếu parent row drift hoặc đổi thứ tự không được khai báo.
- [ ] Viết test fail cho full scope, scoped subset, multi-unit, ND-67 unit derivative và ND-156 family rebind.
- [ ] Test phải chứng minh parent row không đổi, family cũ invalid, provider calls 0 và mọi row có terminal disposition.
- [ ] Chạy test và xác nhận RED.
- [ ] Implement builder chỉ tạo derivative; ND-67 dùng unit derivative Task 3, ND-156 dùng `phu_luc_i` chunks `0135/0136`; không tự tạo split witness.
- [ ] Rejudge candidate labels khi fact/family hash đổi; giữ partial riêng, dedup passage content.
- [ ] Chạy test; yêu cầu PASS.
- [ ] Xuất pilot5 manifest/receipt, chạy lại builder trong thư mục tạm và yêu cầu output hash tái lập.
- [ ] Commit: `Build five question controller migration pilot`.

### Task 5: Exact split và protected-scope admission

**Files:**
- Create: `tools/data/question_controller_v2_admission.py`
- Create: `tests/test_question_controller_v2_admission.py`
- Create: `reports/question-pool-controller-v2/pilot5-admission-v1/`

**Interfaces:**
- Produces: `admit_question(row: dict, split_index: dict, relation_registry: dict, protected_registry: dict) -> dict`.

- [ ] Viết test fail: admission boolean không thay witness row; thiếu Appendix-I component decision phải `BLOCKED`; protected overlap phải reject.
- [ ] Chạy test và xác nhận RED.
- [ ] Implement exact witness matching theo question/fact/chunk/source-group/component revision.
- [ ] Tạo Appendix-I component/split derivative chỉ khi registry evidence đủ; nếu không, giữ hai câu ND-156 `BLOCKED` với `STOP_NOT_MET_EXACT_SPLIT_OR_PROTECTED_EVIDENCE`.
- [ ] Chạy test; yêu cầu PASS.
- [ ] Chạy pilot acceptance: 5/5 có final disposition, không ID/family cũ, không false admission, provider calls 0.
- [ ] Nếu pilot fail do code/test, sửa và chạy lại; nếu thiếu evidence thật, ghi `STOP_NOT_MET` cho row nhưng tiếp tục vì flow đã fail-closed.
- [ ] Commit: `Gate question admission with exact witnesses`.

### Task 6: Migrate và phân loại đủ 100 câu

**Files:**
- Create: `tools/data/question_controller_v2_batch.py`
- Create: `tests/test_question_controller_v2_batch.py`
- Create: `reports/question-pool-controller-v2/merged100-r1/`

**Interfaces:**
- Consumes: chính các API đã pass pilot; không có code path riêng cho batch100.
- Produces: 100 lifecycle rows, dispositions, blocker ledger và manifest.

- [ ] Viết test fail yêu cầu đúng 100 ID/hash parent, không duplicate, không missing disposition và counts tổng bằng 100.
- [ ] Chạy test và xác nhận RED.
- [ ] Chạy cùng migration/admission pipeline cho 100 câu.
- [ ] Với mỗi câu, chỉ nhận `TRAIN_ADMITTED` khi mọi gate cùng revision; các câu khác `BLOCKED` với blocker code cụ thể.
- [ ] Chạy label/token/source/split tests; yêu cầu pair ≤384, ≥2 negative khác nội dung, 0 partial-as-negative, 0 protected overlap chưa giải quyết.
- [ ] Verify manifest, output hash và Git-index blob hash.
- [ ] Commit: `Migrate merged100 into unified lifecycle controller`.

### Task 7: Current controller và báo cáo không nhập nhằng

**Files:**
- Create: `tools/data/question_controller_v2_publish.py`
- Create: `tests/test_question_controller_v2_publish.py`
- Create: `reports/question-pool-controller-v2/current-controller.json`
- Create: `reports/question-pool-controller-v2/summary.json`

**Interfaces:**
- Produces: `publish_current_controller(revision_dir: Path, registry: dict) -> dict`.

- [ ] Viết test fail khi pointer hash lệch, hai controller current, counts không cộng thành 100, hoặc report gọi source-valid là TRAIN pass.
- [ ] Chạy test và xác nhận RED.
- [ ] Implement atomic pointer payload pin revision/registry hashes và bốn lifecycle counts.
- [ ] Summary phải đếm các boolean tích lũy `source_valid`, `gate_valid`, `train_admitted` và terminal `blocked`, kèm blocker counts; tuyệt đối không có key `passed` chung.
- [ ] Chạy test; yêu cầu PASS.
- [ ] Commit: `Publish authoritative question controller`.

### Task 8: Full verification, graph update và handoff cho training

**Files:**
- Modify: `AGENTS.md`
- Modify: `docs/superpowers/plans/2026-11-01-unified37-question-allocation.md`
- Create: `reports/question-pool-controller-v2/final-receipt.md`

**Interfaces:**
- Consumes: current controller và tất cả manifests.
- Produces: một receipt có lệnh, commit, hashes, counts, blockers và next locked action.

- [ ] Chạy toàn bộ test mới cộng regression hiện hành cho chunker, relation map, reconciliation và admission.
- [ ] Chạy verifier read-only từ clone/temporary location để chứng minh pointer không phụ thuộc working tree.
- [ ] Chạy `py -3.12 -m graphify update .`; ghi node/edge count và warning liên quan.
- [ ] Kiểm mọi manifest output với staged Git blob; 0 mismatch.
- [ ] Ghi AGENTS rule: chỉ current controller được báo TRAIN; mapping/source-valid không được gọi là pass.
- [ ] Ghi final receipt với provider calls 0, Gold/test text unopened, counts thật và mọi `STOP_NOT_MET` còn lại.
- [ ] Commit: `Finalize question controller consolidation`.

## Plan Done Condition

Plan chỉ được dừng khi Tasks 1–8 hoàn tất và current controller có đúng 100 lifecycle rows, hoặc khi một row gặp `STOP_NOT_MET` do thiếu evidence thật nhưng toàn bộ các row khác đã được xử lý và controller vẫn xuất trạng thái cuối cùng cho đủ 100. Không được dừng ở smoke test, pilot pass hay source mapping. Không sinh thêm câu và không train trong plan này.


## User-directed pilot admission checkpoint (2026-11-01)

The user requested that the five reviewed pilot questions be added to TRAIN. Published `current-merged100-r1` with the five gate-valid pilot rows admitted and the other 95 rows explicitly blocked as not revalidated in this controller revision. This satisfies the immediate five-question admission request but does not complete semantic migration/review of the other 95 rows; do not mark the broader 100-question migration plan complete on this basis. Model training and promotion were not performed.


## Next-ten admission checkpoint (2026-11-01)

The next ten rows were source-reviewed and admitted in a new immutable controller revision, `current-merged100-r2`. The five r1 rows remain admitted; r1 is registered historical and its bytes were preserved. Current pointer verification passes with 100 unique lifecycle rows, 15 source-valid/gate-valid/TRAIN-admitted, and 85 blocked as `not_revalidated_in_current_controller_revision`.

- New reviewed IDs: `unified37-pilot-b01-002`, `-004` through `-012` (10 rows; `-003` was already admitted in r1).
- Export: 69 pairs (15 positive, 54 negative), max 201/384 encoded tokens. Six candidates across the new ten are `partial` and are excluded from negative and pair exports.
- Source/split admission evidence: 50 exact candidate witnesses, 3/3 protected groups clear, provider calls 0, Gold/test text unopened. Page 32 of the pinned ND-156 PDF was visually checked: the candidate previously classified under Article 29 is an Appendix III sample; r2 uses a derived Appendix III family/witness. This is a structural-family correction, not an OCR correction.
- The r2 admission-evidence original remains unchanged. Its metadata-only correction v1 had a corrupted Appendix III display string. Use correction v3, which pins v1's hash and records the correct `ND-156-2024::phụ_lục_iii` string without changing gate decisions; the intermediate malformed v2 attempt is retained as `.invalidated` provenance, outside JSON discovery.
- Verification: current-controller verifier passed; relevant six-module test suite passed 21 tests. Full repository test collection remains blocked by the unrelated missing module `traffic_rag.runtime.role_aware_numeric_guard_v2`. Graphify update completed: 14,725 nodes, 44,811 edges, 499 communities; 9 SQL files were skipped because `tree_sitter_sql` is not installed.

This completes the user's immediate “next 10” request only. It does not complete the 100-row semantic migration, train or promote a reranker, certify whole-document OCR, or establish current legal validity. The next action is the following ten candidate rows under the same source/split/protected-evidence gates; do not infer admission from counts or reuse stale family witnesses.


## Next-15 question review checkpoint ? 2026-11-01 (r4)

- Reviewed the next 15 parent rows: `unified37-pilot-b01-013` through `-025`, plus `unified37-pilot50-026` and `-027`. Source quotes, all five pinned source Markdown/PDF hashes, 10 PDF page images, question hashes, pair visibility, exact split witnesses, and protected registries were checked. The parent question file and Silver unit ledger were not modified.
- Rejudged list questions into answer components and marked seven genuinely overlapping candidates as `partial`; none were exported as negatives. Every included question has one positive, at least two distinct negative passages, and complete passage visibility within 384 tokens.
- Three source-unit mappings were initially incomplete. Codex manually reviewed existing hash-pinned Silver units and emitted question-scoped crosswalk overlays for `b01-020`, `b01-022`, and `b01-024`; the parent crosswalk and unit ledger remain immutable. The overlay records unit/source/PDF hashes and explicit scope, and does not certify whole ledger units or current legal validity.
- The first publication `current-merged100-r3` conservatively left those three blocked. It is preserved as historical. Corrected derivative `current-merged100-r4` revalidated the 15 rows; all 15 passed source, unit, labels, pair-384, exact split, and protected-scope gates.
- Current controller: 100 lifecycle rows; 30 source-valid, 30 gate-valid and TRAIN-admitted; 70 blocked because not reviewed in this controller revision. Train export has 137 pairs (30 positive, 107 negative), max 351/384 tokens; 13 partial candidates are preserved but excluded from pairs. Exact split evidence covers 75 candidate rows; 7/7 source groups passed protected-scope checks.
- Verification: current controller and registry verifier passed; targeted controller suite 43 passed; previous r3 artifact bytes preserved. Provider calls 0; Gold/test text unopened; no model training or promotion. Page checks do not certify full OCR editions or current legal validity.
- Next batch candidates in parent order begin `unified37-pilot50-028` through `-037`, then `-039` through `-043`; recheck their hashes, quote/source pages, unit mapping and exact current admission witnesses before review.
