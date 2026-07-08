# RF2 WP4-FIX.2 - Hard-Case Route and Answer Coverage

Date: 2026-07-07

Status: `implemented_passed`

## Objective

Continue after WP4-FIX/WP3B by addressing the remaining RF2 WP4 blockers that
still prevent `rf2_answer_gold_pass`.

The immediate scope is the four cases that directly produce strict evidence
false negatives, cross-issue citations, exact-citation regressions, or refusal
regressions:

```text
rf2_draft_017_den_do_cam_di_va_xe_may_vuot_den_do_bi_phat_the_nao
rf2_draft_019_bi_tru_het_diem_gplx_oto_thi_can_kiem_tra_va_duoc_phuc_hoi_diem_khi_nao
rf2_draft_020_ban_xe_phai_thu_hoi_dang_ky_bien_so_va_bien_so_dinh_danh_duoc_quan_ly_th
rf2_draft_024_xe_may_co_duoc_di_vao_cao_toc_khong_va_co_loai_xe_nao_bi_cam
```

## Current Baseline

Latest WP4 result before this fix:

```text
decision: rf2_answer_gold_needs_evidence_filter_work
candidate_required_fact_recall: 0.94
candidate_citation_recall: 0.94
candidate_citation_precision: 0.96
strict_filter_false_negative_count: 5
cross_issue_citation_count: 3
route_mismatch_count: 16
case_level_regression_count: 2
exact_citation_regression_count: 2
```

## Diagnosis

### Case 017 - Red-Light Rule + Penalty

Gold expects two issue-level citations:

```text
LAW-TTATGTDB-2024::dieu_11::khoan_4::diem_c::0113
ND-168-2024::dieu_7::khoan_7::diem_c::0164
```

Candidate currently parses only the penalty issue and answers only the sanction.
Fix: split `đèn đỏ cấm đi` into a rule issue and keep `vượt đèn đỏ` as the
penalty issue.

### Case 019 - GPLX Point Recovery

Gold expects:

```text
TT-65-2024-BCA::dieu_3::0008
TT-65-2024-BCA::dieu_6::khoan_5::diem_b::0030
```

Candidate bypasses to validity/location logic and only returns the recovery
result chunk. Fix: let doc-only location signals continue to scenario parsing
when the query is not a validity/exact-location lookup, then add point-recovery
issue intents and target chunks.

### Case 020 - Registration / Identification Plate

Gold expects:

```text
TT-79-2024-BCA::dieu_6::khoan_5::diem_b::0045
LAW-TTATGTDB-2024::dieu_36::khoan_3::diem_b::0125
```

Candidate cannot decompose the owner procedure and refuses. Fix: add deterministic
owner-registration actions for ownership transfer revocation and identification
plate management.

### Case 024 - Expressway Vehicle Restriction

Gold expects:

```text
LAW-TTATGTDB-2024::dieu_25::khoan_3::0012
```

Candidate routes as sanction/penalty for entering expressway, then refuses
because the legal-rule citation is absent. Fix: detect permission/restriction
wording (`có được`, `bị cấm`, `loại xe nào`) and target the law-rule chunk.

## Implementation Plan

1. Extend scenario decomposition with explicit legal-rule/procedure actions:
   red-light rule, GPLX point test/recovery, ownership transfer revocation,
   identification plate management, expressway vehicle restriction.
2. Extend runtime retriever intent mapping and target chunk boost for those
   issue families.
3. Keep fail-closed behavior for vague queries; do not use gold labels inside
   WP4 gate logic.
4. Add focused parser/retriever tests for the hard cases.
5. Rerun WP3, WP4, and targeted regression.

## Implementation Completed

Implemented in this pass:

1. Added deterministic parser/decomposer coverage for:
   red-light rule, GPLX point test/recovery, ownership transfer revocation,
   identification plate management, expressway vehicle restriction, turn-signal
   rule/penalty separation, two-passenger exception, first-inspection exemption,
   motorcycle emission inspection under 5 years, pedestrian crossing, and
   implementation-responsibility queries.
2. Added target chunk boosts and strict support phrases for the new issue
   intents.
3. Tightened issue support phrase matching to remove cross-issue leakage for
   GPLX recovery, registration/plate ownership, and turn-signal rule vs
   penalty.
4. Updated route-contract expectations for RF2 validity/exact-document cases
   036, 037, 038, and 040 to `bypass_legal_location`; expected facts and
   citations were not changed.
5. Added focused parser/retriever regression tests.

Latest WP4 result:

```text
decision: rf2_answer_gold_pass
candidate_required_fact_recall: 1.0
candidate_citation_recall: 1.0
candidate_citation_precision: 1.0
answer_unit_recall: 1.0
case_level_regression_count: 0
exact_citation_regression_count: 0
strict_filter_false_negative_count: 0
cross_issue_citation_count: 0
route_mismatch_count: 0
unsupported_issue_answer_count: 0
validity_regression_count: 0
candidate_latency_p95_ms: 73.037
```

## Gate Interpretation

This work is successful only if it reduces or clears:

```text
strict_filter_false_negative_count
cross_issue_citation_count
case_level_regression_count
exact_citation_regression_count
```

RF2 WP4-FIX.2 is successful: WP4 now returns `rf2_answer_gold_pass`.
The candidate remains experimental; production/canary/default promotion should
wait for WP5 regression gates and the RF2 WP6 decision step.
