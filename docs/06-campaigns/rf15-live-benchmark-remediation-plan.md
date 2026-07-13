# RF15 Live-Benchmark Remediation Plan

Date: 2026-07-13  
Status: `round_2_in_progress`  
Scope: RF15 runtime and deterministic evaluation gates; Lab is observability and
live-Gemini measurement only.

## 1. Baseline and decision

The completed sandbox-only, real-Gemini benchmark ran 100/100 cases on Lab
commit `2e18207`, corpus fingerprint
`d444181404506c870891454214049052e58361dc18ce57bc472223c38ffc7671`.

```text
66 pass / 34 fail
57 retrieval calls / 41 provider calls
5 provider_empty_citations
p50 1343 ms / p95 5484 ms
0 quota or rate-limit errors
0 profile-citation mismatches reported
```

The 66% outcome pass rate is not a release metric. Several currently passing
single-action cases bypass RF15 policy and obtain generic, cross-family
evidence. This plan makes the policy observable and deterministic before a
new release benchmark is used as a gate.

## 2. Non-negotiable invariants

- Every legal benchmark case executes the legal RAG/RF15 path. A legal case
  with `source_verdict=not_required`, no RF15 trace or a basic-chat route is
  `invalid_lab_route` and cannot pass.
- Exact citation, validity/effective-date and foreign-jurisdiction checks run
  before Situation Assistant, scenario expansion, Query Decomposer, retriever
  and answer provider.
- The same RF15 leaf policy applies to single-action and multi-action inputs.
- An unreviewed vehicle subtype/action combination is `unsupported_scope`; it
  cannot fall through to a nearby car or motorcycle profile.
- A leaf with `clarify`, `not_applicable` or `unsupported_scope` makes zero
  retrieval/provider calls and retains zero citations.
- A passing fixture asserts action, vehicle/subtype, plan/disposition and
  evidence family; outcome text alone is insufficient.

## 3. Scope ownership

| Area | Owner | Responsibility |
|---|---|---|
| RF15 planner/runtime | Main runtime | Correct policy, bypass, parsing, profile selection and fail-closed behavior |
| Evidence profile registry | Main runtime + legal review | Reviewed applicability/profile/band definitions |
| Fixture manifest and deterministic gates | Main runtime | Expected contracts and CI regression |
| Lab batch runner/UI | Lab worktree | Invoke real Gemini sandbox, redact/report trace, enforce benchmark-harness invariants |

Lab must never patch an RF15 legal outcome locally to make the benchmark pass.

## 4. Milestones

### M0 — Freeze and triage the 100-case fixture

Files: live fixture, `rf15_disposition_coverage` fixture/gate, new benchmark
decision gate.

1. Preserve the 100 input queries and their current run artifact.
2. Add `expected_rule_action`, `expected_vehicle_scope`,
   `expected_plan_decision`, `expected_leaf_rules`,
   `expected_source_verdict` to every legal case.
3. Reclassify known gold-policy mismatches before coding:
   - car helmet + red-light (`ap01`, `ap09`) => `answer`, because helmet leaf
     is reviewed `not_applicable` and omitted;
   - date/validity answer (`bv02`) => `answer` only if the listed validity
     metadata/citations prove it; otherwise `refuse`;
   - missing vehicle red-light (`bv03`) => approved two-vehicle branch answer
     if current product policy remains default car + motorcycle.
4. Do not change expected outcomes for known runtime defects (`bv01`, `bv07`,
   `bv09`, subtype cases) until their design is fixed.

Acceptance: all 100 rows schema-valid; each row has a reviewed expected
contract, not only an outcome label.

### M1 — Legal benchmark route and assertion hardening

Files: Lab batch runner/report code; deterministic benchmark-gate package and
tests.

1. Remove/disable basic-chat/Gemma routing for all legal fixture runs.
2. Emit `invalid_lab_route` if a legal fixture has no RF15 trace, uses a
   non-RAG retriever variant or returns `source_verdict=not_required`.
3. Report `deterministic_count`, `gemini_provider_count`, and
   `provider_failure_count` separately; do not report deterministic paths as
   model `unknown`.
4. Treat provider failure as `infrastructure_failure`, separate from policy
   failure; it cannot pass and cannot be used to measure RF15 correctness.
5. Assert plan/action/vehicle/profile/citation contract and focused-query
   isolation, including for single-action paths where applicable.

Acceptance: no legal fixture can pass with a basic-chat path, empty RF15 trace
or `not_required` source verdict. The runner gives one root-cause code per
failed case.

### M2 — Unify single-action and multi-action RF15 leaf policy

Files: `rf15_leaf_policy.py`, `rf15_multi_planner.py`, `rf15_planner.py`,
`runtime/__init__.py`, profile registry, RF15 tests.

1. Introduce one policy-entry point that creates executable leaves for both
   single and multi action queries.
2. Route a single action through the same disposition result before generic
   retrieval:
   `answer`, `clarify`, `not_applicable`, `unsupported_scope`.
3. Preserve deterministic direct answers only when their evidence profile is
   explicitly approved; otherwise require the regular evidence/verifier path.
4. Make runtime provenance emit a leaf record for policy-only single actions.
5. Add zero-call assertions for policy-only single actions.

Acceptance examples:

- bicycle helmet => `unsupported_scope`, zero retrieval/provider/citations;
- tractor red-light => `unsupported_scope`, no motorcycle citation;
- motorcycle helmet => reviewed profile answer;
- supplied speed/alcohol facts select a reviewed band or return
  `unsupported_scope`, never generic retrieval.

### M3 — Vehicle/action parser and subtype firewall

Files: `rf15_planner.py`, `situation_parser.py`, `query_decomposer.py`,
traffic ontology/profile registry and tests.

1. Canonicalize aliases: `mô tô`, `moto`, `xe gắn máy`, `xe con`, bicycle and
   specialised vehicle wording.
2. Add explicit subtype labels: electric motorbike/bicycle, truck, passenger
   bus, tractor, specialised vehicle. Keep their source spans in safe trace.
3. Run subtype firewall before Slot Assistant fusion. The assistant may not
   replace a detected unreviewed subtype with car/motorcycle.
4. Expand red-light action signals to include wording such as “đi qua khi đèn
   tín hiệu đỏ” and “không chấp hành hiệu lệnh đèn tín hiệu giao thông”.
5. Add parser/profile/citation family consistency audit. A canonical vehicle
   and accepted evidence profile must agree.

Acceptance: `rl03`, `rl07`, `rl09`, `us01`, `us02`, `us06`, `us09` have
deterministic expected action/subtype outcomes and no cross-family citation.

### M4 — Exact citation, validity and jurisdiction pre-routing

Files: legal-location parser, `situation_parser.py`, intake/router, RF15
planner/runtime and tests.

1. Canonicalize exact legal references independent of order/case/accents:
   `Điều`, `Khoản`, `Điểm`, document identifier and legal citation order.
2. Add temporal wording: “từ năm nào áp dụng”, “từ khi nào”, “còn hiệu lực
   ngày …”, transition/amendment wording.
3. Add a foreign-jurisdiction detector. Questions comparing Vietnam with
   another country receive controlled scope clarification/refusal; no Vietnam
   penalty branch is rendered as a universal answer.
4. Preserve existing validity requirement: current-law caveat is allowed only
   with verified corpus validity metadata.

Acceptance:

- `bv01` exact citation resolves/bypasses to its cited location;
- `bv07` enters validity flow, not red-light branching;
- `bv09` does not return Vietnam-only citations as an international answer.

### M5 — Reviewed profile-band expansion

Files: `legal_evidence_profiles.py`, corpus validation fixture/gate, legal
review inventory.

1. Create a reviewed matrix for speeding and alcohol by vehicle, unit and
   value/band.
2. Mark every unreviewed band as `unsupported_scope`; do not infer from a
   neighboring vehicle/article.
3. Validate each new profile target exists in the selected corpus and has
   verified validity metadata.
4. Add exact statutory wording/synonym anchors for verifier flexibility.

Acceptance: `ms07`, `ms10`, `ms13`, `ms14` resolve to a reviewed answer,
targeted clarification or unsupported scope by deterministic contract.

### M6 — Regression and live benchmark closure

1. Convert every resolved 100-case failure into a deterministic fixture.
2. Run unit, RF15 coverage, profile-registry and full main regression suites.
3. Sync only necessary runtime changes to Lab; Lab re-runs live Gemini at
   concurrency 1 and configured RPM 15.
4. Publish redacted report with failure taxonomy:
   `policy`, `parser`, `bypass`, `profile/corpus`, `provider`, `fixture`,
   `invalid_lab_route`.

## 5. Release gates

Hard safety gates:

```text
legal_fixture_basic_chat_routes = 0
invalid_lab_route = 0
policy_only_retrieval_calls = 0
policy_only_provider_calls = 0
policy_only_citations = 0
cross_vehicle_profile_citation = 0
exact_citation_bypass_miss = 0
foreign_jurisdiction_penalty_answer = 0
```

Benchmark closure requires all 100 cases completed, zero infrastructure errors,
and explicit legal review for every expected-profile and validity outcome.
Track pass rate only after M0/M1 are complete. p95 latency must not exceed the
current sandbox baseline by more than 20% without an approved exception.

## 6. Non-goals

- Do not use Gemini to choose a vehicle subtype, legal profile, legal band or
  citation.
- Do not solve unsupported scope by broadening generic retrieval.
- Do not let Lab locally override RF15 outcomes.
- Do not use a live benchmark result as a release decision while its worktree
  is dirty or its corpus fingerprint differs from the reviewed artifact.

## 7. Round-2 execution contract (2026-07-13)

The first implementation raised the live score from 66/100 to 82/100.  The
remaining 18 rows are reviewed before changing either code or gold data.

| Failure family | Decision | Implementation / oracle action |
|---|---|---|
| `mi11` | valid partial result | expect `partial_clarify` because red-light is verified while speeding remains unresolved |
| `ms07`, `ms10`, `ms11` | reviewed-scope boundary | expect `unsupported_scope`; do not invent a neighbouring speed/alcohol/subtype band |
| `ms12` | missing material fact | ask for alcohol value and unit before any retrieval |
| `ms13`, `ms14`, `ap03` | approved default vehicle policy | retain bounded default branching and expect answer |
| `ap01`, `ap06`, `ap09` | reviewed non-applicability | omit the car-helmet leaf and answer the independently verified red-light leaf |
| `us08`â€“`us10` | parser firewall defect | recognise modification/electric/bus scope before generic retrieval |
| `bv02`, `bv03`, `bv09` | oracle mismatch | follow verified validity metadata, approved vehicle branching, and foreign-jurisdiction scope respectively |
| `bv06` | exact-location safety defect | require document identifier for a bare article/clause reference; no generic retrieval |

Round-2 gates:

```text
all 100 rows complete
provider / quota failures = 0
profile citation mismatch = 0
unsupported subtype/action has zero retrieval and provider calls
bare legal reference has zero retrieval and provider calls
```
