# RF15 Scenario Coverage, Applicability & Clarification Plan

Date: 2026-07-12  
Status: `implemented_pending_review_commit`  
Scope: RF15 core, BE15 clarification continuity, internal RAG Lab and RF15 gates.

## 1. Decision

RF15 will treat every planned legal leaf as exactly one of four dispositions
before retrieval:

| Disposition | Meaning | Retrieval/provider | User experience |
|---|---|---|---|
| `answer` | Reviewed profile and all material slots are present | Per-leaf retrieval, evidence, answer and verifier | Verified answer with leaf citations |
| `clarify` | A known material slot is absent | No retrieval or answer generation for that leaf | Partial verified answer plus one targeted question |
| `not_applicable` | Action does not apply to the scenario/vehicle/role | No retrieval, provider, citation or clarification | Omit the leaf from that scenario |
| `unsupported_scope` | The action might apply but lacks a reviewed profile or policy | No legal conclusion | Controlled unavailable message or bounded clarification |

`source_verification_failed` remains distinct: it means an otherwise executable
leaf did not obtain evidence that satisfies its contract. It is never converted
to a clarification unless a deterministic missing-slot policy identifies a
material fact that would make the leaf executable.

## 2. Problem statements

1. A multi-action input can contain one answerable leaf and one leaf with a
   missing material fact. The current safe partial response must evolve from
   "Chưa đủ nguồn..." into a durable, issue-scoped clarification.
2. A vehicle branch can contain an action that is not applicable, such as
   `car × helmet_violation`. This must be removed before retrieval rather than
   rendered as an evidence failure.
3. New action/vehicle/slot combinations are currently found too often through
   manual Lab testing. Coverage must be generated and gated before Lab.
4. Wording in reviewed law chunks can differ from user or canonical action
   wording. Synonym validation must be corpus-grounded and regression-tested.

## 3. Invariants

- Exact citation and validity bypasses run before RF15 planning.
- No `clarify`, `not_applicable` or `unsupported_scope` leaf reaches retriever
  or answer provider.
- Every `answer` leaf owns its query, allowed citations, profile and verifier
  result. Citations never cross leaf boundaries.
- `not_applicable` is not a legal conclusion and is not shown as a source
  failure.
- A partial answer contains citations only from verified `answer` leaves.
- A follow-up answer updates and re-runs only the pending leaf, never re-runs
  already verified leaves unnecessarily.
- LLM output is advisory/structured only; it cannot choose a legal band,
  applicability, profile or citation.

## 4. Target flow

```text
User message
  -> exact location / validity bypass
  -> rule parser (parse only)
  -> optional Situation Assistant (one root call at most)
  -> RF15 issue decomposition
  -> applicability + slot disposition policy
  -> answer leaves: per-leaf retrieval -> evidence -> answer -> verifier
  -> clarify leaves: BE15 pending clarification contract
  -> not-applicable leaves: omitted
  -> partial verified response + targeted question, if needed
  -> user follow-up -> BE15 merge -> re-run only pending leaf
```

## 5. Data contracts

### 5.1 Planned leaf

Extend `PlannedIssue` with:

```json
{
  "issue_id": "issue_2",
  "action": "điều khiển xe chạy quá tốc độ quy định",
  "profile_intent": "speeding",
  "evidence_profile_id": null,
  "disposition": "clarify",
  "missing_slots": ["speed_excess_kmh"],
  "clarification_key": "rf15.speeding.speed_excess_kmh"
}
```

### 5.2 Pending clarification

Use the existing BE15 durable clarification repository; extend its encrypted
payload/metadata with RF15-safe fields:

```json
{
  "plan_version": "rf15-mi-v2",
  "case_id": "vehicle_car",
  "issue_id": "issue_2",
  "profile_intent": "speeding",
  "missing_slots": ["speed_excess_kmh"],
  "original_query_sha256": "...",
  "verified_leaf_ids": ["vehicle_car:issue_1"]
}
```

Do not store a second RF15 pending-state system. BE15 remains owner-scoped,
encrypted, TTL-bound, idempotent and one-clarification-at-a-time.

### 5.3 Applicability registry

Extend `LegalEvidenceProfile` or add a closely related reviewed registry with:

```text
action intent × vehicle type × role -> applicable | not_applicable | unsupported_scope
```

Initial required rows:

| Intent | Car | Motorcycle |
|---|---|---|
| `traffic_light_violation` | applicable | applicable |
| `helmet_violation` | not_applicable | applicable |
| `over_passenger_limit` | unsupported_scope until reviewed | applicable |
| `speeding` | applicable when speed band is known | applicable when speed band is known |

Absence of a profile is not automatically `not_applicable`; it is
`unsupported_scope` unless an explicit reviewed row says otherwise.

## 6. Implementation milestones

### M1 — Leaf disposition and applicability

Files: `rf15_schema.py`, `legal_evidence_profiles.py`,
`rf15_multi_planner.py`, `rf15_audit.py`.

1. Add disposition, missing-slot and clarification-key fields to planned leaves.
2. Resolve applicability before creating executable case leaves.
3. Omit `not_applicable` leaves from the case/rendering/audit execution set.
4. Mark a reviewed action with missing material slots as `clarify`.
5. Preserve `unsupported_scope` separately from a retrieval/verifier failure.

Acceptance examples:

- `không đội mũ và vượt đèn đỏ`, vehicle absent:
  car case has red-light only; motorcycle case has helmet and red-light.
- `ô tô vượt đèn đỏ và chạy quá tốc độ`, speed band absent:
  red-light is `answer`; speeding is `clarify(speed_excess_kmh)`.

### M2 — Partial answer plus BE15 continuity

Files: `runtime/__init__.py`, `intake/clarification.py`, clarification
repository/state models, `api/app.py`.

1. Return partial verified RF15-MI output with `pending_clarification`, not a
   generic unavailable sentence, when at least one answer leaf is verified and
   another leaf is `clarify`.
2. Select one highest-impact slot group per turn. For speeding, accept either
   `speed_excess_kmh` or actual speed plus speed limit if deterministic parsing
   can derive the excess.
3. Persist case/issue identity and verified leaves with BE15.
4. On the next user message, merge only accepted source-grounded slot values
   and re-run the pending leaf. Reuse the verified sibling output/citations
   only as display state, never as evidence for the pending leaf.
5. Expiry, cancellation, a new unrelated question and max rounds keep existing
   BE15 behavior.

### M3 — Lab and API rendering

Files: `tools/rag_lab.py`, API response contracts, frontend only if the
production UI consumes these fields.

1. Render sections in this order: verified answer, `Cần bạn bổ sung`, reviewed
   common scenarios (if any), then source/provenance trace.
2. Do not render `not_applicable` leaves.
3. Render `unsupported_scope` as a controlled scope notice, distinct from a
   missing fact.
4. Show safe trace only: `disposition`, `missing_slots`, `case_id`, `issue_id`,
   profile ID, action-evidence verdict and failure subclass. Never expose raw
   prompt, raw answer candidate, source span or original query.
5. Add a runtime version/commit health field so a restarted Lab cannot silently
   serve an old process after a new commit is checked out.

### M4 — Scenario Coverage Harness

Files: new `traffic_eval/rf15_coverage/` package, RF15 gates and gold fixtures.

Generate a deterministic case matrix over:

```text
action × vehicle × role × required-slot state × multi-action combination
```

Required invariant tests:

- `clarify` leaves make zero retrieval/provider calls;
- `not_applicable` leaves make zero retrieval/provider calls and are absent
  from rendered cases;
- every verified leaf has the required profile citation;
- a leaf cannot cite a target belonging to a different profile intent;
- focused leaf queries contain no sibling action phrase;
- pending follow-up re-runs exactly one leaf;
- exact citation/validity bypass regressions remain unchanged;
- branch count remains bounded by shared axes, never Cartesian issue expansion.

Turn every user-reported Lab defect into a permanent fixture before closing it.

### M5 — Corpus wording and profile validation

1. For each target profile chunk, derive a reviewed synonym set from the corpus
   text and store it with the profile/test fixture.
2. Validate profile target chunk existence, vehicle/action intent, validity
   metadata and synonym coverage in CI.
3. Keep answer wording flexible when the heading and profile prove the action;
   reject known sibling-action signals and foreign-profile citations instead of
   requiring a brittle exact phrase.

### M6 — Optional offline LLM coverage

Offline LLM is never in the production request path.

1. A Scenario Generator proposes Vietnamese paraphrases and adversarial
   multi-action cases.
2. A Trace Critic receives only redacted fixture input/plan/trace and proposes
   likely missing actions, wrong applicability or citation leakage.
3. Proposed cases are reviewed/normalized into deterministic fixtures.
4. CI gates, not the LLM, decide pass/fail. No user text, production key,
   citation decision or legal conclusion is delegated to this process.

## 7. LLM operating policy

### Online

- Situation Assistant: at most one root call, only when rules leave a slot or
  action set incomplete. It may return allow-listed slots/actions with spans.
- Answer Generator: one call per executable evidence-backed leaf unless a
  deterministic answer applies.
- Clarification wording: optional; it receives only the deterministic missing
  slot contract and cannot select the slot or legal outcome.
- `clarify`, `not_applicable` and `unsupported_scope` leaves do not call the
  answer generator.

### Offline

- Used only to propose coverage cases and critique redacted traces.
- It is not production traffic, does not answer users and cannot approve a
  release or make a legal determination.

## 8. Gates and metrics

Required release gates:

```text
not_applicable_retrieval_calls = 0
clarify_retrieval_calls = 0
clarify_provider_calls = 0
cross_action_answer_leakage = 0
cross_action_citation_contamination = 0
reviewed_profile_citation_coverage = 100%
pending_leaf_only_rerun = 100%
raw_trace_leakage = 0
```

Also run existing RF15 missing-policy, RF15-MI shared-axis, RF11/RF13 limited
scope, API observability and full regression suites. A new coverage gate must
report case count, disposition failures, profile failures, bypass regressions
and branch-explosion failures.

## 9. Rollout sequence

1. M1/M4 in unit and deterministic fixture mode.
2. M2 behind RF15 clarification-continuity feature flag; shadow trace first.
3. M3 in Lab only; verify displayed disposition/trace and deployed commit ID.
4. M5 gate required before enabling a new profile family.
5. M6 offline coverage job produces review queue only.
6. Canary only after all gates pass; RF11 remains legal-location-only and no
   global RF11/all-traffic promotion is implied.

## 10. Non-goals

- Do not let LLM infer a missing speed band, vehicle type or legal exception.
- Do not replace BE15 with an RF15-owned persistence store.
- Do not answer unreviewed vehicle/action combinations from nearby profiles.
- Do not use offline LLM output as legal evidence or a release verdict.
- Do not expose raw prompts, user spans or provider drafts in Lab/API traces.

## 11. Pre-implementation critique resolutions (binding)

This section resolves the risks identified in the final design review. Where it
conflicts with an earlier, less-specific sentence in this document, this
section takes precedence.

### 11.1 Applicability is a reviewed positive policy, not profile absence

`not_applicable` requires an explicit reviewed rule. Its key is at least:

```text
intent × vehicle_type/subtype × regulated_role × material context
```

For example, a rule that a *driver* of a car is outside a helmet-offence
profile must not be reused for a passenger, a protective-equipment variant or
another road context. An unrecognised vehicle subtype, role or context is
`unsupported_scope`, never silently `not_applicable`.

The registry must record its legal-review version, reason code and the policy
owner. It must also distinguish `not_applicable` from a rule that may apply
but needs a material fact or a new profile.

### 11.2 Resolve slot requirements before choosing `clarify`

M1 adds a deterministic `LeafRequirementResolver`:

```text
reviewed intent/profile + case axes -> executable profile | required slots |
unsupported scope
```

It selects the first missing question from the reviewed legal band, rather
than treating every action as having one universal slot. For speeding, the
resolver may accept an explicit excess-speed value, or actual speed plus the
applicable limit only when it can derive the excess deterministically. It must
also support reviewed requirements such as date/effective-law status, road
context, vehicle subtype and role. If supplied values still select no reviewed
band/profile, disposition is `unsupported_scope`, not `answer`.

### 11.3 BE15 continuation is a versioned, case-scoped transaction

The BE15 schema extension needs a backwards-compatible migration. In addition
to the fields in section 5.2, persist only encrypted, minimum-safe metadata:

```text
pending_version, case_id, issue_id, clarification_key, plan/corpus version,
request-id or idempotency key, original-context fingerprint, and expiry
```

Use optimistic concurrency (or an equivalent compare-and-set) so duplicated
or concurrent follow-ups cannot execute the same pending leaf twice. Define
supersede/cancel behavior for a new question, expiry and maximum rounds before
implementation. A new-question detector runs before merging a follow-up;
otherwise the new text is interpreted only within the pending case.

`verified_leaf_ids` are display/cache references, never evidence state. The
pending leaf must obtain and verify its own evidence after merge. Persisted
display data must be independently safe to render, versioned, and incapable of
contributing citations to the newly executed leaf.

The RAG Lab remains deliberately memory-only. It must either provide an
explicit, labelled ephemeral continuation simulator or exclude persistence
continuity from its acceptance claims; API tests own durable BE15 continuity.

### 11.4 Citation isolation permits only reviewed shared context

The default is one leaf's profile-target citations only. A common statutory
definition or context citation is permitted only through an explicit
`shared_context_allowlist` that names the source, intent family and permitted
rendering use. It can never prove a different leaf's sanction or substitute
for that leaf's target citation. This avoids both accidental foreign-profile
citations and an overly rigid rule that rejects legitimate compound evidence.

### 11.5 Coverage is a reviewed manifest, not an unbounded Cartesian product

The harness uses a checked-in reviewed case manifest. It combines:

- mandatory legal boundaries and known regressions;
- pairwise coverage for independent axes;
- explicit multi-action and shared-axis cases;
- a bounded, deterministic sample for the remaining combinations.

Each generated case has an expected disposition and, when executable, an
expected profile/citation family. The job has a hard case/time budget and
quarantines generator errors. User-reported defects remain mandatory fixtures;
no generated scenario becomes a gate without review.

### 11.6 Online/offline LLM guardrails and data governance

Production clarification wording is deterministic by default. If an optional
LLM phrasing feature is later enabled, it receives only the selected slot
label, allowed response format and locale; it cannot change the disposition or
ask for another fact.

Offline generation/critique uses synthetic, anonymised or irreversibly
redacted fixtures only; it has its own quota and audit log. Its output is a
test proposal, not a legal finding. A human/legal reviewer must approve its
normalised fixture and expected outcome before it can affect CI.

### 11.7 Metrics and deployed-version evidence must be measurable

The zero-valued invariants in section 8 are hard safety gates. Percentage
metrics use an explicit denominator: `reviewed executable leaves`, not all
generated cases. The release report additionally records:

```text
fixture count; disposition distribution; unsupported-scope rate;
clarification completion/abandonment; p50/p95 latency; provider-call rate;
branch count; corpus fingerprint; RF15 plan version; git commit; dirty flag;
and runtime-start timestamp.
```

The last four fields are internal/Lab observability only. A commit identifier
without dirty-state, corpus fingerprint and runtime-start evidence is not
sufficient proof that the running Lab matches the reviewed source.

## 12. Implementation record — 2026-07-12

Completed in the main worktree:

- M1: explicit reviewed applicability registry, leaf dispositions and
  deterministic material-slot resolver;
- M2: encrypted BE15 RF15-pending payload and case/issue-scoped resume
  contract; runtime executes only the resumed leaf;
- M4/M5: reviewed bounded coverage manifest plus disposition and profile
  registry gates;
- M3: RAG Lab worktree synchronized for disposition-aware leaf provenance.

Verification at completion:

```text
main full regression: 1266 passed in 206.12s
RF15 targeted/gates: 29 passed
coverage gate: 5 reviewed cases; 9 answer, 1 clarify, 1 unsupported_scope
profile registry gate: 15 profiles, 16 applicability rules, 0 issues
Lab RF15 regression/glass-box: 10 passed
```

Both main and Lab code graphs were incrementally updated after the changes.
The worktree contained unrelated pre-existing edits; they were preserved and
are intentionally not included in an RF15 commit without a separate staging
review.
