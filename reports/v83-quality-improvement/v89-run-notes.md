# v89 live experiment — execution notes

Not an accepted release. Runtime frozen for the expanded90 run:
`rag-v89-typed-number-provenance`; local runtime matches all 174 overlay hashes.
Baseline/fallback: `rag-v83-license-exam-citation-parity`.

## Measurement limits

- Sequential FE/browser run, one case at a time, 12-second pacing. Pinned15 and
  the first expanded cases overlap; repeated questions may hit cache. Cache
  metadata is reported by slice, not presented as controlled cold-cache timing.
- Local pytest and citation-viewer checks ran during expanded90. Citation checks
  resolve metadata/read PDFs, not provider generation. Browser/host contention
  and changing provider conditions prevent a causal latency comparison.
- The runtime is not redeployed while expanded90 is in progress. Evaluation
  tooling corrections do not alter already-collected answers. Both baseline and
  candidate are rescored with the same final evaluator, originals preserved.
- Missing provider attempts/usage is unavailable telemetry, not zero calls,
  zero tokens or free cost. Final evidence IDs do not measure candidate MRR/nDCG.
- An answer with complete keyword facts can still omit a condition or cite a
  nearby provision. Exact-ID citation overlap can penalize legitimate amendments.
  Neither limitation is silently changed to increase scores.
- Evaluator v4 retains composite expiry predicates and canonical integer zero
  padding, with wrong-number counterexamples. Baseline rescore v4: fact .6830,
  hard26; pinned15 unchanged. Preserve v3 and original reports. Evaluator remains
  lexical/heuristic, not a general semantic legal-correctness certification.

## Completed checks before full-run conclusion

- Pinned15: fact .9167, citation R .8333/P .875, success1, hard0, expected
  refusals3/3, false-refusal0, P95 13.625s. Campaign FAIL: citation recall <.90.
- Citation/PDF audit of pinned15: 16 IDs resolved, 7 PDFs, no metadata/page error.
- Live citation viewer: 20 reviewed IDs/6 documents pass; three mobile samples
  pass. This checks viewer plumbing, not full semantic citation coverage.
- Functional Playwright 2/2: one mocked API UI case and one real guest reload.
- Full backend 1696 passed before additional evaluator/gate reporting tests;
  final regression rerun in progress. FE111 passed, lint/build passed.
- Remaining acceptance requirements include complete Gold campaign, semantic
  completeness, security, dialogue/session failure modes and measured load/cost.

## Stop/promotion rule

Do not promote on Playwright completion alone. Evaluate the exact frozen fixture
with `check_v83_quality_targets.py`. If quality remains below target, retain the
experimental artifacts and restore the prior pinned fallback; the fallback itself
is known to fail the expanded-quality target. Next experiment is bounded semantic
coverage, not removal of source/numeric safety checks or unlimited retries.
