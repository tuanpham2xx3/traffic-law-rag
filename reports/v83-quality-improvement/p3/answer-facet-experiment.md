# P3: direct-answer evidence selection experiment

Status: experimental, not final acceptance. Historical v86/v87 results are kept
below; candidate v89 completed full90, failed targets and was rolled back to v83.

## Observations and changes

- Shared clause headers inflate keyword scores: a contract-photocopy point can
  outrank the point defining licence eligibility.
- A question asking the certificate format can retrieve the correct electronic
  certificate, yet select generic certificate-issuance rules.
- Added linguistic format, eligibility, restriction and geographic answer-shape
  ranking signals. These only affect already-covered, eligible chunks. They do
  not override source provenance, numeric constraints or polarity.
- Raw licence mentions no longer infer the `no_driver_license` offence unless
  absence of a licence is explicit. Canonical leaf-action mapping is unchanged.
- No Gold IDs or document targets were added to serving logic.

## Offline results

Recorded v84 candidate-pool replay, 10 applicable cases:

- Emissions: expected legal-unit selection 0/3 -> 2/3.
- Inspection location: 0/1 -> 1/1.
- Other legal-unit hit counts unchanged. This does not measure generation,
  correct claim mapping, factual completeness or live refusal rate.
- Fresh BM25 replay still misses the self-drive multi-issue source pack. Removing
  the erroneous offence profile alone is insufficient; query reformulation/
  decomposed retrieval must be investigated rather than adding a Gold target.

Artifacts: `selector-replay.jsonl`, `reference-retrieval.jsonl` in this folder.

## Gold citation anomaly, independently verified

Case `gqv2_val_040_rental_driver_license_requirements` currently references
ND-168 Article 50 clause 2 points d and đ. The statutory text places both rules
in **clause 1**, while clause 2 concerns authority to deduct points.

Verified against the [Government full text](https://xaydungchinhsach.chinhphu.vn/toan-van-nghi-dinh-168-2024-nd-cp-quy-dinh-xu-phat-vi-pham-hanh-chinh-ve-trat-tu-atgt-duong-bo-119241231164556785.htm),
Article 50 headings and points d/đ. Live corpus legal units match this source:

- `ND-168-2024::dieu_50::khoan_1::diem_d::1044`
- `ND-168-2024::dieu_50::khoan_1::diem_dd::1045`

Gold and baseline artifacts were not silently changed. Any corrected fixture
must be versioned, with old and corrected scores reported separately. A miss
against an invalid expected legal unit is not evidence that corpus lacks the
rule. Failed PDF fetch was not treated as successful visual verification.

## Acceptance

Local selector/claim checks: 27 passed. Raw licence inference checks and profile
checks: 18 passed. Retriever/scope/runtime API checks: 89 passed. Full suite
started before the last raw-inference edit: 1669 passed; a final full rerun is
required for the complete candidate.

Five-case live probe running. Require improved substantive answers, then pinned
regression gate before expanded acceptance. Roll back if a gate fails. Do not
label the release stable based on completed responses or an offline replay.

## Completed live probes

| Candidate | N | Fact recall | Citation recall | Citation precision | P95 | Hard failures |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| v86 | 5 | 0.75 | 0.5333 | 0.60 | 12.050 s | 1 |
| v87 | 5 | 0.80 | 0.6333 | 0.80 | 11.963 s | 1 |

Both quality decisions are FAIL, despite 5/5 completed browser responses.
No expanded90 success has been claimed. Pinned15 v87 is still in progress.
These are observations on a failure-enriched subset, not full-corpus metrics
or causal estimates. Their unchanged selector/prompt/decomposition version
strings also permit old-cache contamination, so a clean-version rerun is needed.

## Remaining systemic work

1. **Retrieval and role decomposition**: self-drive rental now cites the rental
   condition, but misses the independent road-driving eligibility source.
   Paired `vừa ... vừa ...` obligations are now decomposed with their shared
   subject retained. Lexical coverage can still assign both roles to one source;
   a bounded semantic evidence coverage check is needed, not more Gold targets.
2. **Complementary support**: a one-ID mapping discards initial/periodic sibling
   evidence. Local candidate now maps near-tied direct-answer siblings in the
   same legal article together, and prompts for their complementary conditions.
3. **Evaluation correctness**: source-grounded negative/conditional answers need
   semantic review. v86 integrated-licence answer omitted the explicit no-deduction
   rule but still got keyword fact recall 1.0. v87 explicitly answers that rule,
   including the amending document, yet exact-unit citation recall remains 0
   against the invalid Gold clause. Neither metric alone proves legal quality.
4. **Cache isolation**: local next candidate increments selector, decomposition,
   prompt and retriever versions. These versioned inputs must travel together.

Latest full suite before complementary mapping/prompt/decomposition changes:
1679 passed. Latest focused suite after those changes: 110 passed; cache checks:
6 passed. Local candidate is not the live v87 code and is not an accepted release.

## Latest v89 checkpoints

- Runtime overlay174 files matches local hashes; selector/claims/retriever/gate/
  prompt versions were bumped, unlike the earlier cache-contaminated probes.
- Numeric verification distinguishes source-body values from labelled verified
  document/article references and zero-padded integer template numbers.
- Pinned15: fact .9167, citation R/P .8333/.875, success1, hard0, P95 13.625s.
  Campaign target FAIL on citation recall; legacy PASS_WITH_REVIEW is not approval.
- Full source regression: 1718 passed. Viewer20/20 and mobile three samples pass;
  pinned citation/PDF audit16 IDs/seven PDFs passes. Full90 still in progress.
- Evaluator v4 corrects two observed expiry-predicate false positives, zero
  padding and missing factual numbers; old raw scores remain. Baseline must be
  rescored identically. Exact citation IDs still do not measure semantic support.
- Next bounded direction: per-aspect semantic evidence coverage and calibrated
  independent review, not additional Gold-specific lexical ranking rules.

Final full90 (evaluator v4): fact .7519, citation R/P .7625/.7456,
success .9222, answerable refused7, expected refusal3/3, hard18 reasons,
P95 13.188s. Relative to same-scorer v83, fact +.0690 but targets unmet.
Security53 checks and returned citation/PDF plumbing pass; semantic coverage
still unaccepted. See `../FINAL_REPORT.md` for limits and next direction.
