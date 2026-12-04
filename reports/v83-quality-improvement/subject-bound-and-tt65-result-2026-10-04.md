# Subject-bound citation and TT65 checkpoint

2026-10-04. Shadow research only; live v83 unchanged. No promotion, embedding
rebuild, Gold rewrite or original corpus mutation.

## Results

| Experiment | Result | Limitation |
| --- | --- | --- |
| Subject-bound reviewer controls | 20/20 expected labels | Manual calibration, not end-to-end legal accuracy |
| Actual-citation controls | 6/6 expected labels | One proposition per case, one run |
| Nine prepared development observations | Advisory-complete8/9; old hard-pass7/9 | Seven distinct questions, including three rental repetitions |
| Raw development denominator | 11 observations; two preparation failures | Existing ledger quote/schema errors retained, not silently discarded |
| TT65 corrected-source replay | Fact recall1.0; two claims still rejected | Source correction did not improve hard acceptance |
| Related regression | 318/318 passed | Not full live/project acceptance |

One source-gap case remains advisory-incomplete despite support for listed
requirements. Two drafts can be advisory-complete while the unchanged verifier
rejects them. Disagreement is diagnostic, not permission to bypass guards.
Exact spans and hashes prove provenance only: a semantically wrong model verdict
can satisfy deterministic span validation. No answer was modified by this review.

## Verified TT65 defect and isolated correction

Original PDF page4 visibly contains the clause4 heading:

> 4. Thời gian, kết cấu bài kiểm tra và kết quả kiểm tra kiến thức pháp luật theo mô phỏng đạt yêu cầu:

OCR markdown omits this heading but preserves the following body. The pinned
corpus merges that body into clause3's final chunk. This is an upstream structural
OCR omission, not an entirely absent passage or solely a retrieval/splitter bug.
Audit offsets, hashes and rendered PDF evidence: `tt65-structure-audit-v1/`.
This inspection does not establish current legal validity.

An isolated derivative restores only the verified heading and splits original
body: 5612 rows become5613. New ID:
`TT-65-2024-BCA::dieu_6::khoan_4::0060`.
Original corpus SHA256 remains
`f32e3c3adb2ae04fbc9654bfcc18ca7d952cde4a0054d99b00e4ab34aed63a9e`.
Candidate provenance: `tt65-heading-candidate-v1/correction_manifest.json`.
The original markdown/PDF/corpus and Gold remain untouched.

Candidate closure admits nine nodes/4788 characters and resolves both A1/D1
bridges. Reference parsing now distinguishes generic “pháp luật”, including
PDF-wrapped whitespace, from named external statutes; real external references
still fail closed.

## What did not improve and next direction

The candidate replay reuses the frozen original planner. Although nine closure
nodes are available, the assessor selects only the original source pair, omitting
clause5 bridge chunks. Draft citations repeat that pair. Fact recall is1.0, but
the unchanged guard reports two `legal_candidate_claim_citation_missing` failures.
No hard-pass improvement was observed.

Next: freeze source-relation positive/negative controls, then carry necessary,
source-attested bridge obligations into support/ledger/draft contracts. Do not
indiscriminately require every closure node: structural relationships do not prove
semantic relevance. Test missing/unnecessary bridges, wrong actor/vehicle and
external scope, retaining original guard scores. No threshold relaxation.

## Calls and artifacts

37 real Antigravity calls:29 subject-bound reviews +6 citation controls +1 assessor
+1 draft. All provider envelopes completed. Observed input63450/output8366/provider
total89016; total differs from their sum, so no cost/quota inference. Call P50
2.69s, nearest-rank P95 5.91s; not end-to-end chat latency. Gold facts and control
expected labels were not supplied to generation/review prompts.

- `subject-bound-shadow-v1/`: contracts, jobs, raw results, failures, report.
- `subject-citation-controls-v1/`, `subject-citation-probe-v1/`: controls and real reviews.
- `tt65-structure-audit-v1/`: original source inspection and page images.
- `tt65-heading-candidate-v1/`: derivative corpus, correction manifest, closure.
- `tt65-relation-shadow-v1/`: cached-plan replay and evaluation.

No new full90, Recall/MRR/nDCG, mobile/load/security result is claimed. Production
integration remains open. Research snapshot is not an accepted serving release.
