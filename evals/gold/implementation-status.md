# Gold Question v2 implementation status

Ngày cập nhật: 2026-06-24.

## Đã hoàn thành kỹ thuật

- [x] Audit 43 legacy entries; tách 40 retrieval-eligible và 3 refusal.
- [x] Snapshot/hash legacy fixtures trong manifest.
- [x] Schema v2 và taxonomy mục tiêu 120 intent.
- [x] Workflow fail-closed và separation of duties.
- [x] Đặc tả A0-A6 và structured output contracts.
- [x] Migration 43 case thành draft v2.
- [x] Schema/chunk integrity validator.
- [x] Duplicate/split leakage checks.
- [x] Review-log evidence/separation checks.
- [x] Deterministic answer/citation/refusal evaluator.
- [x] Coverage report và pilot manifest 20 case.
- [x] Pilot review workbook có evidence precheck.
- [x] Backlog/intake template cho đúng 77 intent còn thiếu.
- [x] Quota backlog: 27 Dev, 20 Validation, 30 Sealed Test.
- [x] Quota reasoning backlog: 26 single-hop, 17 multi-hop, 12 temporal, 12 refusal, 10 adversarial.
- [x] Sealed Test policy và split placeholder.
- [x] Unit/integration tests cho Gold v2.
- [x] A3 sub-agent review 20 pilot: 13 pass, 7 changes requested.
- [x] A4 sub-agent review 20 pilot: 9 pass, 11 changes requested.
- [x] Hợp nhất review log và nâng 8 case qua cả hai gate lên `source_verified`.
- [x] Sửa và rereview pilot: 20/20 qua A3 + A4.
- [x] Bổ sung đủ 77 intent mới theo quota.
- [x] Validation đủ 20 intent.
- [x] Sealed Test đủ 30 intent và có Custodian/hash.
- [x] Review chéo, sửa lỗi và rereview toàn bộ 120 intent.
- [x] 120/120 case đạt trạng thái `source_verified`.
- [x] Retrieval benchmark trên 105 case answerable/có nguồn.
- [x] Phase 4 benchmark có E5 trên Gold v2.
- [x] Decision gate so với baseline tốt nhất thật sự.

## Chưa thể coi là Gold v2 hoàn thành

- [x] 20 pilot case được chuẩn hóa theo câu hỏi người dùng và review lại.
- [x] Devil's Advocate review cho pilot.
- [x] Source Verification độc lập cho pilot.
- [ ] Human Approval cho pilot.
- [x] Bổ sung 77 intent còn thiếu ở mức source-verified candidate.
- [x] Validation đủ 20 intent.
- [x] Sealed Test đủ 30 intent do Custodian quản lý.
- [ ] Human Approval cho toàn bộ 120 intent.
- [ ] Benchmark answer/citation/refusal bằng response thật của hệ thống.
- [x] Final decision report cho retriever: giữ/chọn `bm25_baseline`, không promote Phase 4.

Các mục chưa hoàn thành cần dữ liệu câu hỏi thực tế, output hệ thống và người duyệt chịu trách nhiệm pháp lý. Tooling không tự đánh dấu chúng là pass.

## Verification gần nhất

- Gold v2 validator: 120 source-verified, 0 issue.
- Coverage: 70 Dev / 20 Validation / 30 Test; đủ toàn bộ reasoning quota.
- Retrieval benchmark: 105 case.
- Human approval blocker report: 120 case chờ reviewer, đúng fail-closed.
- Full repository tests: 82 passed.
- `git diff --check`: pass.
