# RF15 — Legal Situation Slot Engine & Branching Answer Planner

## 1. Decision and scope

RF15 will turn an incomplete Vietnamese traffic-law question into one of four
deterministic terminal actions before legal RAG:

1. `ask_clarification` — a missing or contradictory fact materially changes the legal result.
2. `branch_scenarios` — one approved, finite ambiguity can safely be answered as isolated cases.
3. `proceed_with_caveat` — no material fact is missing; a supplied request date/corpus-validity context is recorded.
4. `refuse_insufficient_source` — the required legal evidence cannot support a branch.

This is **not** a new parallel RAG stack.  The canonical integration is an RF15
planning layer that extends `traffic_rag.query_understanding` and calls the
existing BE-15 clarification state, retriever, and RF11 evidence adapter.

Do not make LangGraph the production control plane in this campaign.  The
current LangGraph code is experimental/adaptor-level rather than a live
end-to-end retrieval graph.  A thin LangGraph adapter may be added after the
deterministic service is proven, behind the existing rollout controls.

## 2. Current-state assessment

| Existing component | What it already supplies | RF15 change |
| --- | --- | --- |
| `query_understanding/situation_parser.py` | deterministic vehicle/action/condition parsing, missing fields and exact-citation bypass | enrich with typed legal slots, spans, normalisation errors and per-slot provenance |
| `query_understanding/scenario_schema.py` | parse and route contracts | add `TrafficSituation`, `SituationPlan`, scenario and audit contracts; retain compatibility adapters |
| `query_understanding/scenario_router.py` | decomposes confident cases but falls back with raw query for low confidence | intercept eligible incomplete legal queries: clarify/branch/refuse instead of passing a vague raw query to RAG |
| `intake/clarification.py` and BE-15 storage | owner-scoped encrypted multi-turn slots, TTL, idempotency and max rounds | remain the single authority for pending conversation state; map RF15 slots to its persisted state |
| `config/clarification_intents.yaml` | reviewed initial speeding/alcohol/red-light slots | version support matrix and questions; do not duplicate slot definitions without an adapter |
| RF11/RF13 runtime | deterministic evidence/citation guard and limited-scope rollout constraints | audit each branch separately; preserve `rf11_legal_location_only`, context-limited caveat and rollback |

Important existing gaps: low-confidence `scenario_router` currently sends the
original vague query to `bm25_safe_router`; alcohol parsing accepts a number
without unit; no live retrieve-per-scenario fan-out exists; and there is no
single canonical situation model shared by intake and query understanding.

## 3. Non-negotiable policy

- Exact legal-location, point/clause, enumeration and validity requests retain
  their current location-locked bypass. RF15 must not branch or create new RAG
  queries for them.
- Missing speed excess is blocking unless actual speed and applicable speed
  limit yield one non-negative, non-contradictory value.
- An alcohol number without a proven measurement unit is blocking; never branch
  `mg/L` versus `mg/100mL`.
- Missing vehicle type may branch only for a reviewed violation/support-matrix
  entry and only along a single finite axis (initially car and motorcycle).
  Ambiguous `xe điện`, truck/bus, driver/owner category, or multiple missing
  material axes must clarify.
- Date is not silently harmless. Use the injected request date only when the
  situation is current-law eligible; retain `as_of_date`, corpus release and a
  visible validity caveat. Historical/transition conflicts require validity
  evidence or clarification.
- Never use context/history as legal evidence. Only verified BE-14/RF12 context
  may enrich slots, with provenance and conflict handling.
- Every branch has an isolated retrieval result, evidence pack, citation audit
  and `source_verdict`; legal branches may never be `not_required`. A failed
  branch cannot borrow another branch's citations.
- Preserve RF13 invariants: do not enable RF11 for all traffic, do not remove
  `context_limited_caveat`, retain feature-default-off, canary, kill switch and
  `bm25_safe_router` rollback.

## 4. Architecture target

```text
request + verified context
  -> exact-location/validity bypass
  -> deterministic extract + normalize
  -> optional structured-Gemini enrichment (flagged; never authoritative)
  -> SituationPlan {clarify | branch | proceed | refuse}
  -> BE-15 pending state OR bounded scenario fan-out
  -> deterministic query per scenario
  -> existing retrieval -> scoped RF11 evidence/citation audit per scenario
  -> compose grouped answer + caveats + trace-safe audit metadata
```

Use the existing dataclass style initially. Before adding Pydantic, LangGraph,
Instructor or Guardrails, make an explicit dependency decision: none is
currently declared in `pyproject.toml`. Pydantic/Gemini structured output is
optional validation/enrichment, not a replacement for deterministic parsing or
legal verification.

## 5. Work breakdown

### RF15.0 — Contracts, ontology and feature gate

1. Split the current parser/decomposer contract before adding RF15: the
   Situation Parser must parse only, and Query Decomposer must run only after a
   scenario is approved. No missing-slot or vague legal query may reach Query
   Decomposer, retriever, or provider as its original text.
2. Add a versioned RF15 schema in `traffic_rag/query_understanding` (or a thin
   `traffic_rag/situation` facade that imports it) for:
   - `TrafficSituation`, individual `SlotValue` (value, unit, source span,
     extractor, confidence and normalisation error), `SituationPlan`,
     `Scenario`, and `SituationAudit`.
3. Define reviewed support matrices by violation, vehicle class, required slots,
   branchable axes, date policy and canonical query template. Do not encode a
   deceptively exhaustive vehicle enum; retain unknown and hierarchy.
4. Add `RF15Flags`: disabled by default, shadow/canary controls, max scenarios
   (2 initially), fan-out concurrency/timeout, and a kill switch that returns
   to BE-15 plus the existing safe router.
5. Define safe trace fields: hashes, versions, counts and decisions only; no raw
   question, slot value or Gemini payload.

### RF15.1 — Extraction and normalisation

1. Extend deterministic parsing first: Vietnamese/diacriticless aliases,
   decimal comma, `km/h` variants, range/comparator wording, `mg/L` versus
   `mg/100mL`, vehicle hierarchy and explicit date phrases.
2. Derive `speed_excess_kmh = actual_speed_kmh - speed_limit_kmh` only with
   compatible units; reject negative values and flag mismatch with an explicit
   excess value.
3. Record raw source spans and confidence per slot, not one global confidence.
4. Add optional Gemini structured extraction only behind a provider/feature
   flag, quota budget and deterministic conflict rule. Validate output against
   the RF15 contract; deterministic evidence wins on conflict and provider
   failure falls back safely.

### RF15.2 — Missing-slot and conversation policy

1. Implement a pure `plan_situation()` that emits exactly one terminal action.
2. Route `ask_clarification` through the existing BE-15 repository and pending
   state; do not let browser state or a second RF15 store own slots.
3. Preserve encrypted owner/conversation scoping, TTL, idempotency, max rounds,
   cancellation and stale-pending/new-question supersession.
4. Define multiple-issue policy: if any material missing fact can contaminate a
   combined legal answer, block the whole response unless an independently
   supported issue is deliberately emitted as a separately audited answer.

### RF15.3 — Bounded scenario expansion and query planning

1. Branch only one approved unknown axis; immutable base slots plus a stable
   scenario ID, label and canonical order.
2. Deduplicate canonical scenarios and stop with clarification when branch
   budget would be exceeded; never Cartesian-expand ambiguities.
3. Generate a deterministic, scenario-specific legal query. Assert that
   blocking gaps cannot reach retriever/provider as the original vague text.
4. Integrate before the current `fallback_safe_router` path while retaining the
   exact-location/validity bypass contract. The enforced order is: intake;
   exact-location/validity bypass; parse-only Situation Parser; RF15 normalize,
   policy and expansion/clarification; Query Decomposer per approved scenario;
   router/retrieval.

### RF15.4 — Fan-out, evidence, answer composition

1. Implement bounded per-scenario retrieval with cancellation, timeout and
   budget accounting. Store scenario provenance without raw user content.
2. Invoke the current RF11 runtime adapter only for its approved intent scopes;
   do not change `rf11_legal_location_only` to false. Outside that scope, use
   normal evidence/source verification rather than promoting RF11 globally.
3. Every legal branch must still carry isolated citations, `source_verdict`,
   source-verifier result and isolation audit. `source_verdict=not_required` is
   prohibited for a legal branch, whether or not RF11 applies.
4. Build/audit evidence packs per scenario before composition. Repair exhaustion
   or absent evidence yields a controlled unavailable/refusal result under an
   explicit partial-branch policy.
5. Compose Vietnamese output: concise clarification; otherwise opening branch
   caveat, fixed `Đối với ô tô` / `Đối với xe máy` order, separately verified
   citations per section, date/context caveat and a request for the decisive
   fact. Never render a legal claim without its branch citation.

### RF15.5 — API, observability and rollout

1. Extend the internal `/v1/ask` contract and SSE progress only compatibly:
   plan decision, branch count and safe status. Frontend rendering remains a
   consumer, not a policy owner.
2. Add counters/histograms for plan decisions, branch count, clarification
   completion, per-branch audit pass/fail, fan-out latency/cost and fallback.
3. Release sequence: unit/shadow -> replay/benchmark -> owner-approved limited
   canary -> monitor -> rollback on audit leakage, excess latency/cost or
   clarification regression. No default promotion in RF15.

## 6. Evaluation and acceptance gates

Create `data/laws/eval/rf15/` with versioned Vietnamese golden fixtures,
expected plans and no production secrets. Cover unit, integration and E2E
tests for:

1. exact citation/validity bypass remains unchanged;
2. missing speed excess produces zero legal retriever/provider calls;
3. actual+limit derivation, contradictions, negatives, comma decimals and unit
   variants behave deterministically;
4. unknown vehicle branches exactly two approved scenarios; `xe điện` and
   alcohol unit ambiguity clarify;
5. queries are deterministic, scenario-isolated and never vague;
6. no cross-branch citation contamination; one failing branch fails closed;
7. date/corpus-validity policy: a current-law caveat is permitted only when
   corpus validity metadata proves current effectiveness; missing metadata,
   amendment/transition ambiguity, old/new conflict or a historical request
   must clarify or fail closed;
8. BE-15 pending-state ownership, expiry, concurrency and new-question
   supersession;
9. RF11/RF13 flags, context-limited caveat, kill switch and rollback regressions;
10. redaction scan, property/fuzz tests for numeric/unit parsing, full existing
    situation/RF11/RF12/RF13 regression suites, and latency/cost budgets.

Promotion requires: all legal branches audited with no `not_required` verdict,
zero vague-query violations in gold/replay data, no exact-location regression,
documented partial-branch behavior, and explicit owner approval for any canary.

## 6.1 Implementation checkpoint — 2026-07-12

Completed after production-trace review of the default “vượt đèn đỏ” path:

1. Canonical red-light branch queries now contain the machine-readable vehicle
   token (`o to` or `xe may`) and the statute reference; UI labels are no
   longer used as retrieval constraints.
2. Red-light evidence has a narrow vehicle-family guard: the car branch must
   cite ND-168 Điều 6 and the motorcycle branch must cite Điều 7. A specialised
   vehicle citation cannot be rendered as either default branch.
3. A branch with failed verification is now represented as a controlled
   unavailable section only when at least one other branch is fully verified.
   It contributes no answer claim and no citation to the top-level result.
   If every branch fails, the result remains fail-closed.
4. The same isolated partial-result rule applies to RF15 multi-issue leaves.
   Provenance remains mandatory for every attempted leaf; final citations are
   the union of verified leaves only.
5. The deterministic penalty path tolerates the documented OCR artifacts in
   the released ND-168 car red-light chunk, while still checking the exact two
   monetary values against that source.

Validation checkpoint:

- focused RF15/RF11/parser/decomposer suite: 68 passed;
- RF15 missing-slot fixture gate: 81/81 passed;
- RF15 multi-issue shared-axis fixture gate: 30/30 passed;
- end-to-end default red-light regression asserts exactly Điều 6 for car and
  Điều 7 for motorcycle.

## 6.2 Evidence-profile registry — 2026-07-12

The reviewed vehicle-dependent retrieval targets are now represented by one
`LegalEvidenceProfile` registry. A profile declares its intent, vehicle class,
required slots and permitted target citation IDs. It is the common source for
retrieval target injection, deterministic traffic-light answers and RF15 branch
or multi-issue leaf audits.

Current reviewed coverage: traffic lights (car, motorcycle, specialised and
bicycle), no driver licence (car/motorcycle), motorcycle speeding above 20
km/h, high breath-alcohol car cases, helmet, turn signal, over-passenger and
expressway motorcycle cases, plus car lane-change, stopping/parking and
modification cases.

Profiles with thresholds activate only after their required measurement and
unit are present. An unreviewed family or incomplete band does not inherit a
nearby article: normal verification remains in force and RF15 clarifies or
returns controlled unavailable output when evidence is insufficient.

## 6.3 LLM slot assistant and glass-box trace — 2026-07-12

RF15 now has an optional, disabled-by-default LLM slot assistant. It runs once
on the original user message only when the rule parser has a missing or
ambiguous RF15 slot. Its structured output is limited to vehicle, speed-excess
and alcohol value/unit candidates. A candidate is accepted only when its source
span occurs in the user message, its normalized value is allow-listed, and it
does not conflict with the deterministic parser. It cannot emit legal advice,
citations or legal-profile decisions.

The flags are `TRAFFIC_RAG_RF15_LLM_SLOTS_ENABLED`,
`TRAFFIC_RAG_RF15_LLM_SLOTS_SHADOW`, and
`TRAFFIC_RAG_RF15_LLM_SLOTS_KILL_SWITCH`. Shadow mode records the candidate
without changing RF15 policy. Provider failure, malformed JSON, timeout or
quota exhaustion falls back to the pre-existing rule-only policy.

`meta.rf15.execution_trace` records safe glass-box events for rule parsing,
slot-assistant request/candidate, fusion acceptance or rejection, normalized
execution query hash and the resulting situation plan. Trace contains hashes
and presence/count fields rather than raw user spans or prompts. Recursive
scenario and multi-issue leaves explicitly skip the assistant, preventing
fan-out provider calls.

When active mode is enabled (not shadow), the API admits a slot-assist-eligible
RF15 request to the normal queue before BE-15 creates a missing-slot record.
This gives RF15 one bounded opportunity to resolve an explicitly stated slot;
if it cannot, runtime returns the existing clarification-safe result without
retrieval.

### 6.4 Combined situation/action assistance â€” 2026-07-12

The bounded call is now a **Situation Assistant**, not a slot-only extractor.
One structured response may contain normalized slots and up to three candidate
action types. Each action must be allow-listed and tied to a source span that
occurs in the original user message. RF15 appends only accepted canonical
action hints before issue decomposition; it never accepts a legal conclusion,
penalty, citation, evidence profile or unstated fact from the model.

The call is requested only when deterministic parsing leaves a material slot
missing or a joined multi-action message appears incompletely decomposed. If
the deterministic decomposer already accounts for at least two actions (for
example, `chở xe máy 4 người và vượt đèn đỏ`), RF15 skips the call entirely.
Recursive scenario and issue leaves always skip it. This gives one LLM call at
most for RF15 understanding, rather than one per branch.

The trace includes `candidate_action_types`, accepted/rejected-action reasons,
hashed source spans and `action_fusion_decision`; no prompt or raw span is
exposed. An explicit passenger actor remains a prerequisite, while the
reviewed excess-passenger family uses the shared vehicle axis because its
sanction depends on vehicle class.

### 6.5 Semantic multi-issue leaf isolation â€” 2026-07-12

RF15-MI leaves must not retrieve or answer from the original multi-action
question. Each `PlannedIssue` now builds a focused query from its own vehicle,
actor, canonical action, conditions and exceptions. A reviewed evidence profile
is resolved from the leaf action itself, never inferred from text belonging to
a sibling issue.

Every recursive leaf receives an internal contract: case ID, issue ID,
required action, profile intent and evidence profile ID. The answer prompt is
restricted to that action. Before a leaf can be included, RF15 verifies that
the answer contains the required action signal, contains no known sibling
action signal, and cites the reviewed profile target. A failed leaf has no
top-level citations; a surviving sibling may produce a controlled partial
answer. `LeafProvenance` records the required action and
`action_evidence_verdict`, and the provenance audit rejects missing verdicts.

## 7. Open decisions to resolve before implementation

1. Canonical public contract: extend `ScenarioParseResult` directly or expose a
   façade with compatibility adapters.
2. Initial reviewed support matrix: violations, vehicle classes, treatment of
   electric vehicles, trucks/buses, driver versus owner and location rules.
3. Historical-law policy and the authoritative corpus validity metadata.
4. Partial-branch user experience: omit unavailable branch or display a
   controlled unavailable section (recommended: controlled section, never a
   partially supported legal conclusion).
5. Gemini structured-output dependency/provider schema and exact quota budget.

## 8. Out of scope

- global RF11/all-traffic promotion;
- replacing BE-15 persistence or frontend-owned slot state;
- arbitrary multi-agent legal reasoning;
- unreviewed vehicle/violation branching;
- claiming LangGraph is a live production orchestration engine before a
  separately gated implementation.
