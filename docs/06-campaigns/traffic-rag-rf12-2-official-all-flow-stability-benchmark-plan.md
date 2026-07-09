# RF12.2 Official All-Flow Stability Benchmark Plan

Date: 2026-07-09

## Scope

RF12.2 extends RF12.1 from a 120-case context-limited production-like benchmark to a 240-case all-flow stability benchmark. The campaign remains `context_limited=true` and must not be described as full Supabase-backed context persistence readiness.

The benchmark keeps the current baseline:

- direct deterministic intake for smalltalk and payment procedure
- classifier-only Gemma intake behavior
- retrieval baseline `B_parser_only_router_guard`
- answer model `gemini-3.1-flash-lite`
- planner `gemini_answer_fact_slot_planner_v4`
- RF11 only for legal enumeration/location/lookup/validity/follow-up groups

## Eval Set

The source plan listed a "Target 240" distribution whose raw counts sum to 295. RF12.2 therefore uses a scaled 240-case distribution while preserving all required groups:

- deterministic_smalltalk: 20
- procedure_guidance: 15
- gemma_intake_classifier: 20
- legal_location_enumeration_RF11: 30
- point_clause_article_lookup_RF11: 25
- natural_legal_scenario: 30
- scenario_validity: 25
- multi_issue_legal: 15
- followup_context_limited: 20
- ambiguous_low_confidence_clarification: 20
- out_of_scope: 12
- fail_closed_insufficient_source: 8

## Gates

1. `rf12_2_all_flow_eval_set_gate`
   - Requires at least 200 cases.
   - Creates the default 240-case synthetic/privacy-safe eval set.
   - Requires all RF12.2 groups and fail-closed cases.

2. `production_e2e_benchmark`
   - Reuses the RF12.1 `/v1/ask` harness.
   - Adds RF12.2 output names and run manifest.
   - Adds classifier-only benchmark intake agent so Gemma can classify without answering legal claims.
   - Adds synthetic insufficient-source retrieval path to exercise fail-closed behavior.

3. `rf12_2_all_flow_stability_benchmark_gate`
   - Computes safety, routing, citation, RF11, context, runtime, latency, and token metrics.
   - Emits metrics and triage artifacts under `data/laws/eval/rf12_2/`.

4. `rf12_2_all_flow_decision_gate`
   - Emits one of the RF12.2 decision options.
   - Passing decision means all-flow stability under `context_limited=true`, not full production context persistence.

## Hard Blocks

- smalltalk calls provider/Gemma/RAG/RF11
- legal final answer returns `not_required`
- invented citation or citation outside pack
- legal unit id used as final citation
- cross-conversation or context-sensitive cache leakage
- Gemma direct legal answer
- previous assistant answer used as legal source
- unhandled exception
- fail-open after citation audit failure
