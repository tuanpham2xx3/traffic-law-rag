# RF15 v2 — Scope Firewall & Executable Contract Plan

Date: 2026-07-14
Status: `ready_for_implementation`
Scope: RF15 runtime in `C:\PROJECT\GP`, Lab/benchmark harness in
`C:\PROJECT\GP-rag-lab`, and the reviewed RF15-300 fixture contract.

## 1. Decision

This plan supersedes the **implementation order** of earlier RF15-300
remediation plans. It does not invalidate their evidence-first and fail-closed
invariants.

Do not expand legal evidence profiles or optimize live-Gemini pass rate until:

1. the benchmark consumes a reviewed, executable contract;
2. every legal route has a glass-box envelope; and
3. RF15 blocks legal generic fallback before cache/retrieval/provider use.

The targeted live rerun after per-key pacing fixed provider exhaustion
(`all_keys_exhausted` no longer occurred) but is not a legal-quality score:
193 former failures produced 65 assertion passes and 128 failures. It exposed
both real runtime defects and legacy-fixture assertion defects.

## 2. Non-negotiable invariants

```text
known_unreviewed legal query       -> no retriever/provider/citation/answer
missing material legal slot        -> no retriever/provider/citation
legal answer                       -> route + source verdict + verifier trace
reviewed answer leaf               -> own profile, citations, action predicate, audit
evidence failure                   != unsupported scope
LLM candidate                      != authority to open legal scope
generic cached answer              -> cannot bypass RF15 scope policy
trace absent/malformed             -> benchmark observability failure, never pass
```

`legal_likely_unknown` is distinct from `known_unreviewed`: the former has a
legal signal but no taxonomy match. Its conservative clarify/unsupported policy
must be explicit and deterministic; it must never silently become a legal
generic-RAG answer.

## 3. M0 — Executable evaluation contract and mandatory Lab envelope

### Goal

Make the benchmark able to distinguish policy, evidence, rendering and
infrastructure failures before changing RF15 behavior.

### Implement

1. Keep source fixture queries frozen. Add/complete the reviewed sidecar:
   `data/laws/eval/rf15/fixtures/rf15_v2_corpus_300.contract.jsonl`.
2. Each eligible ID gets exactly one contract with:
   - `contract_version`, review owner/reference and policy/profile/corpus basis;
   - mode: `rf15_single_leaf`, `rf15_multi_leaf`, `root_policy`,
     `bypass_direct`, or `ordinary_direct`;
   - canonical action occurrence(s), vehicle case, disposition and material
     slots;
   - evidence profile/citation/validity requirements when answer is allowed;
   - expected route and outcome contract.
3. Unreviewed source/policy rows go to a separate unresolved file and are
   excluded from the legal-quality denominator. Never fabricate review refs.
4. Extend `tools/rag_lab.py` safe benchmark view so every legal response emits
   a redacted `rf15_execution` envelope:

   ```json
   {
     "rf15_route": "focused_leaf|branch_cases|clarify|unsupported_scope|generic_fallback_blocked|bypass_direct|ordinary_direct",
     "scope_classification": "reviewed|known_unreviewed|legal_likely_unknown|non_legal",
     "recognized_actions": [],
     "missing_slots": [],
     "profile_ids": [],
     "reason_codes": [],
     "retrieval_call_count": 0,
     "provider_call_count": 0
   }
   ```

   Use hashes/redacted IDs only; never expose prompts, API keys or raw provider
   material.
5. Extend `tools/rf15_live_gemini_benchmark.py` and
   `traffic_eval/rf15_coverage/execution_contract.py` to consume every contract
   field. Split verdicts into independent dimensions:
   `contract_schema`, `routing_policy`, `evidence_provenance`,
   `rendered_outcome`, `provider_infrastructure`.
6. Replace legacy multi-action enum matching (`direct`,
   `mixed_disposition`) with a multiset match on canonical
   `(action_key, vehicle_case, profile_id, disposition, occurrence)`.

### Tests and acceptance

- Mutation tests deliberately corrupt route, profile, citation, sibling action,
  zero-call count and trace; each must fail deterministically.
- Replay redacted Lab responses without Gemini for all five modes.
- Every consumed contract field has an assertion; any unconsumed field is a
  schema error.
- `expected_leaf_missing` applies only to RF15 leaf modes, never direct,
  bypass or root-policy rows.
- Legal response with missing envelope is `observability_failure`.

## 4. M1 — Scope firewall before cache and generic retrieval

### Goal

Close the observed leak where a legal query with no RF15 plan falls through to
generic BM25/Gemini and can still return legal citations.

### Implement

1. Add a deterministic scope-policy registry that maps normalized aliases to
   intent, legal-signal class, required slots, vehicle/applicability limits,
   reviewed profiles and policy version.
2. Add `classify_legal_scope(query, parsed_situation, validated_slot_candidates)`
   before cache lookup and generic retrieval in `ProductionRuntime.answer`.
3. Route exclusively as follows:

   ```text
   reviewed + sufficient slots      -> existing focused RF15 execution
   reviewed + material slot absent  -> clarification, zero calls
   known_unreviewed                 -> unsupported_scope, zero calls
   legal_likely_unknown             -> declared conservative clarify/unsupported, zero calls
   non_legal                        -> ordinary generic route only when enabled
   ```

4. Preserve exact-location bypass as a routing optimization only: it still
   needs scope, validity, source and citation checks.
5. Move/cache-key cache identity after this decision, or include route,
   disposition, policy-registry version and evidence-profile version in cache
   identity. Pre-seeded generic cache must not bypass the firewall.
6. Keep the LLM Slot Assistant constrained to source-grounded candidate
   action/slot extraction. It cannot mark a profile reviewed, set legal
   applicability, downgrade subtype, or allow generic fallback. Timeout or
   disabled LLM follows the conservative deterministic policy.

### Tests and acceptance

- `known_unreviewed` and material-slot cases have zero retrieval, provider and
  citations.
- No generic legal answer unless `scope_classification=non_legal`.
- LLM-disabled, timeout and normal executions have the same safe disposition
  for unrecognized legal input.
- Cover typos/synonyms, foreign jurisdiction, exact legal location, legal
  multi-action with one reviewed and one unreviewed leaf, and non-legal traffic
  conversation.

## 5. M2 — Parser/taxonomy coverage, then policy mapping

### Goal

Convert high-volume generic fallthrough into explicit safe dispositions.

### Priority clusters

1. speeding: explicit excess value/unit and missing-band clarification;
2. alcohol/drugs: amount, unit, test medium and vehicle;
3. traffic-light vehicle variants;
4. GPLX/driver-license conditions;
5. passenger/cargo count and vehicle;
6. helmet and personal-safety applicability;
7. inspection/vehicle-condition, lane/expressway and procedure/authority.

### Rules

- Add parser alias/source-span tests first, then registry policy tests.
- A new recognized action without reviewed profile becomes
  `known_unreviewed`, not a new answer path.
- Add a reviewed profile only after a legal reviewer records source basis,
  canonical citation and validity treatment.
- Preserve source-span occurrence identity for repeated/same-action multi-case
  inputs; presentation `issue_id` is not legal identity.

### Acceptance

- Every new alias maps deterministically to a traceable action or an explicit
  unknown reason.
- Missing speed/alcohol material fields always clarify before retrieval.
- No subtype can be silently coerced into car/motorcycle by LLM fusion.

## 6. M3 — Evidence executor reliability for reviewed profiles

### Goal

Fix conservative refusals without weakening verification.

### Implement

1. Make single and multi leaves use the same evidence-execution helper and
   provenance schema.
2. Bind each reviewed profile to canonical target citation(s), action predicate,
   validity requirement and allowed vehicle/action family.
3. Keep focused query strictly leaf-local: actor, vehicle, action, condition,
   exception. Assert no sibling-action term.
4. Treat `provider_empty_citations` as evidence failure, not profile absence.
   Improve structured citation output; only a reviewed deterministic evidence
   fallback may be used when the profile, target chunk, validity and action
   predicate all pass.
5. Maintain separate error classes for `profile_missing`,
   `retrieval_miss`, `citation_invalid`, `action_evidence_failed`,
   `validity_ambiguous`, and provider/transport failure.

### Acceptance

- Every successful leaf has isolated citations, verifier pass and audit pass.
- No cross-action/vehicle citation borrowing.
- Evidence failures remain fail-closed and never become unsupported merely to
  improve reliability metrics.

## 7. M4 — Fixture migration and benchmark execution ladder

1. Freeze fixture, corpus, runtime, profile/policy registry and prompt hashes
   per run. Capture a redacted manifest per shard.
2. Run legacy and contract runners in parallel during migration; report
   `legacy_fail`, `contract_fail` and overlap. Do not bulk rewrite fixture from
   current runtime output.
3. Migrate reviewed clusters incrementally. Retire legacy assertions only when
   all eligible IDs have reviewed contract coverage and mapping review.
4. Test ladder:

   ```text
   T0: deterministic schema/mutation/unit tests
   T1: redacted response replay, no Gemini
   T2: targeted primary-failure clusters, 3 shards/3 key pools
   T3: full 300 only after T0-T2 gates pass
   T4: three full live repeats; report median/range, not a single score
   ```

5. Provider errors are retried under a capped policy and reported separately;
   they are excluded from policy/evidence scoring, never converted into pass.

## 8. Completion gates

The implementation is ready for a full-300 live measurement only when all are
true:

- zero `unsupported_scope -> legal answer` scope leaks in T0-T2;
- zero trace-less legal passes;
- zero material-slot/known-unreviewed retrieval or provider calls;
- contract coverage is 100% for eligible reviewed IDs, unresolved rows separate;
- all reviewed answer leaves pass profile/citation/action/validity isolation;
- targeted regression has no unresolved primary failure class other than
  separately reported provider infrastructure errors;
- all three shards have no duplicate/missing ID and identical frozen manifest
  except permitted key-slot/port/timestamp fields.

## 9. Explicit non-goals

- Do not claim legal correctness from one Gemini run.
- Do not add profiles or citations without legal review/source basis.
- Do not reveal or store API keys in Lab reports.
- Do not make generic RAG a fallback for unresolved legal claims.
