# RF15-MI — Multi-Issue Shared-Axis Legal Answer Planner

## 1. Decision

Build multi-case answers as a **shared-axis case tree**, not as a Cartesian
product of scenarios and not as an expansion of the current generic
`vehicle_law` branch.

```text
LegalAnswerPlan
  case: car
    leaf: red_light
    leaf: turn_signal
    leaf: passenger_count
  case: motorcycle
    leaf: red_light
    leaf: turn_signal
    leaf: passenger_count
```

The shared vehicle axis is created once. Every leaf retains its own query,
retrieval trace, evidence pack, citations and verifier result.

## 2. Why this is required

`query_decomposer.py` already returns multiple `LegalIssue` values with
`issue_id`, actor, vehicle, conditions, exceptions and a retrieval query.
RF15 currently plans one `TrafficSituation` before decomposition; its scenario
and audit contracts have no `issue_id`. The runtime branches the full query and
the retriever can merge chunks across issues. This is safe for one action only;
it is not proof that a citation supports the correct action in a multi-action
answer.

The planner must therefore replace broad generic branching with issue-level
policy and leaf-level provenance.

## 3. Safety invariants

- Exact legal location, enumeration and validity requests bypass RF15-MI.
- Historical/transition ambiguity fails closed unless validity evidence proves
  applicability.
- Actor, exception, road/location context and vehicle-subtype blockers are
  evaluated before a common-vehicle branch.
- A common vehicle branch is allowed only for reviewed direct-penalty issues.
- No Cartesian product. Maximum: 3 issues, 2 root cases and 6 leaves.
- If the cap is exceeded, do not drop an issue: ask the highest-impact
  clarification or return `refuse_complex_multi_issue`.
- Every legal leaf has `case_id`, `issue_id`, `query_sha256`, retrieval trace,
  citation IDs, source verdict and verifier result.
- A citation ID may appear in more than one leaf only when retrieval provenance
  exists independently for each leaf.
- A failed leaf never borrows evidence from another leaf. It is rendered as
  unavailable; no total fine is inferred unless corpus evidence supports it.
- RF11 remains limited to RF13-approved scope; normal source verification still
  applies to every legal leaf.

## 4. Contracts

```python
@dataclass(frozen=True)
class PlannedIssue:
    issue_id: str
    family: str
    mode: Literal['direct', 'branch_common_vehicle', 'clarify',
                  'procedure_direct', 'bypass', 'refuse']
    actor_slots: Mapping[str, str]
    context_slots: Mapping[str, str]
    blocking_slots: tuple[str, ...]
    retrieval_query: str | None

@dataclass(frozen=True)
class AnswerLeaf:
    case_id: str
    issue: PlannedIssue
    query_sha256: str
    retrieval_trace_id: str
    citation_ids: tuple[str, ...]
    source_verdict: str
    verifier_pass: bool

@dataclass(frozen=True)
class AnswerCase:
    case_id: str
    label: str
    axis_values: Mapping[str, str]
    issues: tuple[PlannedIssue, ...]

@dataclass(frozen=True)
class LegalAnswerPlan:
    decision: Literal['bypass', 'direct', 'branch_cases', 'clarify', 'refuse']
    cases: tuple[AnswerCase, ...]
    clarification: ClarificationRequest | None
    plan_version: str
```

## 5. Policy priority

```text
exact-location / validity bypass
→ date/transition fail-closed
→ parse-only and decompose once
→ actor / exception / road-context / subtype blockers
→ shared common-vehicle branch for direct-penalty leaves
→ procedure-direct leaves
→ leaf retrieval, evidence, verifier and composition
```

Family policy:

| Family | Examples | First material slots | Default |
|---|---|---|---|
| `direct_penalty_common_vehicle` | red light, speed, signal, lane, wrong-way | vehicle | shared car/motorcycle branch |
| `actor_first` | helmet, passenger, owner/driver, pedestrian | actor, age/relationship | clarify actor; reviewed excess-passenger with an explicit actor uses the shared vehicle axis |
| `subtype_first` | e-vehicle, truck/bus, special-use, inspection/emissions | vehicle subtype, age/use | clarify subtype |
| `location_first` | stopping, overtaking, tunnel, highway, ferry | road/location/exception | clarify context |
| `procedure_direct` | payment, lookup, registration, licence process | procedure state, actor, locality | direct guidance or bounded clarification |
| `document_bypass` | article/clause, validity, transition | legal location/as-of date | bypass/refuse |

## 6. Implementation milestones

### M0 — Authoritative planner entrypoint

Create `build_legal_answer_plan()` and route both `scenario_router` and
`ProductionRuntime.answer()` through it. Its order is bypass → parse-only →
decompose → policy. Remove duplicate independent RF15 recognition from the
runtime path. Preserve default-off and kill switch behavior.

### M1 — Contracts and shared vehicle axis

Add the contracts above under `query_understanding`. Convert only reviewed
multi-action direct penalties first. A query such as red light + no signal +
too many passengers yields two cases, each with issue leaves, never eight
combinations.

### M2 — Per-leaf retrieval and audit

Replace pre-verifier chunk merging for RF15-MI with one retrieval/evidence
operation per case/issue leaf. Add a leaf provenance audit. Top-level citations
remain a display union only; they are not audit evidence.

### M3 — Clarification selection and BE-15 continuity

Keep BE-15 one-slot-per-turn. Select the single highest-impact blocking slot:
actor/exception/location/subtype before vehicle, then numeric range. Persist
the original query plus plan version and selected issue ID in existing encrypted
pending state. Do not send a partial legal answer together with a pending
clarification in v1.

### M4 — Family rollout

Enable families in order: direct penalty common vehicle; actor-first;
subtype-first; location-first; procedure-direct. Each family remains
feature-gated and shadowed until its gate passes.

## 7. UX contract

For a shared vehicle axis:

```text
Mình tách câu hỏi thành 3 hành vi.

Đối với ô tô
1. Vượt đèn đỏ — answer + inline citations
2. Không bật xi nhan — answer + inline citations

Đối với xe máy
1. Vượt đèn đỏ — answer + inline citations
2. Không bật xi nhan — answer + inline citations
3. Chở quá số người — answer + inline citations
```

Only show an issue when applicable to its case. Do not sum penalties unless a
verified source explicitly supports aggregation. A leaf without evidence says
that evidence is insufficient for that leaf.

## 8. Evaluation and gates

Create 30 multi-issue gold cases in addition to RF15's existing fixtures:

- 10 shared-vehicle-axis cases;
- 6 actor-first cases;
- 6 exception/location-first cases;
- 4 procedure-direct cases that must not branch;
- 4 subtype/date/validity fail-closed cases.

Required assertions:

- issue count, root-case count and leaf count within caps;
- zero raw vague query reaches retriever/provider;
- every leaf has independent query/evidence/verifier provenance;
- no unsupported total fine;
- same citation is allowed only with separate leaf provenance;
- BE-15 continuation selects one blocking slot and supersedes stale state;
- exact-location/validity bypass, RF11 scope and RF13 rollback regressions pass.

Decision states:

```text
rf15_mi_contract_pass
rf15_mi_shared_axis_shadow_ready
rf15_mi_family_canary_ready
rf15_mi_keep_shadow
rf15_mi_blocked_leaf_provenance
rf15_mi_blocked_branch_explosion
rf15_mi_blocked_bypass_regression
```

## 9. Rollout

Default off → contract tests → shadow direct-penalty family → owner-approved
limited canary → family-by-family promotion. Never use RF15-MI to promote RF11
to all traffic. Retain `context_limited_caveat`, kill switch and safe-router
rollback throughout.
