# Bounded Demo Quality Execution Runbook

> **For agentic workers:** REQUIRED SUB-SKILL: Use `superpowers:executing-plans` or `superpowers:subagent-driven-development`. Execute tasks in order. Do not stop at a partial pass.

**Goal:** đưa demo source-relative của 20 PDF qua toàn bộ gate P0–P6, sửa từng nhánh lỗi bằng regression test, và chỉ kết thúc khi có release manifest hoặc ghi `STOP_NOT_MET` kèm bằng chứng.

**Scope:** 20 PDF đã khóa, 5 profile P1, 4 relation/temporal case, claim-level retrieval, citation/PDF, security, load và release. Không mở rộng corpus, không đổi Gold để tăng điểm, không tuyên bố current-law/production khi chưa có closure certificate.

**Canonical plan:** `docs/plans/bounded-demo-quality-improvement-plan-20261015.md`

## Global execution rules

1. Trước mỗi checkpoint đọc `git status`, commit đang chạy, deployment id, corpus hash; ghi vào artifact của checkpoint.
2. Mỗi vòng chạy phải tạo thư mục timestamp mới dưới `reports/current-law-v1/`; không ghi đè artifact cũ.
3. Lỗi test thường không được dừng: chẩn đoán → viết regression test → sửa tối thiểu → chạy lại.
4. Mỗi lỗi provider được retry tối đa 2 lần, cách nhau 5 giây. Sau 2 lần ghi `STOP_NOT_MET_PROVIDER` nếu không phân biệt được lỗi ứng dụng và provider.
5. Mỗi lỗi deployment được kiểm tra health, process, log và rollback một lần. Nếu sandbox/secret không có, ghi `STOP_NOT_MET_DEPLOY_TARGET_MISSING`.
6. Không sửa Gold, expected answer, corpus hash hoặc tắt gate để làm tăng điểm.
7. Sau mỗi thay đổi code: chạy focused tests; sau mỗi deploy: health 200, smoke case, rồi mới chạy gate kế tiếp.
8. Chỉ được kết thúc khi `DONE_ALL_GATES` hoặc một điều kiện `STOP_NOT_MET_*` trong mục cuối được ghi rõ.

## State machine

```text
P0 -> P1 -> P2 -> P3 -> P4 -> P5 -> P6 -> RELEASE
 |    |     |     |     |     |
 fail repair_and_retry (tối đa 3 vòng mỗi blocker)
```

Nếu một gate fail, chỉ chạy nhánh sửa của gate đó; không nhảy sang Gold60 full hoặc release.

## Task 0 — tạo execution ledger

**Files:**
- Create: `reports/current-law-v1/execution-ledger-<timestamp>.json`
- Read: `docs/plans/bounded-demo-quality-improvement-plan-20261015.md`

- [ ] Ghi `git_sha`, `corpus_sha256`, `gold_sha256`, `deployment`, `sandbox_id`, `health_url`.
- [ ] Ghi danh sách gate và trạng thái ban đầu.
- [ ] PASS khi JSON hợp lệ và có đủ 6 trường định danh; nếu thiếu deployment ghi `STOP_NOT_MET_DEPLOY_TARGET_MISSING`.

## Task 1 — P0 reproducibility

**Commands:**

```powershell
pytest -q tests/test_bounded_demo* tests/test_*manifest* tests/test_*corpus*
python tools/eval/verify_bounded_baseline.py --report-dir reports/current-law-v1/g0
```

- [ ] PASS khi 20 PDF, 20 doc_id, 5612 chunks và hash `f32e3c3adb2ae04fbc9654bfcc18ca7d952cde4a0054d99b00e4ab34aed63a9e` khớp.
- [ ] Nếu lệch: xác định file gây lệch, khôi phục fixture/corpus; không sửa Gold.
- [ ] Artifact: `g0/baseline-manifest.json` với `PASS_G0_ARTIFACT_REPRODUCIBILITY`.

## Task 2 — P1 profile repair

**Target cases:** alcohol high, alcohol refusal, expired GPLX, speed 10–20, rental driver license.

### 2A. Diagnose

```powershell
rg -n "leaf_source_verdict|resolve_leaf_policy|single_leaf_provenance_failed|scope_firewall" traffic_rag tests
pytest -q tests/test_legal_evidence_profiles.py tests/test_traffic_rag_runtime.py -x
```

- [ ] Với mỗi fail lưu `query`, parsed slots, profile id, pinned chunk ids, evidence pack, refusal subclass.
- [ ] Nếu speed có range trong query nhưng trace `speed_excess_present=false`, sửa trace/slot propagation trước khi sửa policy.
- [ ] Nếu chunk pin đúng nhưng `leaf_source_verdict=clarification_required`, sửa leaf provenance contract; không nới guard chung.
- [ ] Nếu expired GPLX provider timeout, kiểm tra timeout, retry và provider diagnostics; không đổi expected answer.

### 2B. Implement and regression

- [ ] Mỗi sửa phải có test cho dấu/không dấu, tiếng lóng, biên 10/20, thiếu dữ kiện và query ngoài profile.
- [ ] Chạy focused tests; commit với prefix `fix: p1`.
- [ ] Deploy module tương thích release; không upload đè `traffic_rag/runtime/__init__.py` nếu thiếu module remote-only.

### 2C. P1 gate

```powershell
python tools/eval/run_p1_profiles.py --live --out reports/current-law-v1/p1-<timestamp>
```

- [ ] PASS: 5/5 profile completed hoặc đúng refusal có evidence; unsupported claim không tăng; false refusal giảm ≥50%.
- [ ] Nếu FAIL: quay lại 2A; tối đa 3 vòng. Sau vòng 3 tạo `p1-stop-not-met.json` với nguyên nhân và bằng chứng.

## Task 3 — P2 relation/temporal

```powershell
python tools/eval/run_relation_temporal_gate.py --live --out reports/current-law-v1/p2-<timestamp>
```

- [ ] PASS 4/4 transport+citation, unknown symbol ngoài relation fail-closed, source/target relation tách đúng.
- [ ] Nếu fail: thêm regression test cho thay thế/bãi bỏ/sửa đổi/bổ sung và chạy lại; không chạy P3.

## Task 4 — P3 claim-level retrieval

**Required trace per claim:** `claim_id`, `candidate_ids`, `admitted`, `rejection_reason`, `citation_ids`.

```powershell
pytest -q tests/test_claim* tests/test_*retriev* tests/test_*evidence*
python tools/eval/run_claim_level_gate.py --out reports/current-law-v1/p3-<timestamp>
```

- [ ] Mỗi claim lấy pool 50, chấm keyword/phrase/article/subject/numeric/polarity/reranker.
- [ ] PASS nhóm multi-intent: citation recall ≥90%, không citation ngoài evidence pack, không claim thiếu evidence.
- [ ] Nếu retrieval đúng nhưng allocation sai: sửa claim splitter/allocator; nếu citation sai: chuyển Task 5, không đổi reranker model.

## Task 5 — P4 answer/citation/PDF

```powershell
python tools/eval/score_bounded_gold60_live.py --results <gold-results.jsonl> --out reports/current-law-v1/p4-<timestamp>
python tools/eval/run_pdf_citation_audit.py --out reports/current-law-v1/p4-<timestamp>/pdf-audit.json
```

- [ ] PASS required fact recall ≥85%, citation recall ≥85%, precision ≥90%, unsupported claim = 0, PDF mapping 20/20.
- [ ] Citation thiếu: sửa closure/identity/page mapping; không sửa Gold.
- [ ] Câu thiếu dữ kiện: trả lời phần chung có evidence + một follow-up ngắn; không từ chối toàn bộ nếu có thể trả lời một phần.

## Task 6 — P5 branch benchmark

Chạy tuần tự, mỗi nhánh một thư mục timestamp:

```text
8 profile -> 4 relation/temporal -> 10 multi-intent -> 10 missing/follow-up -> Gold60 full
```

- [ ] Mỗi artifact có input hash, code sha, metrics, fail list, diff so với baseline.
- [ ] Chỉ chạy Gold60 full khi P1–P4 PASS.
- [ ] PASS Gold60 theo gate trong canonical plan; nếu fail, dùng nhánh tương ứng, không reset về baseline.

## Task 7 — P6 load and release

```powershell
python tools/eval/run_load_benchmark.py --users 1,5,10 --out reports/current-law-v1/p6-<timestamp>
python tools/eval/collect_runtime_resources.py --out reports/current-law-v1/p6-<timestamp>/resources.json
```

- [ ] Ghi accepted, controlled 429, terminal failure, P50/P95, CPU/RAM/process count, input/output tokens.
- [ ] 10 user: không request treo/lỗi ngoài kiểm soát; P95 ≤30s (mục tiêu ≤15s).
- [ ] Tạo `release-manifest.json` gồm commit, corpus hash, runtime config hash, Gold hash, PDF audit, security, load, rollback target.

## Task 8 — final verification and stop rules

- [ ] Chạy security suite, full focused tests, health, smoke, citation audit từ đúng deployment.
- [ ] Chạy `git diff --check`, `git status`, commit có chọn lọc.
- [ ] Chỉ ghi `DONE_ALL_GATES` khi P0–P6 PASS và manifest trỏ đúng runtime live.
- [ ] Chỉ ghi `STOP_NOT_MET_*` cho: thiếu sandbox/secret, provider hết quota/403 sau retry, lỗi bảo mật nghiêm trọng, hoặc plan contradiction. Mọi test failure thường phải quay lại nhánh sửa tương ứng.

## Required final report

`reports/current-law-v1/final-execution-report-<timestamp>.md` phải có: checkpoint, command, artifact, metric, gate, commit, deployment, blockers và next locked action. Không dùng “done” nếu thiếu artifact hoặc gate.
