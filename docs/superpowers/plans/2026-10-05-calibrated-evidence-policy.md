# Calibrated Evidence Policy Implementation Plan

> Final execution notice, 2026-10-05: component implementation/review completed through Task7A; final regression 2085 passed. The campaign stopped at integration preflight with zero provider calls. Task6B/7B live-model trial was not run; efficacy and independent acceptance are not established. The original checklist/status below is the historical approved plan. See `../../06-campaigns/calibrated-evidence-policy-pilot-2026-10-05.md` and `2026-10-05-calibrated-evidence-integration-v2.md` for the recorded stop and next design.

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Thử nghiệm offline/shadow xem raw-query omission audit, evidence-role bindings và selective partial policy có tăng câu trả lời hữu ích mà không duyệt sai.

**Architecture:** Tái sử dụng proposition/completeness contracts hiện có; thêm audit độc lập của raw query và pack phân biệt governing/target provisions. Một coordinator có ledger budget bền vững chạy sáu stage, dùng chung kết quả giữa A0–A3, rồi chấm final assembled output riêng. Mọi proposal shadow-only, không tích hợp serving ở plan này.

**Tech Stack:** Python 3.12, pytest, JSON/SHA256, SQLite cho attempt ledger mới riêng campaign; Antigravity qua existing Daytona shadow worker. Không thêm framework/model lớn hoặc đổi FE.

**Spec:** `docs/superpowers/specs/2026-10-05-calibrated-evidence-policy-design.md` — đọc toàn bộ trước execution.

## Global Constraints

- Calibration 24 cases: 8 supported, 8 contradicted, 8 insufficient; heldout 48: 16 mỗi loại. Tổng 72, không đổi mẫu số sau freeze.
- Sáu stage/case: query obligations, independent raw-query intents, draft partition, support review, intent coverage review, assembled-output support/coverage review. 432 attempts dự toán, tối đa 500 tổng; reserve 68 không phải một vòng rerun đầy đủ.
- Max 16 intents, 32 segments, 20 source chunks, 100k source characters. Max 4 added parent/relation chunks, 1 hop; không evict nguồn gốc.
- Security/source identity/verified contradiction không bị semantic vote bypass. Structural pass ≠ semantic entailment ≠ current validity.
- Provider/schema failures ở mẫu số. Không best-of, không dùng AI Studio, không xoay account né rate limit. Transport retry tối đa 1 và tính budget; mặc định 0.
- Holdout không đưa cho implementer/prompt/few-shot; split document/family/template groups, overlap phải được báo. Silver và source-adjudicated labels chấm riêng.
- Citation semantic score khác historical exact-ID score; partial không được cộng thành full answer. Giữ nguyên gate 69/90 như lịch sử, không hạ threshold cũ.
- Không sửa serving runtime, corpus/reranker/FE, không deploy/restart, không blanket commit hoặc cleanup unrelated files.
- Làm trong worktree/workspace cô lập. Local tree nhiều untracked research dependencies: inventory + SHA allowlist trước copy, không suy ra fresh worktree có đủ code này.
- Hiện `.git/index.lock` tồn tại; kiểm tra process/lock read-only, không tự xóa khóa hoặc commit giả. Nếu commit blocked, lưu patch/artifact/hash và ghi rõ.

## Review Focus

1. Assistant turn “bạn đi xe máy” không được trở thành user fact; correction mới của user phải được giữ — Task 2.
2. Quote đúng nhưng nằm ở văn bản khác hoặc referenced target khác governing article không được chấp nhận là identity proof — Task 3.
3. Mixed sentence supported + contradicted không được giữ kết luận bằng cách bỏ exception/antecedent — Task 5.
4. Restart/crash sau reserve và trước nhận provider response không được gọi lặp miễn phí hoặc vượt cap — Task 6.
5. Silver labels, duplicate family/template và chưa chạy hết heldout không được report là independent acceptance — Tasks 1, 7.

## File responsibilities

| File | Trách nhiệm |
| --- | --- |
| `tools/eval/calibrated_evidence_protocol.py` (new) | Dataset/label/split/manifest schema, baseline input isolation, campaign constants |
| `traffic_rag/runtime/query_intent_audit.py` (new) | Query-only independent intents, provenance, omission discrepancy records |
| `traffic_rag/runtime/evidence_role_pack.py` (new) | Source identity/role/relation provenance và bounded augmentation |
| `tools/eval/calibrated_assessments.py` (new) | Reuse prompt/validators, conservative status normalization, dependency review schema |
| `traffic_rag/runtime/claim_group_policy.py` (new) | Closure, selective extractive renderer và shadow decision, không model calls |
| `tools/eval/calibrated_evidence_trial.py` (new) | Stage coordinator, durable budget/caches, export/import jobs |
| `tools/eval/calibrated_evidence_report.py` (new) | Matched A0–A3 metrics, provenance, raw failures, gate verdict |
| `tests/test_calibrated_evidence_*.py`, `tests/test_query_intent_audit.py`, `tests/test_evidence_role_pack.py`, `tests/test_claim_group_policy.py` (new) | Tests thuộc task tương ứng; không sửa kỳ vọng legacy để làm xanh |
| `reports/calibrated-evidence-policy-v1/` (new artifacts) | Protocol/calibration inputs/jobs/raw results/report, heldout private-to-executor directory |

Runtime package tên như trên chỉ để import/test; không export module mới từ `traffic_rag/runtime/__init__.py` và không sửa production routing. Existing `proposition_review.py`, `answer_completeness.py`, `requirement_ledger.py` được consume, không rewrite trong pilot.

Type convention: `JsonObject = dict[str, object]`; public records JSON serializable, unknown fields rejected. Mọi result có `version`, `shadow_only=True`, `may_override_guard=False`, source/query/draft hashes khi liên quan. Module-specific wrappers dùng `CoverageContractError` hiện có cho input invalid; không đưa exception/provider text nguyên văn vào public report.

PowerShell test command ở dưới dùng interpreter cố định đã dùng cho full suite: `C:/Users/phamt/AppData/Local/Programs/Python/Python312/python.exe`. Khi bắt đầu execution, đặt `$pilotPython = 'C:/Users/phamt/AppData/Local/Programs/Python/Python312/python.exe'`; các command `& $pilotPython` chạy từ isolated project root. Không dùng interpreter file bị thay đổi trong graph manifest làm runtime trust anchor. Nếu executable không còn, resolve executable/version read-only và ghi vào campaign manifest trước chạy.

---

### Task 1: Protocol, provenance và bộ dữ liệu có nhãn

**Files:** Create `tools/eval/calibrated_evidence_protocol.py`, `tests/test_calibrated_evidence_protocol.py`; artifacts `reports/calibrated-evidence-policy-v1/protocol.json`, `calibration.json`, sealed `heldout/cases.json`, `heldout/labels.json`, `manifest.json`.

**Interfaces:**
- `validate_case(case: JsonObject) -> JsonObject`: requires id/split/family/template_group/raw_question/context/draft/actual_citations/original_sources; validates bounds, source/turn IDs. Không chứa labels trong model input.
- `validate_label(label: JsonObject, case: JsonObject) -> JsonObject`: assertion spans + expected status + exact source spans, requested intents/coverage, allowed limited outcome, provenance reviewer/adjudication kind; mixed-case stratum theo spec.
- `freeze_protocol(calibration: list[JsonObject], heldout: list[JsonObject], labels: list[JsonObject], corpus_sha256: str) -> JsonObject`: checks 24/48, quotas, family/template split, label IDs, leakage/overlap, hashes; `eligible_for_independent_pilot=False` khi silver/overlap.

- [ ] **1. Viết tests fail:** `test_freeze_requires_24_and_48_and_three_balanced_strata` asserts expected24/48 and8/16; `test_overlap_and_silver_never_independent` asserts false eligibility; `test_model_input_excludes_labels_and_gold_fields`; `test_mixed_case_uses_assertion_labels_not_whole_answer_vote`.
- [ ] **2. Chạy fail:** `& 'C:/Users/phamt/AppData/Local/Programs/Python/Python312/python.exe' -m pytest tests/test_calibrated_evidence_protocol.py -q`; expected import/function failure trước implementation.
- [ ] **3. Implement interfaces/constants:** derive stratum contradicted > insufficient > all-supported; keep exact source-span offsets/hash and raw intent labels. Corpus component pin mặc định là existing candidate5613 SHA `0b76514fd2987e6d5b085e8c1a6a3e025efd448e6b46295f6c9cc83069cf9f21`, không gắn nhãn live corpus.
- [ ] **4. Tạo/review fixtures offline:** existing90/60/48 dùng development only; không gọi provider generation. Source curator và reviewer độc lập soạn72 cases, audit disputed+30 stratified sample; giữ silver phần chưa adjudicate. Worker implementer chỉ nhận calibration và synthetic neutral test fixtures; heldout giữ ngoài task context.
- [ ] **5. Chạy pass + validate artifacts:** pytest như bước2 phải PASS. Freeze phải báo actual counts, overlap, silver/adjudicated và thiếu nhãn; không “đủ 48 adjudicated” nếu chưa có. Label thiếu là research blocker không phải lý do model tự đóng dấu.
- [ ] **6. Commit đúng files nếu git không bị lock:** `git add -- tools/eval/calibrated_evidence_protocol.py tests/test_calibrated_evidence_protocol.py`; commit message `test: freeze calibrated evidence pilot protocol`. Không stage raw sealed labels vào code branch implementer; artifact hashes ghi campaign ledger.

### Task 2: Independent raw-query intent audit

**Files:** Create `traffic_rag/runtime/query_intent_audit.py`, `tests/test_query_intent_audit.py`.

**Interfaces:**
- `intent_prompt(question: str, turns: list[JsonObject]) -> str`: chỉ raw query/context provenance, không draft/ledger/Gold/source conclusions.
- `validate_intents(payload: JsonObject, question: str, turns: list[JsonObject]) -> JsonObject`: 1..16 independent intents; actor/action/class/purpose/target/unknown interpretations, exact origin span, user facts vs assistant_reference.
- `compare_intents(primary: JsonObject, independent: JsonObject) -> JsonObject`: exact-origin anchors và proposed intent correspondence; unequal decomposition unresolved, không xác nhận semantic equivalence bằng overlap. Output discrepancy IDs + `extraction_completeness_verified=False`.

- [ ] **1. Tests fail:** `test_prompt_does_not_receive_draft_or_primary_ledger`; `test_assistant_reference_is_not_user_fact`; `test_latest_user_correction_preserves_unknowns`; `test_missing_second_vehicle_stays_disputed`; `test_injection_and_17_intents_fail_closed`. Assertions omission conflict remains true, may_override_guard false; no class defaults.
- [ ] **2. Run fail:** `& $pilotPython -m pytest tests/test_query_intent_audit.py -q`, expected missing module/function.
- [ ] **3. Implement** interfaces, reuse `answer_completeness.query_inputs` for legacy user-context projection nhưng không mất role provenance; assistant references schema riêng. Mismatch chưa chứng minh equiv giữ disputed, không dùng majority xóa intent.
- [ ] **4. Run pass:** Task2 tests + `tests/test_answer_completeness.py` phải PASS, existing semantics unchanged.
- [ ] **5. Commit:** chỉ module/test Task2, message `feat: add shadow raw-query intent audit`.

### Task 3: Evidence role pack với bounded scope relations

**Files:** Create `traffic_rag/runtime/evidence_role_pack.py`, `tests/test_evidence_role_pack.py`.

**Interfaces:**
- `build_role_pack(original: list[JsonObject], additions: list[JsonObject], relations: list[JsonObject], corpus_sha256: str) -> JsonObject`: exact identity/body/heading hash, governing locator khác target locator; accepted/rejected additions + structural status.
- `validate_relation(relation: JsonObject, sources_by_id: JsonObject) -> JsonObject`: requires kind/direction/governing_source/target/operative bindings; partial unresolved targets retain unknown, candidate relations advisory.

- [ ] **1. Tests fail:** `test_governing_38_target_2_do_not_have_to_equal`; `test_cross_document_quote_does_not_prove_identity`; `test_reverse_repeal_edge_is_unknown_or_invalid`; `test_20_original_chunks_are_not_evicted`; `test_more_than_four_additions_or_one_hop_rejected`; `test_title_or_symbol_alone_cannot_create_scope`.
- [ ] **2. Run fail:** `& $pilotPython -m pytest tests/test_evidence_role_pack.py -q`.
- [ ] **3. Implement** pack/binding contracts; reuse valid document scope bridge only within its existing grammar. Curated relation bindings supply pilot pack, không thêm provider relation-extraction stage ngoài432budget. Code exact quote/hash hợp lệ chỉ structural provenance; relation meaning remains adjudicated/advisory as appropriate.
- [ ] **4. Run pass:** Task3 + `tests/test_document_scope_bridge.py` + `tests/test_pinned_document_aliases.py`; output original IDs unchanged, unknowns explicit.
- [ ] **5. Commit:** module/test Task3, message `feat: preserve scoped evidence relation roles`.

### Task 4: Assessment adapters, không dựng lại judge

**Files:** Create `tools/eval/calibrated_assessments.py`, `tests/test_calibrated_evidence_assessments.py`.

**Interfaces:**
- `make_stage_input(stage: str, case: JsonObject, prior: JsonObject, role_pack: JsonObject) -> JsonObject`: six named stages `obligations`, `independent_intents`, `partition`, `support`, `coverage`, `assembled_review`. Reuse existing prompt/validators where schema unchanged.
- `validate_stage_result(stage: str, payload: JsonObject, inputs: JsonObject) -> JsonObject`: hashes/schema/bindings; normalize legacy unsupported/unmapped to `insufficient` without claiming synonym of false; contradictory remains separate.
- `validate_dependencies(payload: JsonObject, partition: JsonObject, sources: JsonObject) -> JsonObject`: explicit dependency IDs, source condition/exception/actor/antecedent scope; schema validation ≠ semantic closure proof.

- [ ] **1. Tests fail:** `test_semantic_positive_never_sets_formal_proof`; `test_partition_exactness_not_entailment`; `test_missing_obligation_not_complete`; `test_support_stage_must_review_full_draft`; `test_no_gold_or_prior_judge_reason_in_prompts`; `test_dependency_omission_remains_unknown`.
- [ ] **2. Run fail:** `& $pilotPython -m pytest tests/test_calibrated_evidence_assessments.py -q`.
- [ ] **3. Implement** adapters. Support response wrapper includes existing proposition check and dependency assessment in same call; preserve original validator return unchanged. Coverage wrapper reviews raw question plus discrepancy records, not only listed ledger. Final wrapper reviews whole assembled output, exact citations and original query. No adapter may infer truth from metadata equality.
- [ ] **4. Run pass:** Task4 + existing `tests/test_proposition_review.py`, `tests/test_answer_completeness.py`, `tests/test_requirement_ledger.py`.
- [ ] **5. Commit:** new tool/test only, message `feat: adapt calibrated shadow assessment contracts`.

### Task 5: Selective extractive policy + closure

**Files:** Create `traffic_rag/runtime/claim_group_policy.py`, `tests/test_claim_group_policy.py`.

**Interfaces:**
- `select_groups(partition: JsonObject, assessments: JsonObject, dependencies: JsonObject, structural: JsonObject) -> JsonObject`: closed, same-scope, whole-span groups; hard fail/unknown blocks dependent legal groups.
- `render_shadow(groups: JsonObject, draft: str, coverage: JsonObject) -> JsonObject`: exact selected spans, citation list, gap/assumption records, disposition, `end_session=False`, `requires_final_review=True`, `promoted=False`.
- `finalize_shadow(proposal: JsonObject, final_review: JsonObject) -> JsonObject`: only recorded proposal, never serving; final review failure/unknown downgrades to unresolved/technical error, not certified partial.

- [ ] **1. Tests fail:** `test_dropped_exception_removes_dependent_conclusion`; `test_unknown_antecedent_never_renders_this_case_claim`; `test_cycle_unknown_or_cross_scope_group_rejected`; `test_mixed_negative_segment_cannot_be_chopped_to_positive`; `test_assembled_output_requires_full_review_even_if_no_new_words`; `test_general_answer_does_not_persist_assumption`; `test_refusal_keeps_end_session_false`.
- [ ] **2. Run fail:** `& $pilotPython -m pytest tests/test_claim_group_policy.py -q`.
- [ ] **3. Implement** whole-span selection with prerequisite closure and extractive renderer. New connectors/disclaimers must be nonlegal fixed templates; legal new prose unsupported. Closure graph validity itself remains structural, final full review is required for semantic proposal. No conversation store mutations; context continuity integration remains excluded/live unchanged.
- [ ] **4. Run pass:** Task5 + new Task2–4 tests; assert original source scope/necessary conditions and citations retained.
- [ ] **5. Commit:** module/test Task5, message `feat: propose dependency-safe partial shadow responses`.

### Task 6: Durable coordinator, budgets và provider dispatch

**Files:** Create `tools/eval/calibrated_evidence_trial.py`, `tests/test_calibrated_evidence_trial.py`; reuse `tools/eval/run_shadow_jobs_daytona.py` without changing live bootstrap.

**Interfaces:**
- `AttemptLedger(db_path: Path, cap: int=500)` with `reserve(job_id: str, input_hash: str, phase: str) -> JsonObject`, `record(job_id: str, outcome: JsonObject) -> None`, `summary() -> JsonObject`. SQLite transaction+unique IDs, durable local campaign DB separate from session/IP limiter DB.
- `prepare_stage(root: Path, stage: str, split: str) -> JsonObject`: validates freeze, dependencies/unknown stage inputs, no Gold in jobs; reserves attempted slots before export. Conservative reservations lost after crash count in cap until explicit audited not-dispatched resolution, never automatically reclaimed.
- `ingest_stage(root: Path, stage: str, results: list[JsonObject]) -> JsonObject`: exact IDs/hash/version checks, failures retained, no duplicate rewrite.
- CLI `python -m tools.eval.calibrated_evidence_trial prepare|ingest|status --root ... --split calibration|heldout --stage ...`; prepare takes frozen protocol/inputs, ingest takes `--results` path. No implicit provider call in prepare/report.

- [ ] **1. Tests fail:** `test_500_reserved_attempts_refuse_501`; `test_resume_keeps_crash_reservation`; `test_changed_prompt_hash_cannot_reuse_cache`; `test_duplicate_ingest_preserves_first_result`; `test_gold_fields_never_export`; `test_timeout_counts_without_raw_secret_error`; `test_no_provider_dispatch_without_frozen_manifest`.
- [ ] **2. Run fail:** `& $pilotPython -m pytest tests/test_calibrated_evidence_trial.py -q`.
- [ ] **3. Implement** local state, stage scheduling and sanitized jobs/results. Upstream failure creates explicit dependent-stage not-run reason instead of truncating or synthetic success. Missing external measurement marked unavailable, not invented USD/CPU/RAM.
- [ ] **4. Zero-call fake-worker verification:** full72 fake cases yield exactly432 unique reservations, all stage/output hashes checked; duplicate resume adds0; unknown/failure cases retained. This proves orchestration, not legal quality.
- [ ] **5. Calibration dispatch only after task gates:** use existing Daytona transport with campaign-specific run names and Antigravity only. Check current sandbox/provider read-only before use, never deploy/restart. Prepare/ingest each stage; model version/output-token cap/timeouts/actual usage in manifest. Use yielded exec + polling ≤60s, user updates; transport tool call may run asynchronously but not block >60s controller wait.
- [ ] **6. Heldout opening gate:** freeze code/prompt/calibration after at most2 bounded development changes within68reserve; independent execution coordinator receives sealed inputs, implementers do not. Stop before dispatch if unadjudicated labels, overlap or budget make independence/eligibility false; silver-only run requires clearly named research mode and cannot promote.
- [ ] **7. Commit:** tool/test only, message `feat: bound and resume calibrated evidence shadow jobs`. Raw provider results public only after secret/private-input audit.

### Task 7: Matched reporting và stop verdict

**Files:** Create `tools/eval/calibrated_evidence_report.py`, `tests/test_calibrated_evidence_report.py`; artifacts `report.json`, `FINAL_REPORT.md`, `usage.json`, `STATUS.md` under campaign root.

**Interfaces:**
- `score_assertions(rendered: JsonObject, label: JsonObject) -> JsonObject`: explicit rendered assertion IDs/spans; unsupported false-accept never hidden inside partial disposition. Changed/assembled span IDs map to original spans; unknown mapping is unresolved not correct.
- `report_campaign(root: Path) -> JsonObject`: matchedA0original/A1augmented legacy/A2semantic proposal/A3selectivefinal; same draft/inputs, code versions/failure counts; silver/adjudicated splits, confusion, uncertainty and CIs, intent coverage by independent labeled intents.
- CLI `python -m tools.eval.calibrated_evidence_report --root reports/calibrated-evidence-policy-v1`; no provider/deploy action.

- [ ] **1. Tests fail:** `test_partial_false_assertion_counts_wrong_accept`; `test_missing_holdout_rows_fail_acceptance`; `test_silver_cannot_pass_adjudicated_gate`; `test_15_of_16_positive_gate_and_16_of_16_unknown_handling`; `test_0_of_16_not_population_2_percent_certificate`; `test_semantic_and_exact_id_citation_metrics_separate`; `test_all_four_arms_use_matching_input_hashes`; `test_lost_intent_changes_coverage_despite_complete_generated_ledger`.
- [ ] **2. Run fail:** `& $pilotPython -m pytest tests/test_calibrated_evidence_report.py -q`.
- [ ] **3. Implement** denominator-safe scorer/report; wrong-accept0, positive≥15/16, insufficient16/16, intent target≥95%, useful-supported output gain without new wrong accepts. Labels unable to align get unresolved, not nearest-string automatic correctness. Condition/domain/current-validity limitations explicit. Confidence intervals methodology named; no claim prevalence from artificial balanced strata.
- [ ] **4. Run pass + adversarial fake results:** fabricated judge100% positives must fail negative/unknown labels; baseline-only/canary-gain report cannot pass heldout. Same-model repeated votes not “independent reviewers”.
- [ ] **5. Report real trial:** original failures and repaired outputs separate, actual432/reserve used/missing stage counts and new gains. If stop-rule fires, record failed/limited research result, serving unchanged; do not “fix thresholds”. Oracle source report cannot claim Recall/MRR/nDCG or live acceptance.
- [ ] **6. Commit:** tool/test, message `feat: report paired calibrated evidence outcomes`; report copy remains provenance artifact, not hidden training data for implementer.

### Task 8: Regression, review và public research snapshot

**Files:** New `docs/06-campaigns/calibrated-evidence-policy-pilot-2026-10-05.md`; new clean target `C:/PROJECT/GP-thesis-release-clean-v1/research/calibrated-evidence-policy-2026-10-05-v1/README.md`, `COPY_MANIFEST.json` and explicit public allowlist copies.

**Interfaces:** consumes Task7 reports/source pins; produces frozen component-research handoff, not accepted deployment package.

- [ ] **1. Run full regressions:** new test modules + `& $pilotPython -m pytest tests -q` using established project test configuration; record actual counts/exit code. Do not reuse previous3786pass as this branch result. FE no changes: run its current test/lint/build only if package included in final quality handoff, otherwise label not rerun.
- [ ] **2. Whole-branch independent review:** reviewer verifies code, prompts, quota and raw report, no automatic approval of legal truth. Check all five Review Focus items. Fix genuine issues on calibration; opened holdout cannot remain unseen after fixes from its outcomes.
- [ ] **3. Update graph:** read graphify update runbook then `graphify update .` AST-only on correct workspace, no API extraction. Index dirtiness normal; preserve unrelated changes.
- [ ] **4. Write thesis report:** choices/research references, failed earlier narrow approach, component gains/limits and what would be needed for staging. Parent acceptance and full live/security/load remain unfulfilled here.
- [ ] **5. Copy public allowlist:** fresh research folder; no .env/.pem/provider config/sealed labels/private history/live runtime tree. Existing target collision requires matching SHA or new version, no overwrite. Verify source/destinationSHA of every copy; README says component research, not standalone runnable accepted release.
- [ ] **6. Commit scoped code/docs only if lock resolved safely:** preserve all user dirty files and staged work; if lock persists record commit-blocked, no delete or force operations. No deploy/rollback/restart in this plan.
- [ ] **7. Final handoff:** one verdict: effective safe component result → request staging plan; ineffective → stop research with root cause/new alternative. Every started job settled or explicitly cancelled; no hidden provider process left running.

## Dependencies / delegation

Task1 precedes provider work. Tasks2 and3 can be independent workers after shared schema freeze; Task4 consumes both; Task5 consumes4; Task6 uses1–5; Task7 uses1/5/6; Task8 main integration. Source/label curator and blind reviewer must not implement the tuned verifier using heldout labels. Main handles integration, budget, actual dispatch and user conclusions.

Preserve user's earlier chosen method: subagent-driven with narrow workers/review, Gemini through Antigravity where useful; Codex orchestration. Do not spend provider quota drafting this plan or spawn implementation agents before plan review. Do not repeat approval between every task once execution is approved; continue until scoped pilot done, budget/quality stop-rule or genuine blocker.

## Main self-review (plan author, completed before handoff)

- [x] Spec coverage mapped: intent2, scope3, support4, partial5, budget6, labels1, metrics7, researchhandoff8. Live/staging intentionally excluded, not promised as done.
- [x] Interfaces consistent: wrappers keep original modules unchanged, dependency records passed4→5, final review6→5→7, labels1→7 not modeljobs.
- [x] Budget includes six stages, including assembled output; no unbudgeted relation/generation calls, no free retry/rerun.
- [x] Review Focus pins concrete tests in owning tasks; failure and unknown have measurable outputs.
- [x] Plan is shorter than spec and does not prescribe function bodies. All tasks have failing-test/pass/commit steps or independently verifiable deliverables.
- [ ] User review implementation plan; execute only after this gate.

## Current status

Spec approved; plan prepared. Implementation tests/code/dataset/provider benchmark **not yet executed** for this new pilot. Commit presently blocked by existing git index lock; no lock cleanup performed. Next user approval applies to executing this reviewed plan with the preserved subagent-driven method.
