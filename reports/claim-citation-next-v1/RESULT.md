# Results — claim-citation next v1

Date: 2026-10-05, Asia/Bangkok.

## What was completed

1. Audited every remaining missing-claim occurrence: **21 occurrences / 18 cases**.
2. Independent read-only audit established distinct mechanisms: query modality,
   referred-target versus own-location, linked leaves, lost elliptical context,
   heading scope, and evidence-gap versus factual-answer contract.
3. Implemented an isolated body-bound reference-role probe. It resolves exact
   target symbols/locators in source bodies, and retains original reference spans.
4. Implemented a bounded response-policy candidate: only hard-verified legal
   units are rendered; missing-source/conversational prose comes from server
   templates, not arbitrary model prose. Decisions are query/unit/hash bound.
5. Added regression/security contract tests and 60 deterministic locator controls.

## Actual measurements

| Measurement | Result | Meaning |
|---|---:|---|
| Audited missing-claim cases |18|All remaining cases carrying that issue |
| Missing-claim occurrences |21|Some questions have two failing claims |
| Unscoped union would cover |1/21|Diagnostic only; unsafe source mixing, rejected as a serving fix |
| Exact referred-target probe resolves |6/21|Hypothetical query coverage; NOT semantic/legal approval |
| Locator development controls |60/60|15 positive /45 negative, correlated variants; no false resolutions in this set |
| New focused tests |26 passed|Policy identity/provenance/partial/gap and reference controls |
| Guard pass on frozen90 |69/90, unchanged|No override or source/citation/answer modification |
| New provider/model calls |0|No token usage from Gemini in this phase |

Fact recall/citation accuracy were not remeasured because the frozen answers and
citations were not changed. No claim of a higher chatbot accuracy is made.

## Important limits

- The reference probe resolves location roles only; even a negated mention can
  have a valid target. It must not imply a positive legal conclusion.
- The policy module does not create per-unit truth decisions or certify legal
  entailment. Caller HARD-verifier results are required; model votes are rejected.
- `end_session=False` is a policy instruction. Live context persistence has NOT
  been tested by these pure tests.
- The 60 controls are NOT the planned fresh 50–100-question NLP/multiturn Gold.
- Neither new module is wired to serving. No feature flag was enabled, no deploy,
  restart or release downgrade was performed. The live health check was200/200.
- Previous dirty code/corpus/benchmark changes were preserved. No commit made.

## Next gates (not done)

1. Implement query-intent versus answer-support separation, scoped linked-source
   checks and context inheritance. Preserve subject/class/condition/exception
   checks; do not simply remove required polarity or overlap thresholds.
2. Run new locked language/conversation cases plus wrong-answer contrast controls,
   measuring false refusal AND false acceptance, facts and per-claim citations.
3. Integrate the bounded policy with real server-owned unit-verifier decisions
   and sessions; test memory after evidence gaps/partial answers/refusals.
4. Recheck and patch the actual live release, then canary/rollback/PDF/security/
   latency/resource tests. Do not deploy the older local runtime over live code.

Full-suite result and artifact hash verification are recorded in VALIDATION.md
after the running suite completes. See AUDIT.md for individual failure mechanisms.
