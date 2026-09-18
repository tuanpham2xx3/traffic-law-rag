# Task 8 live execution report

Date: 2026-09-18  
Workspace: `C:/PROJECT/GP-corpus-clean-v2`  
Branch: `corpus/clean-v2`  
HEAD: `9d2120e`  
Model: `ag/gemini-3.1-pro-low`  
9Router endpoint: `http://127.0.0.1:20128/v1`

## Status

Candidate generation and both independent audits completed. Review HTML was built, but its deterministic same-pass sample contains only 9 cases instead of the required minimum of 12. Task 8 therefore remains blocked and no candidate commit was created.

No implementation code was changed. Neither freeze nor official-run was invoked or created. Candidate contents were not used for tuning.

## Generation

The sealed Task 8 generation command completed after two deterministic attempts.

- Accepted cases: 60
- Exact quotas: direct 16; penalty_vehicle_specific 14; exhaustive_list 10; cross_reference 8; amendment_effective 6; insufficient_context 6
- Rejected proposals: 6
- Generator contamination overlaps: 0
- Prompt tokens: 100,308
- Completion tokens: 93,641
- Total generation tokens: 193,949

## Independent audits

Command used the active local router credential and `--retries 5`:

```powershell
python scripts/audit_sealed_holdout_v2_9router.py --candidate data/laws/workspace_v2/eval/sealed_holdout_v2/candidate/provisional.yaml --chunks data/laws/workspace_v2/build/gold_audit_20260916/candidate/corpus_v1_chunks.jsonl --out-dir data/laws/workspace_v2/eval/sealed_holdout_v2/candidate --model ag/gemini-3.1-pro-low --retries 5
```

- Audit pass 1: 60 rows, 60 unique case IDs; 57 pass, 1 risk, 2 fail
- Audit pass 2: 60 rows, 60 unique case IDs; 42 pass, 1 risk, 17 fail
- Audit prompt tokens: 595,424
- Audit completion tokens: 111,130
- Total audit tokens: 706,554
- Combined generation and audit tokens: 900,503

## Review build and verification

The sealed review-build command completed successfully with `PYTHONPATH` set to the repository root.

- Flagged/disagreement cases: 19
- Flagged/disagreement cases included in queue: 19/19
- Same-pass cases available: 41
- Deterministic same-pass cases included: 9
- Required same-pass minimum: 12
- Total review queue/cards: 28
- HTML card IDs exactly match review-sample IDs: yes
- PDF links: 106
- Missing/unresolvable PDF links: 0

The review gate fails because only 9 same-pass cases were sampled. The current builder applies its sampling helper to the reduced all-pass pool and does not enforce the Task 8 absolute minimum of 12. Manually editing the queue or HTML would bypass reviewed deterministic behavior, so execution stopped for an implementation fix.

## Test and safety verification

```text
44 passed in 11.75s
```

The focused Task 8 pytest suite passed. `git diff --check` passed before the review-gate discovery. Both audit files contain exactly one row for every case/pass. Candidate contamination is zero. All PDF links resolve.

`sealed_holdout_v2/frozen` and `sealed_holdout_v2/official-run` do not exist. No commit was created because the minimum same-pass review sample gate did not pass.

## Preserved artifacts

All provisional artifacts are preserved under `data/laws/workspace_v2/eval/sealed_holdout_v2/candidate/`, including the 60-case candidate, generation record, both audit files, merged risks, review sample IDs, and review HTML.

## Final resumed result

After the reviewed sampling fix, the HTML was rebuilt from the existing candidate and audit files without another model call.

- Review queue: 31 unique cases — all 19 flagged/disagreement cases plus 12 deterministic both-pass samples.
- Review HTML: 111 PDF page links; every local PDF target resolves.
- Focused Task 8 suite: 46 passed.
- Total recorded usage: 193,949 generation tokens + 706,554 audit tokens = 900,503 tokens.
- `frozen/` and `official-run/` remain absent; no promotion benchmark was run.

Human review artifact: `data/laws/workspace_v2/eval/sealed_holdout_v2/candidate/review.html`.
