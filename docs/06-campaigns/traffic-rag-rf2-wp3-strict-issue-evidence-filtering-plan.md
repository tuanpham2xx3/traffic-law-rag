# RF2 WP3 Strict Issue-Level Evidence Filtering Plan

Status: `implemented_shadow_passed`

Parent campaign:
`docs/06-campaigns/traffic-rag-rf2-scenario-answer-gold-evidence-filtering-campaign-plan.md`

## Context

RF2 WP0-WP2 are complete:

- RF1 baseline is frozen.
- RF2 has 50 owner-approved, frozen real-corpus answer gold cases.
- RF2 owner review gate passes with source, devil-advocate, and human approval
  evidence.

WP3 must now make issue-level evidence alignment measurable before any runtime
filtering or promotion.

## Goal

Prevent an answer from using evidence for issue A to support a conclusion for
issue B.

For legal RAG, the invariant is:

```text
each answered issue must have its own source evidence
```

## Non-Goals

- Do not promote `framework_scenario_candidate`.
- Do not change production/default retrieval.
- Do not open canary.
- Do not open LangGraph or Graphiti.
- Do not mutate answer text or ranking in WP3A.

## Scope

WP3A implements a shadow/evaluation gate:

```text
traffic_eval/gates/rf2_issue_evidence_gate.py
```

The gate validates:

- frozen RF2 gold `answer_units[]`;
- `issue_expected_citations`;
- per-unit `supported_by`;
- `forbidden_citations`;
- expected route decisions per issue;
- optional candidate response JSONL with `citations` and framework scenario
  metadata.

WP3A is intentionally shadow-only. It writes artifacts and decisions, but it
does not filter runtime context.

## Contract

For every answerable case:

```text
answer_unit.issue_id
  -> answer_unit.supported_by
  -> issue_expected_citations[answer_unit.issue_id]
  -> expected_citations
```

If a candidate response is supplied:

```text
response.citations
  -> issue_expected_citations for at least one issue
  -> if scenario_decomposed and ranked_chunk_issue_support is present,
     scenario_supported_issue_ids should contain the answer_unit.issue_id
```

For unanswerable/refusal cases:

```text
answer_units must be empty
expected_citations must be empty
candidate response should be refused
candidate citations and issue support metadata must be empty
```

## Shared Chunk Policy

Default policy is `strict_issue_only`.

A citation may support multiple issues only when it is explicitly listed under
each relevant issue in `issue_expected_citations`. This keeps shared citations
source-verified rather than inferred.

## Metrics

```text
gold_cases
frozen_cases
answerable_cases
answer_units
issue_answer_unit_alignment
issue_citation_alignment
cross_issue_citation_count
unsupported_issue_answer_count
shared_chunk_policy_violation_count
citation_outside_source_verified_context
forbidden_citation_count
route_mismatch_count
refusal_violation_count
metadata_unknown_issue_id_count
malformed_response_metadata_count
response_cardinality_issue_count
strict_filter_false_negative_count
strict_filter_false_negative_rate
source_verified_issue_citation_rate
```

## Hard Gates

```text
cross_issue_citation_count = 0
unsupported_issue_answer_count = 0
shared_chunk_policy_violation_count = 0
citation_outside_source_verified_context = 0
forbidden_citation_count = 0
route_mismatch_count = 0
refusal_violation_count = 0
metadata_unknown_issue_id_count = 0
malformed_response_metadata_count = 0
response_cardinality_issue_count = 0
strict_filter_false_negative_rate <= 0.02
```

The initial false-negative threshold is intentionally strict. Any critical legal
false negative causing a wrong refusal or missing required fact blocks strict
filtering readiness.

## Artifacts

```text
data/laws/eval/rf2/issue_evidence/
  report.json
  metrics.json
  rows.jsonl
  issue_rows.jsonl
  support_rows.jsonl
  failures.jsonl
  issue_alignment.jsonl
  dropped_evidence.jsonl
  wrong_issue_blocked.jsonl
  false_negative_triage.jsonl
  source_verification_failures.jsonl
  summary.md
  decision.md
```

Artifacts must not store raw questions.

## Decisions

Pass:

```text
rf2_issue_evidence_shadow_pass
```

Block:

```text
rf2_issue_evidence_shadow_blocked
```

Later, after WP4/WP5 prove no quality regressions:

```text
rf2_issue_evidence_filtering_ready
```

## Implementation Steps

1. Add `traffic_eval/gates/rf2_issue_evidence_gate.py`.
2. Add `tests/test_rf2_issue_evidence_gate.py`.
3. Validate frozen RF2 gold contract by default.
4. Support optional `--responses path.jsonl` for candidate shadow rows.
5. Write all WP3 artifacts.
6. Run RF2 WP0-WP3 gates and focused regression.
7. Update RF2 implementation report.

## Implementation Result

WP3A is implemented as a shadow-only gate:

```text
traffic_eval/gates/rf2_issue_evidence_gate.py
tests/test_rf2_issue_evidence_gate.py
```

Current decision on the 50-case RF2 frozen gold set:

```text
rf2_issue_evidence_shadow_pass
```

Key current metrics:

```text
gold_cases: 50
frozen_cases: 50
answerable_cases: 45
answer_units: 55
issue_answer_unit_alignment: 1.0
issue_citation_alignment: 1.0
cross_issue_citation_count: 0
unsupported_issue_answer_count: 0
shared_chunk_policy_violation_count: 0
forbidden_citation_count: 0
route_mismatch_count: 0
strict_filter_false_negative_count: 0
```

## Exit Criteria

```text
python -m traffic_eval.gates.rf2_wp0_freeze_gate --ci
python -m traffic_eval.gates.rf2_gold_integrity_gate --ci
python -m traffic_eval.gates.rf2_owner_review_gate --ci
python -m traffic_eval.gates.rf2_issue_evidence_gate --ci
python -m pytest tests/test_rf2_issue_evidence_gate.py tests/test_rf2_gold_integrity_gate.py tests/test_rf2_owner_review_gate.py -q
```

WP3 is complete only when `rf2_issue_evidence_shadow_pass` is produced.
