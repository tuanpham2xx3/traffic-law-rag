# AI-only campaign execution plan

> Use subagent-driven-development for implementation and review. User approved AI-only exploratory evaluation on 2026-10-05.

Goal: convert existing question drafts to native evidence inputs and execute an explicitly exploratory shadow campaign, without claiming independent gold or changing serving authority.

Spec: `docs/superpowers/specs/2026-10-05-calibrated-evidence-policy-design.md`; exception approved by user: AI-only evaluation is allowed, independent-evaluation claims remain forbidden.

## Constraints

- `formal_proof=false`, `shadow_only=true`, `may_override_guard=false`, no production deployment.
- Keep archived files and user-owned dirty work untouched.
- 24 calibration / 48 evaluation denominators; failures stay in denominator.
- Six-stage evidence-policy campaign and question-answer retrieval evaluation are different experiments. Do not substitute one for the other.
- Do not automatically label an AI answer as supported, manufacture contradictory law, or count review acceptance as chatbot accuracy.
- Preserve 500-attempt shared ledger cap, count retries, and explicitly report missing historical usage rather than pretending it is known.

## Tasks

1. Native candidate adapter: strict schema, hash/quote binding, exact source projection, rejected-row metadata, no inferred semantic labels. TDD tests for tampering, malformed pages and failed rows.
2. Trusted dispatch integration: first investigate worker/config/wire/ledger closure; implement only after identifying a reproducible pinned contract. Separate input token budget from output token cap. No production gate changes.
3. Package immutable exploratory revision and explicit missing-strata/label report. Existing positive Q/A drafts alone cannot satisfy 8/8/8 or 16/16/16 evidence strata.
4. Execute calibration before evaluation, preserve every outcome and attempt. If prerequisite contract is absent, report precise blockers; do not generate additional untracked calls.
5. Fresh review, regression tests, manifest audit and final report. Commit only task-owned files.

## Existing balanced campaign path

Archived `reports/calibrated-evidence-policy-v1` contains 24/48 cases and AI-only
labels with the required 8/8/8 and 16/16/16 strata. Reuse is allowed for exploratory
research; it is not a newly unseen or independently adjudicated dataset.
Repair source representation by strict nine-key loader projection while keeping
archived artifact bytes/hash unchanged. Updated loader code needs a new child
revision with new code pins; never mutate a bound revision manifest.

## Review focus

- Same-model review bias and true provenance.
- Repeated source chunks versus repeated questions and template leakage.
- Exact quote containment is not semantic entailment.
- Replay/timeout/failed attempts retain their identities and cap consumption.
- Candidate/native schema adapter does not silently change archived corpus bytes.
