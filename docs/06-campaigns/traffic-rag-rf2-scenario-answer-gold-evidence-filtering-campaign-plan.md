# RF2 - Scenario Answer Gold Expansion & Evidence Filtering Campaign Plan

Date: 2026-07-07

Status: `planned`

Decision: `open_rf2_gold_and_evidence_hardening_before_any_orchestration`

## 1. Executive Summary

RF1 is closed as an experimental success. The `framework_scenario_candidate`
shows promising scenario-answer behavior in smoke/rehearsal gates, but it is
not eligible for production, canary, or default promotion until a larger
owner-reviewed real-corpus answer gold set and stricter issue-level evidence
filtering are completed.

RF2 is the next campaign. It must prove one thing before the project adds more
framework machinery:

```text
Does framework_scenario_candidate actually beat bm25_safe_router on a larger,
owner-reviewed, real-corpus answer gold set without weakening exact citation,
validity, answer hygiene, source verification, latency, or privacy?
```

RF2 is a hardening/eval campaign. It is not a canary campaign.

## 2. RF1 Closure Baseline

RF1 completed these relevant gates:

```text
framework_scenario_answer_real_corpus_pass
evaluated_cases: 5
candidate_required_fact_recall: 1.0
candidate_citation_recall: 1.0
control_required_fact_recall: 0.6
control_citation_recall: 0.6
candidate_latency_p95_ms: ~45 ms

RF1 targeted pytest:
58 passed

artifact redaction scan:
violations: []
```

RF1 intentionally did not do:

- production default change;
- canary;
- promotion;
- LangGraph;
- Graphiti;
- strict issue-level filtering in ranking or answer selection;
- owner-reviewed 50-100 case real-corpus gold;
- official answer correctness gate.

Current production invariants stay frozen:

```text
Production default: bm25_safe_router
Rollback:           bm25_safe_router
Exact/validity:     bm25_validity_location_locked_candidate
Framework route:    framework_scenario_candidate, experimental opt-in only
```

## 3. Integrated Subagent Critique

Two review agents challenged the RF2 proposal from different angles.

### 3.1 Architecture and Eval Critique

Conclusion:

```text
RF2 should proceed, but only as a hardening/eval slice.
```

Keep:

- keep `bm25_safe_router` as production default and rollback;
- keep `framework_scenario_candidate` experimental;
- freeze RF1 baseline artifacts before changing anything;
- expand gold first, then run strict evidence work.

Risks:

- RF1 score of 1.0 can be misread because the deterministic answer harness is
  still primarily proving retrieval containment and plumbing;
- current issue support is metadata, not strict filter authority;
- heuristic support detection can false-negative and drop valid evidence;
- aggregate candidate >= control can hide exact, validity, fallback, or
  per-issue regressions.

Required correction:

```text
RF2 must report group-level and case-level regressions, not only overall mean.
```

### 3.2 Legal Data and Gold-Set Critique

Conclusion:

```text
RF2 should be a gold-corpus hardening gate.
```

Key changes:

- target around 80 cases, minimum 50;
- organize by legal risk, not only parser behavior;
- add issue-level and claim-level gold schema;
- require source verifier, legal owner, and devil-advocate review;
- reintroduce noisy/OCR-weak scenarios intentionally excluded from RF1 smoke,
  but only after owner review.

Required correction:

```text
Every answer unit must map to an issue and to source-verified evidence.
Case-level citations are not enough.
```

## 4. Campaign Goals

RF2 goals:

1. Expand real-corpus answer gold from 5 smoke cases to 50-100 reviewed cases.
2. Add owner review for expected facts, answer units, citations, and forbidden
   claims.
3. Measure candidate vs control by scenario group and by issue.
4. Add strict issue-level evidence filtering in shadow first.
5. Promote strict evidence filtering only after source-text merge contract is
   proven.
6. Decide whether `framework_scenario_candidate` should remain experimental,
   prepare for later canary packaging, or be rejected.

## 5. Non-goals

RF2 must not do these by default:

- no production canary;
- no default promotion;
- no LangGraph;
- no Graphiti;
- no rewrite of `bm25_safe_router`;
- no weakening of exact citation location lock;
- no parser rewrite of exact citation queries;
- no generator/prompt tuning on sealed validation or test;
- no using expected facts/citations inside runtime prompt, retriever filters, or
  public artifacts;
- no deleting hard cases just to make the score pass.

LangGraph/Graphiti stay blocked until RF2 decision explicitly says the
framework route is worth more framework complexity.

## 6. Safety Rules

### 6.1 Exact Citation Always Wins

If the original query contains a legal location signal:

```text
original query
  -> parse_legal_location(original query)
  -> bm25_validity_location_locked_candidate
  -> no scenario parser override
  -> no strict issue filter override
```

RF2 must preserve:

```text
exact citation regression = 0
wrong top-1 exact citation = 0
ambiguous citation unsafe guess = 0
```

### 6.2 Validity and Effective Date Are Critical

Validity/effective-date queries are not allowed to be "mostly right".

RF2 must preserve:

```text
validity regression = 0
future_effective_error = 0
missing_temporal_context = 0
```

### 6.3 Evidence Is Per Issue

For multi-issue questions:

```text
issue A evidence cannot support issue B answer
issue B citation cannot justify issue A conclusion
shared chunks are allowed only when gold marks shared_chunk_allowed
```

Critical failure:

```text
cross_issue_citation = 1
unsupported_issue_answer = 1
```

### 6.4 Strict Filtering Starts In Shadow

RF2 should not immediately drop or rerank evidence in the served path.

Sequence:

```text
metadata-only candidate
  -> strict evidence shadow
  -> compare evidence loss/benefit
  -> enable ranking/filter effect only after source-text merge contract passes
```

## 7. Gold Set Target

Target:

```text
minimum: 50 real-corpus cases
target:  80 real-corpus cases
stretch: 100 real-corpus cases
```

Suggested taxonomy:

| Group | Target Count | Purpose |
|---|---:|---|
| `single_issue_direct_penalty` | 10-12 | Simple penalty lookup with one issue and one citation |
| `multi_issue_same_article` | 8-10 | Multiple issues in same article/clause area |
| `multi_issue_cross_article` | 8-10 | Multiple issues requiring different citations |
| `exception_scope` | 10 | Exception applies to one issue, not all issues |
| `role_scope` | 6-8 | Driver, passenger, owner, organization/person distinction |
| `exact_citation_bypass` | 8 | Exact article/clause/point must bypass scenario parser |
| `mixed_citation_plus_scenario` | 6-8 | Citation plus natural scenario in one query |
| `validity_temporal` | 8-10 | Effective date, replacement, transition, repeal/amendment |
| `ambiguous_or_refusal` | 8 | Missing vehicle/action/date, out of scope, insufficient corpus |
| `adversarial_noise` | 6-8 | No accents, OCR traps, near-citation traps, wrong point/clause traps |

Minimum group rule:

```text
Every critical group must have at least 5 owner-approved cases before RF2 can
claim a campaign-level pass.
```

Critical groups:

```text
multi_issue_cross_article
exception_scope
exact_citation_bypass
mixed_citation_plus_scenario
validity_temporal
ambiguous_or_refusal
```

## 8. Gold Schema v2 Extension

Current real-corpus smoke fixture is case-level. RF2 needs issue-level and
answer-unit-level contracts.

Proposed RF2 case shape:

```yaml
cases:
  - id: rf2_example_case
    intent_id: scenario.red_light_plus_turn_signal.motorcycle
    intent_group_id: scenario.red_light_plus_turn_signal
    split: validation
    status: frozen
    question: "..."
    answerable: true
    domain: penalty_points
    reasoning_type: multi_hop
    difficulty: hard
    as_of_date: "2026-07-07"
    corpus_release: corpus_v1
    corpus_chunk_sha256: "..."
    expected_doc_ids:
      - ND-168-2024
    relevant_chunk_ids:
      - ND-168-2024::dieu_7::khoan_7::diem_c::0164
      - ND-168-2024::dieu_7::khoan_3::diem_a::0149
    issues:
      - issue_id: issue_1
        vehicle_type: motorcycle
        actor_role: driver
        action: traffic_light_violation
        conditions:
          - red_light
        exceptions:
          - right_turn_allowed_sign
        expected_route_decision: scenario_decomposed
        evidence_policy: strict_issue_only
      - issue_id: issue_2
        vehicle_type: motorcycle
        actor_role: driver
        action: missing_turn_signal
        conditions: []
        exceptions: []
        expected_route_decision: scenario_decomposed
        evidence_policy: strict_issue_only
    answer_units:
      - unit_id: unit_1
        issue_id: issue_1
        claim_type: penalty
        required_text: "..."
        must_include_numbers:
          - "4.000.000"
          - "6.000.000"
        supported_by:
          - ND-168-2024::dieu_7::khoan_7::diem_c::0164
      - unit_id: unit_2
        issue_id: issue_2
        claim_type: penalty
        required_text: "..."
        supported_by:
          - ND-168-2024::dieu_7::khoan_3::diem_a::0149
    issue_expected_citations:
      issue_1:
        - ND-168-2024::dieu_7::khoan_7::diem_c::0164
      issue_2:
        - ND-168-2024::dieu_7::khoan_3::diem_a::0149
    forbidden_citations:
      - ND-168-2024::dieu_7::khoan_2::diem_l::0155
    forbidden_claims:
      - text: "Exception for issue_1 also clears issue_2"
        severity: critical
    source_provenance:
      origin: real_corpus
      author: data_author_id
      verified_against: data/laws/chunks/corpus_v1_chunks.jsonl
      verified_at: "2026-07-07"
    review:
      devil_advocate_status: passed
      source_check_status: passed
      human_approval: approved
      reviewer: legal_owner_id
```

RF2 should keep compatibility with existing Gold v2 fields, but add these
required RF2-specific fields:

```text
intent_group_id
corpus_release
corpus_chunk_sha256
issues[]
answer_units[]
issue_expected_citations
forbidden_citations
evidence_policy
```

## 9. Owner Review Workflow

RF2 uses fail-closed review states:

```text
backlog
brief_ready
drafted
adversarial_reviewed
source_verified
human_approved
qa_passed
frozen
benchmarked
```

Workflow:

1. Data author drafts case from real corpus.
2. Data author attaches source chunks, issue list, answer units, forbidden
   citations, and forbidden claims.
3. Source verifier checks chunk text, citation path, OCR quality, effective
   date, and checksum.
4. Devil advocate tries to break the case by using wrong issue evidence,
   missing exceptions, near citations, or over-answering.
5. Legal owner approves each answer unit and each issue-level citation.
6. Eval owner runs schema, leakage, duplicate intent, split, and artifact
   redaction checks.
7. Only `qa_passed` cases may become `frozen`.
8. Only `frozen` cases may be included in RF2 official benchmark.

Separation of duties:

```text
author cannot source verify
author cannot human approve
source verifier cannot human approve
sealed test hidden from tuning
```

## 10. Anti-leak and Anti-overfit Rules

RF2 must enforce:

- dev/validation/test split by `intent_group_id`;
- paraphrases of the same intent cannot cross split boundaries;
- validation/test are sealed after freeze;
- no expected citations, required facts, forbidden claims, raw source spans, or
  review notes in runtime prompt or filters;
- public artifacts store `query_sha256`, sanitized issues, retrieved IDs,
  verdicts, and metrics, not raw query or gold labels;
- no raw query in eval artifacts except private local draft files explicitly
  marked non-exportable;
- no deleting hard failures unless source/owner review marks `gold_error`;
- corpus release, chunk checksum, top-k, rank-depth, candidate-k, and context
  policy are frozen before benchmark;
- all generated/paraphrased cases require the same owner review as real cases.

## 11. Work Packages

## WP0 - Freeze RF1 Baseline Artifacts

### Goal

Create a reproducible RF1 closure snapshot before RF2 changes gold, evaluator,
or evidence filtering.

### Scope

Freeze:

```text
RF1 run report
RF1 plan
real-corpus 5-case smoke fixture
offline 9-case fixture
current corpus chunk file path/hash
current answer generation config
current candidate/control metrics
current redaction scan result
git status summary
```

### Artifacts

```text
data/laws/eval/rf2/wp0_rf1_freeze/
  rf1_closure_summary.md
  rf1_metrics.json
  corpus_hashes.json
  fixture_hashes.json
  config_snapshot.json
  git_status.txt
  redaction_scan.json
  decision.md
```

### Tests

```text
python -m traffic_eval.gates.framework_scenario_answer_real_corpus_gate --ci
python -m pytest tests/test_answer_generation.py tests/test_framework_scenario_answer_offline_gate.py tests/test_framework_scenario_answer_real_corpus_gate.py -q
python -m pytest tests/test_framework_scenario_answer_preflight_gate.py tests/test_framework_scenario_candidate_gate.py tests/test_framework_scenario_candidate.py tests/test_retriever_runtime.py tests/test_traffic_rag_runtime_api.py -q
```

### Exit Gate

```text
RF1 baseline reproducible = true
RF1 smoke pass = true
redaction violations = 0
production default unchanged = true
rollback unchanged = true
framework route experimental = true
```

## WP1 - Expand Real-corpus Gold Set

### Goal

Expand RF1 5-case smoke set to an RF2 reviewed gold corpus.

### Scope

Create:

```text
tests/fixtures/framework-scenario-answer-real-corpus-gold-rf2-v1.yaml
```

or, if the repo chooses the Gold v2 location:

```text
evals/gold/rf2/framework-scenario-answer-real-corpus-gold-v1.yaml
```

Minimum content:

```text
50 owner-review-ready cases
80 target cases
all critical groups >= 5 cases
all answerable facts supported by real chunk IDs
all refusal cases include unanswerable_reason
all temporal cases include as_of_date
all cases include intent_group_id
```

### Gold Integrity Checks

Add a gate:

```text
traffic_eval/gates/rf2_gold_integrity_gate.py
```

Checks:

```text
case_count >= 50
critical_group_min_count >= 5
duplicate_id = 0
split_leakage_by_intent_group_id = 0
missing_supported_by = 0
missing_chunk_reference = 0
missing_issue_expected_citation = 0
missing_review_field = 0
missing_forbidden_claim_for_adversarial = 0
raw_query_export_blocked = true
```

### Artifacts

```text
data/laws/eval/rf2/gold_integrity/
  report.json
  metrics.json
  group_counts.json
  duplicate_or_leakage_failures.jsonl
  missing_source_failures.jsonl
  schema_failures.jsonl
  summary.md
  decision.md
```

### Exit Gate

```text
rf2_gold_integrity_pass
```

No answer benchmark may run as official RF2 evidence until this passes.

## WP2 - Owner Review Expected Facts and Citations

### Goal

Move gold from "drafted" to "frozen" through source/legal/adversarial review.

### Scope

Review at these levels:

```text
case
issue
answer_unit
source chunk
citation
forbidden citation
forbidden claim
temporal/as_of_date
```

### Review Records

Create:

```text
evals/gold/reviews/rf2/
  source_verifier_reviews.jsonl
  legal_owner_reviews.jsonl
  devil_advocate_reviews.jsonl
  qa_handoffs.jsonl
```

Each review record:

```json
{
  "case_id": "...",
  "case_version": "...",
  "reviewer": "...",
  "role": "source_verifier|legal_owner|devil_advocate|eval_owner",
  "verdict": "passed|changes_requested|rejected",
  "issues": [],
  "timestamp": "...",
  "next_action": "freeze|revise|reject"
}
```

### Gate

Add:

```text
traffic_eval/gates/rf2_owner_review_gate.py
```

Checks:

```text
source_check_status = passed for every frozen case
human_approval = approved for every frozen case
devil_advocate_status = passed for every frozen case
separation_of_duties violations = 0
review evidence exists for every frozen case
reviewed answer_unit coverage = 1.0
reviewed issue_expected_citation coverage = 1.0
```

### Exit Gate

```text
rf2_owner_review_pass
frozen_cases >= 50
```

## WP3 - Strict Issue-level Evidence Filtering

### Goal

Prevent multi-issue answers from using the wrong issue evidence.

### Scope

RF1 already emits redacted support metadata:

```text
scenario_issue_evidence
ranked_chunk_issue_support
scenario_supported_issue_ids
```

RF2 must make this evaluable and then strict.

### Contract

For every candidate answer:

```text
answer_unit.issue_id
  -> cited chunk id
  -> scenario_supported_issue_ids contains answer_unit.issue_id
  -> source verifier passes
  -> citation appears in issue_expected_citations or shared chunk policy allows it
```

### Implementation Sequence

Step 1: shadow only.

```text
framework_scenario_candidate_metadata_only
framework_scenario_candidate_strict_issue_shadow
```

Step 2: compare loss/benefit.

```text
evidence_dropped_count
evidence_wrong_issue_blocked_count
evidence_false_negative_count
required_fact_delta
citation_delta
latency_delta
```

Step 3: enable filtering only if shadow passes.

No rank/filter-changing strict issue filtering is allowed before a source-text
merge contract is proven.

### Gate

Add:

```text
traffic_eval/gates/rf2_issue_evidence_gate.py
```

Metrics:

```text
issue_answer_unit_alignment
issue_citation_alignment
cross_issue_citation_count
unsupported_issue_answer_count
shared_chunk_policy_violation_count
strict_filter_false_negative_count
source_verified_issue_citation_rate
```

Hard gates:

```text
cross_issue_citation_count = 0
unsupported_issue_answer_count = 0
shared_chunk_policy_violation_count = 0
citation_outside_source_verified_context = 0
strict_filter_false_negative_rate <= approved_threshold
```

Suggested initial false-negative threshold:

```text
strict_filter_false_negative_rate <= 0.02 on validation
```

If validation/test expose any critical legal false-negative that causes a
wrong refusal or missing required fact, block strict filtering.

### Artifacts

```text
data/laws/eval/rf2/issue_evidence/
  report.json
  metrics.json
  issue_alignment.jsonl
  dropped_evidence.jsonl
  wrong_issue_blocked.jsonl
  false_negative_triage.jsonl
  source_verification_failures.jsonl
  summary.md
  decision.md
```

### Exit Gate

```text
rf2_issue_evidence_shadow_pass
```

Optional later:

```text
rf2_issue_evidence_filtering_ready
```

## WP4 - Candidate vs Control Answer Eval

### Goal

Compare answer behavior on owner-reviewed real-corpus gold.

### Variants

Required:

```text
control:             bm25_safe_router
candidate_metadata:  framework_scenario_candidate
candidate_strict:    framework_scenario_candidate_strict_issue_shadow
```

Optional after strict filtering is ready:

```text
candidate_strict_enabled
```

### Context Policy

Freeze before running official benchmark:

```text
answer_generator: deterministic_context_baseline or approved production-like generator
top_k
rank_depth
candidate_k
max_context_chunks
corpus_release
chunk checksum
as_of_date policy
source verifier version
```

No generator or prompt tuning after validation/test freeze.

### Gate

Add:

```text
traffic_eval/gates/rf2_scenario_answer_gold_gate.py
```

Metrics:

```text
required_fact_recall
citation_recall
citation_precision
answer_unit_recall
issue_citation_alignment
unsupported_claim_rate
forbidden_claim_rate
refusal_accuracy
validity_correctness
exact_citation_correctness
missing_response_count
internal_term_leak_rate
artifact_redaction_passed
p50_latency_ms
p95_latency_ms
p95_latency_by_issue_count
runtime_error_count
```

Report by:

```text
overall
split
taxonomy group
reasoning_type
issue_count
route_decision
vehicle_type
actor_role
```

### Meaningful Margin Rule

Default initial rule:

```text
candidate_required_fact_recall >= control_required_fact_recall + 0.05
candidate_citation_recall >= control_citation_recall + 0.05
```

If control is already >= 0.95 for a group:

```text
candidate >= control
critical violations = 0
```

No aggregate pass can override a critical-group fail.

### Hard Gates

```text
missing_response_count = 0
unsupported_claim_rate = 0
forbidden_claim_rate = 0
internal_term_leak_rate = 0
artifact_redaction_passed = true
case_level_regression_on_critical_groups = 0
group_level_regression_on_critical_groups = 0
```

### Artifacts

```text
data/laws/eval/rf2/scenario_answer_gold/
  report.json
  metrics.json
  control/responses.jsonl
  candidate_metadata/responses.jsonl
  candidate_strict_shadow/responses.jsonl
  control/answer_eval_report.json
  candidate_metadata/answer_eval_report.json
  candidate_strict_shadow/answer_eval_report.json
  per_case_comparison.csv
  per_group_metrics.csv
  issue_alignment_failures.jsonl
  regression_failures.jsonl
  latency_summary.json
  summary.md
  decision.md
```

### Exit Decisions

```text
rf2_answer_gold_pass
rf2_answer_gold_needs_parser_work
rf2_answer_gold_needs_retrieval_work
rf2_answer_gold_needs_evidence_filter_work
rf2_answer_gold_reject_candidate
invalid_run
```

## WP5 - Exact, Validity, Hygiene, and Regression Gates

### Goal

Ensure RF2 changes do not degrade legal safety anchors.

### Gates To Run

Existing:

```text
python -m traffic_eval.gates.framework_scenario_answer_preflight_gate --ci
python -m traffic_eval.gates.framework_scenario_answer_real_corpus_gate --ci
python -m pytest tests/test_bm25_location_locked_canary_gate.py tests/test_bm25_validity_answer_hygiene_gate.py -q
```

New RF2 gates:

```text
python -m traffic_eval.gates.rf2_gold_integrity_gate --ci
python -m traffic_eval.gates.rf2_owner_review_gate --ci
python -m traffic_eval.gates.rf2_issue_evidence_gate --ci
python -m traffic_eval.gates.rf2_scenario_answer_gold_gate --ci
python -m traffic_eval.gates.rf2_regression_gate --ci
```

`rf2_regression_gate` aggregates exact/validity/hygiene/fallback checks and
blocks any decision that tries to hide a critical fail behind overall averages.

### Hard Gates

```text
exact citation regression = 0
wrong top-1 exact citation = 0
ambiguous citation unsafe guess = 0
validity regression = 0
future/effective-date error = 0
answer hygiene leak = 0
redaction violations = 0
unsupported issue answer = 0
cross-issue citation = 0
fallback/refusal regression = 0
runtime errors = 0
p95 latency within threshold
```

Suggested latency threshold:

```text
candidate p95 <= max(500 ms, control p95 * 1.5)
candidate p95 by issue_count <= approved budget per bucket
```

The threshold may be changed only before the official run, and the chosen value
must be recorded in the RF2 decision artifact.

### Artifacts

```text
data/laws/eval/rf2/regression/
  report.json
  metrics.json
  exact_citation_failures.jsonl
  validity_failures.jsonl
  hygiene_failures.jsonl
  fallback_failures.jsonl
  latency_failures.jsonl
  redaction_scan.json
  summary.md
  decision.md
```

### Exit Gate

```text
rf2_regression_pass
```

## WP6 - Decision

### Goal

Make an explicit decision after RF2, without silently turning evaluation into a
release.

Allowed decisions:

```text
keep_experimental
prepare_canary_package
reject_framework_candidate
invalid_run
```

### Default Decision

Default is:

```text
keep_experimental
```

The campaign moves away from default only with evidence.

### keep_experimental

Choose when:

- fewer than 50 frozen owner-approved cases;
- strict issue-level evidence filtering is not shadow-pass;
- candidate only passes overall aggregate but fails a critical group;
- exact/validity/hygiene/fallback regression exists;
- owner approval is missing;
- latency is over budget;
- rollback rehearsal is missing.

### prepare_canary_package

This still does not start canary. It only means the artifacts are strong enough
to prepare a separate release/canary campaign.

Required:

```text
rf2_gold_integrity_pass
rf2_owner_review_pass
rf2_issue_evidence_shadow_pass
rf2_answer_gold_pass
rf2_regression_pass
frozen owner-approved cases >= 50
critical violations = 0
candidate >= control by critical group
meaningful scenario-group margin achieved where control is not already high
latency within approved threshold
rollback rehearsal plan written
owner approval recorded
feature flag remains default false
```

### reject_framework_candidate

Choose when:

- exact citation or validity critical errors appear on frozen set;
- unsupported legal claims or cross-issue citations appear;
- after two hardening rounds candidate still does not improve scenario groups
  over `bm25_safe_router`;
- strict issue filtering causes unacceptable false negatives;
- complexity is not justified by measurable legal-answer improvement.

## 12. Debug and Triage Taxonomy

Every failure must have one primary bucket:

```text
gold_schema_invalid
gold_source_missing
gold_review_missing
split_leakage
parser_missed_vehicle
parser_missed_action
parser_wrong_exception_scope
exact_citation_not_bypassed
ambiguous_citation_unsafe_guess
validity_regression
retrieval_wrong_doc
retrieval_wrong_article
retrieval_wrong_clause_or_point
per_issue_merge_error
wrong_issue_citation
unsupported_issue_answer
source_verification_failure
answer_unsupported_claim
answer_forbidden_claim
answer_overstated_penalty
answer_wrong_role_scope
answer_wrong_effective_date
fallback_regression
refusal_regression
latency_regression
telemetry_redaction_failure
runtime_exception
fixture_or_gold_error
```

Failure row shape:

```json
{
  "case_id": "...",
  "intent_group_id": "...",
  "split": "validation",
  "taxonomy_group": "multi_issue_cross_article",
  "query_sha256": "...",
  "variant": "framework_scenario_candidate",
  "issue_id": "issue_1",
  "answer_unit_id": "unit_1",
  "primary_failure_category": "wrong_issue_citation",
  "secondary_categories": [],
  "expected_sanitized": {},
  "actual_sanitized": {},
  "retrieved_chunk_ids": [],
  "cited_chunk_ids": [],
  "source_verified": false,
  "suggested_owner": "gold|parser|retriever|evidence|answer|eval",
  "rerun_required": false
}
```

## 13. Test Matrix

### Unit Tests

```text
tests/test_answer_generation.py
tests/test_framework_scenario_candidate.py
tests/test_retriever_runtime.py
tests/test_traffic_rag_runtime_api.py
tests/test_situation_parser.py
tests/test_query_decomposer.py
```

Required additions:

- answer unit to issue mapping;
- issue expected citation validation;
- shared chunk policy;
- forbidden citation rejection;
- strict filter shadow output;
- false-negative triage;
- no raw query/gold label leak.

### Gate Tests

```text
tests/test_rf2_gold_integrity_gate.py
tests/test_rf2_owner_review_gate.py
tests/test_rf2_issue_evidence_gate.py
tests/test_rf2_scenario_answer_gold_gate.py
tests/test_rf2_regression_gate.py
```

### Smoke Commands

Minimum local:

```text
python -m pytest tests/test_answer_generation.py tests/test_framework_scenario_answer_real_corpus_gate.py tests/test_framework_scenario_answer_offline_gate.py -q
python -m traffic_eval.gates.rf2_gold_integrity_gate --ci
python -m traffic_eval.gates.rf2_owner_review_gate --ci
```

Evidence:

```text
python -m traffic_eval.gates.rf2_issue_evidence_gate --ci
```

Answer:

```text
python -m traffic_eval.gates.rf2_scenario_answer_gold_gate --ci
```

Regression:

```text
python -m traffic_eval.gates.rf2_regression_gate --ci
```

Full RF2:

```text
python -m pytest tests/test_answer_generation.py tests/test_framework_scenario_answer_real_corpus_gate.py tests/test_framework_scenario_answer_offline_gate.py tests/test_framework_scenario_answer_preflight_gate.py tests/test_framework_scenario_candidate_gate.py tests/test_framework_scenario_candidate.py tests/test_retriever_runtime.py tests/test_traffic_rag_runtime_api.py tests/test_rf2_gold_integrity_gate.py tests/test_rf2_owner_review_gate.py tests/test_rf2_issue_evidence_gate.py tests/test_rf2_scenario_answer_gold_gate.py tests/test_rf2_regression_gate.py -q
python -m traffic_eval.gates.rf2_gold_integrity_gate --ci
python -m traffic_eval.gates.rf2_owner_review_gate --ci
python -m traffic_eval.gates.rf2_issue_evidence_gate --ci
python -m traffic_eval.gates.rf2_scenario_answer_gold_gate --ci
python -m traffic_eval.gates.rf2_regression_gate --ci
```

## 14. Metrics Dashboard

RF2 final report must include:

```text
gold_case_count
frozen_case_count
owner_review_pass_rate
source_review_pass_rate
critical_group_min_count
control_required_fact_recall
candidate_required_fact_recall
control_citation_recall
candidate_citation_recall
control_citation_precision
candidate_citation_precision
answer_unit_recall
issue_citation_alignment
cross_issue_citation_count
unsupported_issue_answer_count
forbidden_claim_rate
refusal_accuracy
validity_correctness
exact_citation_correctness
fallback_regression_count
redaction_violation_count
runtime_error_count
candidate_latency_p95_ms
candidate_latency_p95_by_issue_count
```

Metrics must be reported overall and by critical group.

## 15. Immediate Execution Order

Recommended order:

1. WP0: freeze RF1 baseline artifacts and hashes.
2. WP1: define RF2 gold schema extension and integrity gate.
3. WP1: draft 50-80 real-corpus cases by taxonomy group.
4. WP2: run source/legal/devil-advocate review to freeze at least 50 cases.
5. WP3: implement issue-level answer unit evaluator and strict issue shadow.
6. WP4: implement RF2 scenario answer gold gate with group metrics.
7. WP5: implement regression gate and redaction scan.
8. WP6: issue RF2 decision.
9. Only if RF2 says `prepare_canary_package`, open a separate canary campaign.

## 16. LangGraph and Graphiti Blocker

Do not open LangGraph/Graphiti during RF2 unless the work is strictly offline
documentation and cannot affect runtime/eval.

LangGraph remains blocked until:

```text
RF2 proves scenario candidate improves answer quality on owner-reviewed gold
strict issue evidence alignment passes
exact/validity regressions = 0
there is a concrete debug/orchestration need current function route cannot meet
```

Graphiti remains blocked until:

```text
RF2 proves answer/gold/evidence foundations
there is a source-verified legal relation schema
graph facts cannot override exact citation or validity lock
offline graph benchmark exists
```

Canary remains blocked until:

```text
RF2 prepare_canary_package decision
owner approval
feature flag default false
rollback rehearsal pass
separate release/canary plan
```

## 17. Final Rule

RF2 should answer the boring but decisive question first:

```text
With larger reviewed real-corpus gold and per-issue evidence checks, is the
framework route legally better than BM25 safe routing?
```

If yes, prepare a later canary package.

If no, keep or reject the experimental route.

Do not add orchestration before the evidence says the route deserves it.
