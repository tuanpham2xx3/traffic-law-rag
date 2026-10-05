# AI-only bootstrap canary

This is not a quality benchmark or general dispatch authorization.

## First real attempt

- Revision: `ai-only-native-v2`; case: `c01`; stage: `obligations`.
- Attempt ID: `cff3e606cfd315068e6ca0315508c1ca8b8fcf491648edb3d89afa51df8cd93d`.
- One reservation and durable dispatch claim consumed before worker execution.
- Result: `failed`, `transport_schema`; elapsed/token accounting unavailable
  because the outer response envelope did not pass validation.
- Live BE/FE unchanged. Temporary public-law transport files were removed;
  the ledger retains the input and failed outcome. No raw response is logged.

## Root cause and bounded fix

The initial inspection missed `record.update(...)`: the worker DOES set
`error_class=None` on success. The earlier missing-field diagnosis was incomplete.
Complete AST inspection verifies the real incompatibility is
`response=dict(response)` while the v2 transport codec requires response JSON
text. The optional missing-error-class adapter did not address this real worker.

Add an explicit opt-in mapping for the verified successful object-response DTO:
canonicalize only an exact, authenticated success object in a copy; do not
invent metadata or relax the general transport codec.

Ruling: allow one explicitly new child revision to retest this transport fix;
count it as another attempt and preserve the original failure. No same-ID retry
or denominator replacement. Cost if mistaken: transport compatibility could
misclassify results, so unknown fields and ambiguous envelopes remain rejected.

## Second real attempt

- Revision: `ai-only-native-v2-canary-2`; case/stage unchanged.
- Attempt ID: `95e1e90096959f74b0ef1a265dd4a8f075bf28a6e894fd5c06a918a6b13dac11`.
- Result: failed `transport_schema`; elapsed and usage remain unavailable.
- The original failed outcome was not modified. Root ledger now consumes two
  attempts, not one. No further real retry is performed in this bounded task.
- Both attempts are technical transport failures; neither is a measured legal
  answer failure or evidence-policy accuracy result.

## Review limitation

Malformed outer worker envelopes may contain recognizable usage which is not
retained when envelope authentication fails. Report it unavailable rather than
attributing unauthenticated counts. This diagnostic limitation is deferred; it
does not authorize calls or hide the failed attempt.

## Third real attempt (DTO and accounting fix)

- Revision: `ai-only-native-v2`; case: `c03`.
- Attempt ID: `41e7e009ad50f1d6fc3a7d320473bb3787821f2635ea71db2fcbb70c31b04d65`.
- Result: `ok`; the worker object response was canonicalized in an adapter copy.
- Raw usage retained: input 268, output 201, total 837, elapsed 3230 ms.
- The provider total includes tokens not exposed as input/output subtotals. The
  codec records `observed_total_only`; it does not invent missing components.
- The result remains shadow-only and cannot authorize dispatch. Canary tests:
  **32 passed** after this accounting rule.
