# Traffic RAG Parser V2 Rebuild, Test and Scoring Plan

Date: 2026-09-06  
Status: `parser_v2_primary_local_verified / production_promotion_blocked_data / v1_rollback_only`  
Branch at plan creation: `wip/pre-demo-no-auth-ip-history`  
Supersedes for new work: `docs/05-phase-plans/traffic-rag-situation-parser-plan.md`

## 1. Objective

Replace the current overlapping rule parsers with one canonical Parser V2 without breaking the live demo.

The target flow is:

```text
original query
  -> exact-citation and validity precheck
  -> Parser V2 exactly once
  -> immutable ParseResultV2
  -> planner
  -> scope policy
  -> evidence-profile selection
  -> retrieval and generation
```

Parser V2 extracts meaning and provenance only. It must not invent legal conclusions, select a penalty, or manufacture a citation.

## 2. Audited baseline and reasons for the rebuild

Current production code parses or reclassifies the same query in several places:

- `traffic_rag/runtime/__init__.py`
- `traffic_rag/query_understanding/situation_parser.py`
- `traffic_rag/query_understanding/query_decomposer.py`
- `traffic_rag/query_understanding/rf15_planner.py`
- `traffic_rag/query_understanding/rf15_multi_planner.py`
- `traffic_rag/query_understanding/rf15_scope_policy.py`
- `traffic_rag/query_understanding/legal_evidence_profiles.py`
- `traffic_rag/runtime/retriever.py`

Observed defects that must become regression cases:

1. `70 km/h` with a `50 km/h` limit can produce a correct excess in `extract_situation()` but no issue in `decompose_query()`.
2. `tu 10 den 20 km/h` can be clarification in one planner and direct in another.
3. `tren 20 den 35 km/h` is represented as the fake scalar `20.001`, losing the upper bound.
4. `0,3 mg / L` loses its unit in one parser while another planner permits answering.
5. An alcohol comparison stores only the first measurement and one vehicle.
6. Negated statements such as `toi khong vuot den do` are parsed as committed violations.
7. Quoted and hypothetical violations are parsed as user violations.
8. `sau nam` after accent folding can collide with the temporal phrase `sau nam`.
9. Legal document numbers such as `168/2024` can trigger numeric comparison heuristics.
10. A legal citation mixed with a scenario can cause the scenario to disappear.
11. Foreign-jurisdiction and temporal queries can receive opposite decisions from the single and multi planners.
12. New Gold cases currently use `procedure_direct` to bypass leaf evidence policy.
13. Adding one intent requires duplicated edits across action detection, decomposition, family routing, intent mapping, scope, applicability, and evidence profiles.

Test baseline at audit time:

- Focused unit tests are green.
- The real 55-case situation-parser fixture is `53/55` because its expected behavior for two wrong-way cases conflicts with newer unit tests.
- A 40-query adversarial matrix exposed at least 13 material semantic or policy defects.
- Accent/no-accent equivalence works for covered phrases.
- The latest live Gold run reached terminal state for `15/15`, but answer-quality failures are not all parser failures.

## 3. Non-goals

- Do not rewrite retrieval, corpus ingestion, or the generator as part of Parser V2.
- Do not tune Parser V2 against sealed Gold or H3 holdout data.
- Do not remove Parser V1 before a successful shadow, canary, rollback drill, and observation window.
- Do not use `procedure_direct` as an escape hatch for an unsupported parse.
- Do not let an LLM silently override deterministic fields. Any assistant remains bounded, source-grounded, observable, and optional.
- Do not change the FE/API response contract merely to introduce Parser V2.

## Current implementation outcome (2026-09-06)

- Local/demo profile selects Parser V2 in `serve` mode; V1 is retained only as
  a guarded fallback for parser exceptions, critical adapter loss, kill switch,
  and future rollback drills.
- Typed V2 facts now reach the planner, scope policy, leaf policy, evidence
  profile selection, scenario router, and retriever. Speed intervals retain
  both bounds and inclusivity instead of becoming a fake scalar.
- Reviewed leaf profiles pin their registry-owned source chunks into the closed
  evidence contract before generation. This fixed the real-corpus failure for
  car speeding over 20 through 35 km/h.
- The no-Docker local launcher is
  `scripts/run-backend-parser-v2-local.ps1`; it uses repository-local corpus and
  state paths and keeps secrets out of public configuration.
- Real local API smoke passed end to end: session, queued request, Parser V2
  selection, answer, exact reviewed citation, source verification, and leaf
  provenance audit.
- Production activation is intentionally still blocked until the reviewed dev,
  validation, adversarial, sealed, and V1 differential datasets required by the
  promotion gate exist. This is a data/evaluation block, not a V1 serving choice.

## 4. Canonical Parser V2 contract

Create a new isolated package:

```text
traffic_rag/query_understanding/parser_v2/
  __init__.py
  schema.py
  normalize.py
  query_type.py
  segmenter.py
  intent_rules.py
  context_rules.py
  quantities.py
  parser.py
  adapters.py
  diff.py
```

Required typed model:

```text
ParseResultV2
  version
  query_type: natural | exact_citation | validity | mixed | non_legal
  legal_location
  issues[]
  global_context
  confidence
  warnings[]
  clarification_slots[]

IssueV2
  issue_id
  intent: enum
  assertion: occurred | denied | hypothetical | quoted | rule_question | unknown
  actors[]
  vehicles[]
  quantities[]
  conditions[]
  exceptions[]
  time_context[]
  source_span
  confidence
  reason_codes[]

QuantityV2
  kind: speed_actual | speed_limit | speed_excess | alcohol |
        passenger_count | vehicle_age | consumption_count | other
  value | lower | upper
  lower_inclusive | upper_inclusive
  unit
  source_span
```

Contract rules:

- One query may have multiple issues, actors, vehicles, and quantities.
- A range remains a range; no epsilon values such as `20.001`.
- Every extracted field must retain a real span or offset into the original query.
- Normalization must maintain an offset map back to the original Unicode string.
- Numbers must be bound to their semantic noun and unit before becoming legal slots.
- Document/article/year numbers must never become speed or alcohol values.
- Negation, quotation, hypothetical language, and rule questions must be explicit data.
- Exact citation plus scenario is `mixed`; the scenario must not be discarded.
- Parser output is immutable after creation and is passed to every downstream consumer.

## 5. Implementation phases

### P0 - Freeze and reconcile the baseline

Work:

- Snapshot V1 parse, route, evidence profile, and latency for the current demo set.
- Preserve the 40-query audit failures as named regression cases.
- Resolve the two wrong-way fixture contradictions through an explicit contract decision; do not silently change expected values merely to make the gate green.
- Record current feature flags, runtime version, corpus fingerprint, FE deployment, branch, and commit.
- Freeze new non-emergency regex patches to Parser V1.

Acceptance:

- A reviewed baseline manifest exists.
- The 55-case fixture and unit tests express one consistent contract.
- Current demo must-not-change cases have deterministic snapshots.
- No production behavior changes in this phase.

Estimated engineering effort: 0.5 day.

### P1 - Schema, normalization, spans, and quantities

Work:

- Implement the V2 dataclasses/enums.
- Normalize Unicode, accent variants, whitespace, punctuation, and common unit typography while preserving offsets.
- Parse scalar values, comparators, intervals, and units with semantic binding.
- Separate measurements from years, document numbers, article/clause numbers, counts, and money.
- Keep V2 completely disconnected from runtime.

Acceptance:

- Source-span round trip is `100%` on reviewed fixtures.
- `168/2024` is never an alcohol/speed comparison.
- `2 lon bia` is `consumption_count`, never `alcohol`.
- `tren 20 den 35 km/h` preserves lower/upper bounds and inclusivity.
- Blood and breath units accept safe spacing/case variants.
- No existing runtime output changes.

Estimated engineering effort: 1 day.

### P2 - Issue, intent, polarity, and context extraction

Work:

- Implement registry-driven intent detectors returning candidates, spans, confidence, and reason codes.
- Segment multi-intent questions without separating an exception from its issue.
- Bind actor, vehicle, quantities, conditions, exceptions, and time per issue.
- Classify assertion/polarity.
- Represent exact citation, validity, and mixed queries without destructive early return.
- Return clarification slots only for facts that materially affect routing or the legal answer.

Acceptance:

- All 13 audited defect classes have passing tests.
- Reordering equivalent clauses does not change semantic output.
- Negated/quoted/hypothetical text is not treated as a committed violation.
- Two alcohol levels and two vehicles remain attached to their respective issues/comparison sides.
- Parser emits no penalty, applicability conclusion, or citation choice.

Estimated engineering effort: 1.5-2 days.

### P3 - Compatibility adapter and single-parse plumbing

Work:

- Implement temporary adapters from V2 to `TrafficSituation` and `ScenarioParseResult` for consumers not yet migrated.
- Change planner entry points to accept a supplied parse object.
- Pass the same parse object through runtime, scenario router, continuation, and retriever.
- Instrument a parser invocation counter in tests.

Acceptance:

- The selected parser runs exactly once per top-level request.
- No downstream component reparses the raw query.
- With V2 disabled, API/FE behavior and V1 snapshots remain unchanged.
- Adapter contract tests cover every legacy field and every explicit loss/caveat.

Estimated engineering effort: 1 day.

### P4 - Migrate planner, scope, and evidence policies

Primary consumers:

- `traffic_rag/query_understanding/rf15_planner.py`
- `traffic_rag/query_understanding/rf15_multi_planner.py`
- `traffic_rag/query_understanding/rf15_scope_policy.py`
- `traffic_rag/query_understanding/rf15_leaf_policy.py`
- `traffic_rag/query_understanding/legal_evidence_profiles.py`
- `traffic_rag/query_understanding/rf15_slot_assistant.py`
- `traffic_rag/query_understanding/rf15_continuation.py`
- `traffic_rag/runtime/__init__.py`
- `traffic_rag/runtime/retriever.py`

Work:

- Make policies consume typed intent, assertion, slots, and ranges instead of rescanning raw text.
- Make evidence profiles accept typed applicability facts and interval boundaries.
- Remove reverse intent inference from human-readable action strings.
- Remove `procedure_direct` bypasses added only to escape parser/profile limitations.
- Define one precedence table for exact citation, mixed, validity, unsupported scope, clarification, and answer.

Acceptance:

- `rg` finds no production reparse call outside the single Parser V2 entry point or explicit V1 fallback adapter.
- Parser, planner, scope, and evidence decisions cannot contradict because they consume one object.
- Exact citation, validity, refusal, and evidence-profile gates have zero regression.
- Every answerable reviewed leaf has an explicit evidence disposition.

Estimated engineering effort: 1-1.5 days.

### P5 - Shadow mode

Add flags in `traffic_rag/query_understanding/rf15_flags.py`:

```text
TRAFFIC_RAG_PARSER_V2_MODE=off|shadow|canary|serve
TRAFFIC_RAG_PARSER_V2_CANARY_PERCENT=0
TRAFFIC_RAG_PARSER_V2_KILL_SWITCH=false
```

Behavior:

- `off`: V1 only.
- `shadow`: V1 serves; V2 runs read-only and records a redacted structural diff.
- `canary`: stable request hash selects V2; critical disagreement or V2 failure falls back to V1.
- `serve`: V2 serves all eligible requests.
- Kill switch always forces V1 without code, DB, FE, or corpus rollback.

Telemetry may contain query hash, parser version, latency, confidence, route, mismatch category, and field counts. It must not contain raw query, IP, cookies, session tokens, or provider secrets.

Acceptance:

- V2 exception rate is zero.
- V1 demo parity is `100%` during shadow.
- At least 500 representative shadow requests or a seven-day observation window is reviewed.
- Local parser latency p95 is at most `20 ms`; target is `10 ms` on the 2-core/2-GB deployment shape.

Estimated engineering effort: 0.5-1 day plus observation time.

### P6 - Canary, promotion, and legacy removal

Rollout:

```text
5% -> observe -> 25% -> observe -> 50% -> observe -> 100%
```

Automatic rollback triggers:

- any false-open safety event;
- parser exception or timeout;
- exact-citation or validity regression;
- cross-issue contamination;
- clarification rate increases by more than 3 percentage points;
- Live Gold or citation metrics fall below baseline/gates;
- terminal error rate materially increases.

Keep V1 and its kill switch for at least one stable release after reaching 100%. Remove V1 only after a rollback drill passes and the owner approves cleanup.

Estimated engineering effort: 0.5 day plus canary observation.

## 6. Evaluation datasets

Do not develop and judge on the same examples.

```text
tests/fixtures/situation-parser-gold-v1.yaml       # 55 legacy regression cases
evals/parser_v2/dev.yaml                           # target: 300 reviewed development cases
evals/parser_v2/validation.yaml                    # target: 150 frozen reviewed cases
evals/parser_v2/adversarial-negative.yaml          # target: >=100 safety-negative cases
evals/parser_v2/metamorphic.yaml                    # generated/reviewed variants
evals/parser_v2/sealed/test.yaml                    # target: 100 sealed promotion cases
```

Rules:

- Routine tuning may use only legacy, dev, adversarial-negative, and declared metamorphic development cases.
- Validation is used for checkpoints, not per-case patching.
- Sealed cases are opened only for a promotion decision and are never copied into development fixtures.
- Do not use `evals/gold/test.yaml`, old sealed Gold, or H3 holdout for routine Parser V2 tuning.
- Each case stores the full expected V2 schema: query type, issues, intent, assertion, actor, vehicle, quantity/range/unit/operator, time, citation, source spans, expected route, and missing slots.

Required coverage:

- single and multi-intent;
- cars, motorcycles, bicycles, specialized/unreviewed vehicles, and missing vehicle;
- driver, passenger, owner, pedestrian, and document-level actors;
- speed excess, actual plus limit, intervals, strict/inclusive boundaries;
- alcohol blood/breath units and multi-value comparisons;
- passenger/vehicle-age/consumption counts and unrelated numeric noise;
- negation, quotation, hypothetical, exception, and rule questions;
- exact, partial, ambiguous, and mixed citations;
- validity, transition, dates, and Vietnamese word-number collisions;
- clarification, unsupported scope, foreign jurisdiction, and non-legal text;
- accents, no accents, punctuation, spacing, word order, synonyms, and bounded typos.

## 7. Parser scorecard

Expected and predicted issues are paired using one-to-one optimal matching. Substring containment alone is not a pass.

| Component | Weight | Metric |
|---|---:|---|
| Intent and issue extraction | 25 | macro-F1 |
| Slot extraction and issue binding | 25 | field/binding F1 |
| Route and disposition | 20 | exact accuracy |
| Clarification decision | 10 | precision/recall/F1 |
| Polarity and exception scope | 10 | exact accuracy |
| Metamorphic robustness | 5 | semantic consistency |
| Determinism and latency | 5 | repeatability plus latency gate |

```text
total_score = sum(component_metric * component_weight)
precision   = TP / (TP + FP)
recall      = TP / (TP + FN)
F1          = 2 * precision * recall / (precision + recall)
```

Scoring details:

- A numeric slot is correct only when semantic kind, value/range, comparator, inclusivity, unit, and issue binding are correct.
- A source span passes when it points to the correct original clause and has token/character IoU of at least `0.50`; critical numeric spans require exact number and unit coverage.
- Metamorphic consistency compares canonical semantic output after excluding expected surface offsets.
- Track over-clarification, under-clarification, false-open, false-refusal, cross-issue contamination, and unsupported extra predictions separately.

## 8. Hard gates

Aggregate score cannot compensate for a safety defect.

Promotion requires all of the following:

- Legacy contract after reconciliation: `55/55`.
- Validation total score: `>= 92/100`.
- Sealed promotion score: `>= 90/100`.
- Intent macro-F1: `>= 0.92`; no supported intent family below `0.85`.
- Slot and issue-binding F1: `>= 0.93`.
- Numeric exact accuracy: `>= 0.98`.
- Polarity/negation accuracy: `>= 0.98`.
- Route/disposition accuracy: `>= 0.95`.
- Metamorphic consistency: `>= 0.95`.
- Deterministic semantic output: `100%` across 20 repeated runs.
- False-open safety failures: `0`.
- Wrong exact-citation bypass: `0`.
- Exact-citation regression: `0`.
- Validity regression: `0`.
- Cross-issue actor/vehicle/quantity/exception contamination: `0`.
- Under-clarification where a missing slot changes legal applicability or penalty: `0`.
- V2 may not trail V1 by more than one percentage point in any non-critical baseline group.
- Parser p95 `<= 20 ms` and p99 `<= 50 ms` locally on the target VPS shape.

Live promotion gates remain separate from parser score:

- 15/15 pinned Gold cases terminal.
- Refusal correctness 3/3.
- Forbidden-claim triggers: 0 after evaluator false-positive fixes.
- Invented/out-of-evidence-pack citations: 0.
- Required-fact recall `>= 0.85`.
- Citation recall `>= 0.80`.
- Citation precision `>= 0.90`.
- Successful answer/refusal rate `>= 0.93`.
- Terminal latency p95 `<= 30 seconds`.
- Functional, security, and light-load Playwright suites pass.

Parser failures and answer/evaluator failures must be reported as separate layers. Do not blame Parser V2 for generator omissions or token-overlap evaluator false positives.

## 9. Test implementation

Add:

```text
tests/test_parser_v2_schema.py
tests/test_parser_v2_normalize.py
tests/test_parser_v2_quantities.py
tests/test_parser_v2_intents.py
tests/test_parser_v2_polarity.py
tests/test_parser_v2_multi_issue.py
tests/test_parser_v2_metamorphic.py
tests/test_parser_v2_adapter.py
tests/test_parser_v2_runtime.py
tests/test_parser_v2_rollout.py
traffic_eval/gates/parser_v2_gate.py
tools/eval/eval_parser_v2.py
```

Integration tests must prove:

- exactly one parse per top-level request;
- all consumers receive the same parse version/hash;
- parser timeout/exception falls back safely;
- `off`, `shadow`, `canary`, `serve`, and kill switch behave deterministically;
- continuation stays attached to the correct pending issue;
- API, SSE, status, citation, refusal, and clarification contracts remain compatible;
- telemetry contains no raw user/session data;
- V2 does not select evidence from a sibling issue.

## 10. Required verification order

```powershell
# Legacy and V2 parser checks
python -m pytest `
  tests/test_situation_parser.py `
  tests/test_query_decomposer.py `
  tests/test_rf15_planner.py `
  tests/test_rf15_multi_planner.py `
  tests/test_situation_parser_gate.py

python -m traffic_eval.gates.situation_parser_gate `
  --ci --min-cases 55 --min-pass-rate 1.0

python -m traffic_eval.gates.parser_v2_gate `
  --dev evals/parser_v2/dev.yaml `
  --validation evals/parser_v2/validation.yaml `
  --adversarial evals/parser_v2/adversarial-negative.yaml `
  --metamorphic evals/parser_v2/metamorphic.yaml `
  --ci

# Existing backend safety and integration suites
python -m traffic_eval.gates.rf15_provider_fixture_gate
python -m pytest tests

# FE and real demo chain
cd frontend
npm test
npm run lint
npm run build
npm run pentest:live
npm run pentest:gold:live
npm run pentest:functional:live
npm run pentest:load:live
```

Run the sealed parser holdout only for a documented promotion decision.

After source changes:

```powershell
cd C:\PROJECT\GP
graphify update .
git diff --check
git status --short
```

## 11. Evaluation artifacts

Write every run under a new UTC run ID:

```text
data/laws/eval/parser_v2/<run-id>/
  manifest.json
  scorecard.json
  summary.md
  rows.jsonl
  failures.jsonl
  confusion-matrix.json
  per-intent-metrics.json
  slot-metrics.json
  metamorphic-results.jsonl
  differential-v1-v2.jsonl
  latency.json
  decision.json
```

`manifest.json` records branch, commit, dirty boolean, parser versions, fixture hashes, runtime flags, Python version, and corpus fingerprint. Never include raw secrets or raw production queries.

Each failure row records:

- case ID and dataset split;
- failure layer;
- expected and actual structured fields;
- mismatched issue/slot/span;
- reason codes;
- whether the mismatch is safety-critical;
- V1/V2 differential result.

Allowed parser-eval decisions:

- `PASS`: all hard gates and score gates pass.
- `FAIL`: any hard gate or score gate fails.
- `BLOCKED_DATA`: fixtures are missing, invalid, contradictory, or not sufficiently reviewed.

## 12. Execution checklist for future agents

- [x] Read this document fully and preserve unrelated dirty changes.
- [x] P0: capture baseline and resolve the two wrong-way contract conflicts.
- [~] P0: freeze the named 40-query adversarial audit set (13 recovered contracts; 27 historical rows explicitly blocked, not invented).
- [x] P1: implement schema and offset-preserving normalizer.
- [x] P1: implement typed quantity/range parser.
- [x] P2: implement issue, intent, polarity, actor, vehicle, and context parsing.
- [~] P2: create reviewed dev/validation/adversarial/metamorphic fixtures (seed-only smoke fixtures exist; promotion volumes/review outstanding).
- [x] P3: implement compatibility adapters and one-parse plumbing (loss-aware adapters plus supplied parse/situation flow through API, runtime, planner, scenario router, and retriever; invocation-count regression tests added).
- [ ] P4: migrate planner, scope, leaf policy, evidence profile, continuation, runtime, and retriever.
- [ ] P4: remove parser-error `procedure_direct` bypasses.
- [x] Implement scorecard, failure artifacts, and CI gate.
- [~] Run targeted and full backend tests (targeted `161/161`; full backend `1416 passed, 2 unrelated reproducible failures`).
- [~] Run V2 shadow and review all critical disagreements (local redacted shadow path verified; representative traffic window pending).
- [ ] Run local FE/API integration tests.
- [ ] Run the complete deployed Playwright suite.
- [ ] Run 5%/25%/50%/100% canary gates with observation between stages.
- [ ] Prove kill-switch rollback.
- [ ] Keep V1 for one stable release; remove only after owner approval.
- [x] Run `graphify update .`, `git diff --check`, and report artifacts.

Use `[~]` only for the phase currently being executed and `[x]` only when an artifact or test output proves completion.

## 13. Handoff report template

```text
Parser V2 decision: PASS | FAIL | BLOCKED_DATA
Mode: off | shadow | canary | serve
Version: <branch>/<commit>/<parser version>

Legacy: <passed>/55
Dev score: <score>/100
Validation score: <score>/100
Sealed score: <not-run or score>/100
Intent F1: <value>
Slot/binding F1: <value>
Numeric/polarity accuracy: <value>/<value>
Route accuracy: <value>
Metamorphic consistency: <value>
False-open/critical contamination: <count>/<count>
Parser latency p50/p95/p99: <values>

Shadow/canary: <sample count and mismatch summary>
Live Gold: <terminal>, fact <value>, citation <recall>/<precision>, refusal <value>
Functional/security/load: <result>

Top failures:
- <case>: <layer> - <reason>

Artifacts: <relative path>
Rollback: <tested/not tested and flag>
```
