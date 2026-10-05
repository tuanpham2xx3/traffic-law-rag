# Calibrated Evidence v2 Final Gates Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task.

**Goal:** Hoàn tất transport/budget, calibration, reporter và quyết định heldout cho v2 mà không làm giả provider usage hay thay đổi mẫu số.

**Architecture:** Giữ coordinator ledger làm nguồn sự thật; worker chỉ nhận compact payload đã xác thực và trả payload có usage. Reporter chỉ đọc case record bất biến và artifact alignment độc lập. Provider dispatch chỉ mở sau budget canary, code/prompt freeze và calibration gate.

**Tech Stack:** Python 3.12, pytest, SQLite ledger, JSON canonical SHA-256, Daytona/Antigravity worker hiện có.

**Spec:** `docs/superpowers/plans/2026-10-05-calibrated-evidence-integration-v2.md`, `docs/superpowers/specs/2026-10-05-calibrated-evidence-policy-design.md`

## Global Constraints

- Giữ 24 calibration + 48 heldout; kế hoạch 432 attempts, hard cap 500.
- Không mở heldout để tune; không đổi threshold hoặc denominator sau khi thấy kết quả.
- `shadow_only=true`, `may_override_guard=false`, chưa triển khai serving.
- Không retry tự do; mọi retry là revision/attempt mới và tính vào cap.
- Không coi character estimate là token usage thật.
- Không log prompt đầy đủ, provider secret, raw response hoặc credential.

## Review Focus

- Worker trả output thiếu/duplicate/không parse được → batch fail-closed, không mất attempt.
- Crash sau dispatch claim → không export lại cùng attempt.
- Payload compact có Unicode/non-BMP và offset sai → reject, không fuzzy repair.
- Alignment thiếu/mismatch/AI-adjudicated → report unavailable/incomplete, không tự pass.
- Provider usage không có hoặc vượt cap → dispatch gate đóng.

### Task 1: Hoàn thiện transport và budget proof

**Files:**
- Modify: `tools/eval/calibrated_evidence_transport_v2.py`
- Modify: `tools/eval/calibrated_evidence_compact_v2.py`
- Create: `tools/eval/calibrated_evidence_budget_v2.py`
- Test: `tests/test_calibrated_evidence_transport_v2.py`
- Test: `tests/test_calibrated_evidence_compact_v2.py`
- Test: `tests/test_calibrated_evidence_budget_v2.py`

**Interfaces:**
- `measure_budget(rows: list[dict], *, config: dict) -> dict` chỉ tổng hợp usage đã worker xác nhận.
- `validate_budget_proof(proof: dict, *, expected_config: dict, cap: int) -> None`.
- `dispatch_gate(proof)` chỉ trả eligible khi proof có canary, worst-case, config hash và usage thật.

- [ ] Thêm test fail cho usage thiếu, usage âm, config lệch, output vượt 3072 và proof chỉ có character estimate.
- [ ] Implement proof schema canonical, pin worker/codec/config, lưu min/max/p50/p95 và sample IDs.
- [ ] Chạy focused tests; expected toàn bộ transport/compact/budget pass.

### Task 2: Canary worker thật, một lần, có ledger claim

**Files:**
- Create: `tools/eval/run_calibrated_budget_canary.py`
- Create: `reports/calibrated-evidence-policy-v2/budget-canary/README.md`
- Modify: `.superpowers/sdd/2026-10-05-calibrated-evidence-integration-v2/progress.md`

**Interfaces:**
- Canary nhận đúng compact wire v2, một job synthetic worst-case, timeout 60s, output cap 3072.
- Kết quả chỉ lưu metadata: attempt ID, status, elapsed, usage, hashes; không lưu secret/raw response.

- [ ] Preflight read-only worker/model/config và kiểm tra cap còn đủ.
- [ ] Claim đúng một attempt trong SQLite trước export.
- [ ] Ghi usage thật hoặc ghi `unavailable`; không suy luận từ ký tự.
- [ ] Nếu provider không trả usage, giữ dispatch khóa và ghi blocker.

### Task 3: Freeze revision sau calibration

**Files:**
- Modify: `tools/eval/calibrated_evidence_trial_v2.py`
- Create: `tools/eval/freeze_calibrated_revision_v2.py`
- Test: `tests/test_calibrated_evidence_freeze_v2.py`

- [ ] Test sửa code/prompt/config/sidecar sau freeze bị reject.
- [ ] Pin code closure, prompt hashes, worker/codec hashes, corpus/sidecar hashes và budget proof.
- [ ] Tạo revision ID bất biến; mọi thay đổi sau đó phải dùng revision mới và tính reserve.

### Task 4: Calibration execution (24 cases)

**Files:**
- Modify: `tools/eval/calibrated_evidence_trial_v2.py`
- Create: `tools/eval/run_calibration_v2.py`
- Test: `tests/test_calibrated_evidence_calibration_v2.py`

- [ ] Chạy 24 calibration cases theo 6 stage × 4 arms, tối đa 144 attempts.
- [ ] Ghi mọi success/failure/pending/not_run; không best-of và không retry ngoài ledger.
- [ ] Reporter tính detection, handling, citation, wrong-accept và Wilson intervals riêng.
- [ ] Chỉ cho phép tối đa 2 revision changes trong 68 reserve.

### Task 5: Independent alignment và report

**Files:**
- Modify: `tools/eval/calibrated_evidence_report_v2.py`
- Create: `tools/eval/author_alignment_manifest_v2.py`
- Test: `tests/test_calibrated_evidence_report_v2.py`

- [ ] Validate alignment độc lập: matched/duplicate/invented/missed/unknown, origin offsets, reviewer provenance.
- [ ] Missing alignment hoặc AI-only labels phải hiện `incomplete/unavailable`, không pass giả.
- [ ] Xuất report calibration với denominators, intervals, failures, supersessions và provenance.

### Task 6: Heldout gate và quyết định cuối

**Files:**
- Create: `tools/eval/run_heldout_v2.py`
- Create: `reports/calibrated-evidence-policy-v2/final-report.md`
- Test: `tests/test_calibrated_evidence_heldout_gate_v2.py`

- [ ] Chỉ mở heldout khi calibration freeze và independent alignment hợp lệ.
- [ ] Chạy 48 heldout một lần; không xem labels trong implementation loop.
- [ ] Báo pass/fail/incomplete theo đúng denominator; không đổi threshold.
- [ ] Kết luận một trong ba trạng thái: `promote`, `shadow_only`, `blocked`.

### Task 7: Final verification and handoff

- [ ] Chạy focused suite và full regression.
- [ ] Chạy `graphify update .`.
- [ ] Review diff, secret scan, manifest/hash audit.
- [ ] Commit một lần duy nhất sau khi tất cả gate xanh.
- [ ] Không deploy serving từ plan này.

## Stop Conditions

- Provider không trả usage thật → dừng trước calibration.
- Budget proof không pin được worker/config → dừng dispatch.
- Alignment độc lập thiếu hoặc labels chỉ AI-adjudicated → report `shadow_only`, không gọi đó là formal proof.
- Bất kỳ attempt nào vượt cap 500 → dừng campaign, không tự tăng cap.
