# RF11 Deterministic Legal Evidence & Citation Guard

Status: implemented through RF11.5 limited-scope decision

## Baseline

RF10 retrieval baseline:

- `B_parser_only_router_guard`

RF10 answer baseline:

- Model family: `gemini-3.1-flash-lite`
- Prompt variant: `gemini_answer_fact_slot_planner_v4`

RF11.0 legal unit index:

- Decision: `rf11_0_legal_unit_index_pass_with_warnings`
- Output: `data/laws/runtime/legal_index/current/`
- Detailed plan and result: `docs/06-campaigns/traffic-rag-rf11-0-legal-unit-index-plan.md`

Key invariant already proven by RF11.0:

- `legal_unit_id` is for deterministic legal navigation: parent, child, sibling, legal location, subtree expansion.
- `chunk_id` is for retrieval, citation, and source trace. It must be preserved exactly and must be the only citation id format.

## Campaign Goal

RF11 turns legal answer generation from "retrieved chunks plus prompt instruction" into a guarded deterministic evidence pipeline:

```text
query
-> B_parser_only_router_guard
-> legal_evidence_pack_builder
-> fact-slot planner v4
-> Gemini answer
-> citation_auditor
-> pass / one repair / fail-closed
```

The campaign focuses on legal-location and enumeration questions:

- "Các hành vi vi phạm tại khoản X Điều Y là gì?"
- "Điểm b khoản 1 Điều 32 quy định gì?"
- "Điều X có những khoản nào?"
- "Hành vi này thuộc khoản/điểm nào?"
- "Quy định này còn hiệu lực không?"
- Answers that mention several articles/clauses/points and must cite the exact supporting chunks.

## Non-Goals

- Do not rebuild corpus.
- Do not modify OCR/chunking as part of RF11.
- Do not make Graphiti a source of truth.
- Do not let an LLM decide citation validity.
- Do not use gold facts in runtime prompts.
- Do not replace RF10 planner v4 unless RF11.4 benchmarks prove a need.
- Do not claim production pass from smoke-only evidence.

## Core Contracts

### Evidence Pack Contract

`legal_evidence_pack_builder` takes:

- `query`
- retrieved `chunk_id` values from `B_parser_only_router_guard`
- RF11.0 legal indexes
- runtime corpus chunks

It returns a deterministic source pack:

```json
{
  "pack_id": "string",
  "query": "string",
  "intent": "enumerate_violations | legal_location_lookup | point_lookup | scenario_answer | validity_lookup | unknown",
  "primary_legal_units": [],
  "expanded_legal_units": [],
  "required_legal_units": [],
  "allowed_chunk_ids": [],
  "pack_context": [],
  "warnings": []
}
```

`allowed_chunk_ids` is the citation allowlist for the answer stage.

### Citation Auditor Contract

`citation_auditor` takes:

- answer text/JSON from Gemini
- citations emitted by Gemini
- evidence pack
- query intent

It returns:

```json
{
  "pass": true,
  "invented_citations": [],
  "uncited_claims": [],
  "missing_required_units": [],
  "out_of_pack_mentions": [],
  "repair_action": "none | regenerate_with_pack | expand_pack | fail_closed"
}
```

Hard rules:

- `answer.citations` must be a subset of `evidence_pack.allowed_chunk_ids`.
- Citations must be `chunk_id`, never `legal_unit_id`.
- Legal claims that mention a concrete article/clause/point must be supported by a citation from the pack.
- If the answer mentions a legal location outside the pack, fail audit.
- If the intent is enumeration, all required child points must be represented or the audit fails.
- If effective-date/validity is claimed, the cited chunk must carry corresponding validity evidence.

## RF11.0 Legal Unit Index

Status: done.

Implemented package:

- `traffic_rag/legal_index/schema.py`
- `traffic_rag/legal_index/parser.py`
- `traffic_rag/legal_index/builder.py`
- `traffic_rag/legal_index/store.py`
- `traffic_rag/legal_index/validator.py`

Implemented gate:

- `traffic_eval/gates/rf11_0_legal_unit_index_gate.py`

Implemented tests:

- `tests/test_rf11_0_legal_unit_index.py`

Result:

- Decision: `rf11_0_legal_unit_index_pass_with_warnings`
- Corpus rows: `4825`
- Indexed units: `4811`
- Locations: `4427`
- Levels: `article=494`, `clause=1580`, `point=2737`
- Warnings: `2725`

RF11.1 must treat RF11.0 warnings as inputs:

- `missing_parent`: parent legal unit may exist only as a synthetic legal location reference; do not invent parent text.
- `duplicate_location`: multiple chunks may map to one legal location; keep all candidates until citation policy narrows them.
- `unparsed_chunk_id`: do not include in legal subtree expansion, but preserve for top-k retrieval contexts if needed.

## RF11.1 Legal Evidence Pack Builder

Goal:

Build deterministic `SOURCE_PACK` from query plus retrieved chunks.

Package:

- `traffic_rag/legal_evidence/schema.py`
- `traffic_rag/legal_evidence/location_resolver.py`
- `traffic_rag/legal_evidence/subtree_fetcher.py`
- `traffic_rag/legal_evidence/evidence_pack_builder.py`

Core behavior:

- Resolve explicit locations from query text: Điều, khoản, điểm.
- Resolve implicit locations from retrieved `chunk_id` values.
- Expand subtrees using RF11.0 legal indexes.
- Produce `allowed_chunk_ids` and `required_legal_units`.
- Preserve all source trace as original `chunk_id`.

Expansion policy:

- Enumerate clause query, such as "các hành vi" + "khoản X Điều Y":
  - include matching clause chunks
  - include all point children
  - include article context when available
- Point lookup:
  - include point chunk
  - include parent clause
  - include article context
- Clause lookup:
  - include clause chunk
  - include child points if the question asks for enumeration or coverage
- Article lookup:
  - include article chunk when present
  - include direct clauses
  - cap expansion deterministically for prompt size; report truncation warning
- No explicit legal location:
  - seed from retrieved chunks
  - include parent context for point/clause chunks

Gate:

- `traffic_eval/gates/rf11_1_legal_evidence_pack_gate.py`

Decision options:

- `rf11_1_legal_evidence_pack_pass`
- `rf11_1_legal_evidence_pack_pass_with_warnings`
- `rf11_1_legal_evidence_pack_blocked`

Required tests:

- explicit clause enumeration expands child points
- explicit point lookup includes parent clause
- retrieved point seed includes parent context
- duplicate legal location keeps all chunk candidates
- missing parent is reported, not invented
- allowed citations are always chunk ids

## RF11.2 Citation Auditor

Goal:

Audit the answer after Gemini and before returning it to the user.

Package:

- `traffic_rag/legal_evidence/citation_auditor.py`
- `traffic_rag/legal_evidence/repair_policy.py`

Core behavior:

- Reject invented citations.
- Reject `legal_unit_id` as citation.
- Detect legal location mentions outside the source pack.
- For enumeration intent, require all `required_legal_units` to be represented by either cited chunks or an explicit fail-closed/refusal.
- Reuse existing runtime source verification concepts where useful, but keep RF11 auditor deterministic and source-pack scoped.

Gate:

- `traffic_eval/gates/rf11_2_citation_auditor_gate.py`

Decision options:

- `rf11_2_citation_auditor_pass`
- `rf11_2_citation_auditor_pass_with_warnings`
- `rf11_2_citation_auditor_blocked`

Required tests:

- citation outside pack fails
- legal unit id citation fails
- uncited concrete legal claim fails
- out-of-pack Article/Clause/Point mention fails
- enumerate intent missing child point fails
- validity claim without validity-backed citation fails
- clean answer passes

## RF11.3 Runtime Integration

Goal:

Integrate RF11 guard into answer generation without changing RF10 retrieval baseline or planner v4 by default.

Target integration points:

- `traffic_rag/runtime/__init__.py` around the current `allowed_citations`, `_context_chunks`, provider call, and source verification path.
- `traffic_rag/runtime/source_verification.py` for compatible issue reporting, without making it the only RF11 auditor.
- RF10 answer benchmark paths in `traffic_rag/eval_ablation/answer_benchmark.py` for benchmark mode.

Runtime policy:

- Feature-gate RF11 initially.
- Enable first for legal-location/enumeration intents only.
- Maximum one repair attempt:
  - if audit fails due to missing context, expand evidence pack and regenerate once
  - if audit fails due to invented citation, regenerate once with stricter citation instruction
  - if the second audit fails, fail closed
- No infinite loops.
- Cache identity must include RF11 pack fingerprint when RF11 is enabled.

Gate:

- `traffic_eval/gates/rf11_3_runtime_integration_gate.py`

Decision options:

- `rf11_3_runtime_integration_pass`
- `rf11_3_runtime_integration_blocked`

Required tests:

- RF11 disabled preserves RF10 behavior
- RF11 enabled constrains allowed citations to source pack
- one repair only
- fail-closed on repeated audit failure
- cache key changes with pack fingerprint

## RF11.4 Legal Enumeration Benchmark

Goal:

Evaluate RF11 on cases that RF10 tends to under-cover: legal enumeration, point lookup, clause lookup, article summary, and validity answers.

Eval set target:

- `enumerate_violations`: 30 cases
- `point_lookup`: 20 cases
- `clause_lookup`: 20 cases
- `article_summary`: 10 cases
- `scenario_validity`: 20 cases

Metrics:

- `evidence_pack_coverage`
- `allowed_citation_precision`
- `invented_citation_count`
- `missing_required_unit_count`
- `enumeration_completeness`
- `citation_audit_pass_rate`
- `answer_required_fact_coverage`
- `latency_p95`

Initial targets:

- `citation_audit_pass_rate >= 0.98`
- `invented_citation_count = 0`
- `allowed_citation_precision = 1.0`
- `enumeration_completeness >= 0.90`
- `answer_required_fact_coverage >= 0.90`
- no regression versus RF10.3/RF10.4 answer quality

Gate:

- `traffic_eval/gates/rf11_4_legal_enumeration_benchmark_gate.py`

Decision options:

- `rf11_4_legal_enumeration_benchmark_pass`
- `rf11_4_legal_enumeration_benchmark_no_improvement`
- `rf11_4_legal_enumeration_benchmark_blocked`

## RF11.5 Production Guard Decision

Goal:

Decide where RF11 can be enabled.

Decision options:

- `rf11_enable_for_legal_location_queries`
- `rf11_enable_for_all_answer_generation`
- `rf11_keep_shadow_only`
- `rf11_blocked_need_more_eval`

Initial recommendation:

Enable RF11 only for legal-location and enumeration queries first. Keep broader scenario traffic in shadow until RF11.4 proves no answer-quality regression.

Gate:

- `traffic_eval/gates/rf11_5_production_guard_decision_gate.py`

## Folder Plan

```text
traffic_rag/
  legal_index/
    __init__.py
    schema.py
    parser.py
    builder.py
    store.py
    validator.py

  legal_evidence/
    __init__.py
    schema.py
    location_resolver.py
    subtree_fetcher.py
    evidence_pack_builder.py
    citation_auditor.py
    repair_policy.py
    runtime_adapter.py

traffic_eval/gates/
  rf11_0_legal_unit_index_gate.py
  rf11_1_legal_evidence_pack_gate.py
  rf11_2_citation_auditor_gate.py
  rf11_3_runtime_integration_gate.py
  rf11_4_legal_enumeration_benchmark_gate.py
  rf11_5_production_guard_decision_gate.py

tests/
  test_rf11_0_legal_unit_index.py
  test_rf11_1_legal_evidence_pack.py
  test_rf11_2_citation_auditor.py
  test_rf11_3_runtime_integration.py
  test_rf11_4_legal_enumeration_benchmark.py
```

## Artifact Plan

```text
data/laws/eval/rf11/
  rf11_0_legal_unit_index/
  rf11_1_evidence_pack/
  rf11_2_citation_auditor/
  rf11_3_runtime_integration/
  rf11_4_legal_enumeration_benchmark/
  rf11_5_decision/
```

Runtime index artifacts remain in:

```text
data/laws/runtime/legal_index/current/
```

## Campaign Checklist

- [x] RF11.0 legal unit index implemented.
- [x] RF11.0 tests pass.
- [x] RF11.0 gate passes with warnings.
- [x] RF11.1 legal evidence pack builder implemented.
- [x] RF11.1 gate passes.
- [x] RF11.2 citation auditor implemented.
- [x] RF11.2 gate passes.
- [x] RF11.3 runtime integration implemented behind feature guard.
- [x] RF11.3 gate passes.
- [x] RF11.4 legal enumeration benchmark built and run.
- [x] RF11.4 gate passes or records no-improvement decision.
- [x] RF11.5 production guard decision recorded.

## Current Implementation Result

Verification commands:

```powershell
py -3 -m pytest tests/test_rf11_0_legal_unit_index.py tests/test_rf11_1_legal_evidence_pack.py tests/test_rf11_2_citation_auditor.py tests/test_rf11_3_runtime_integration.py tests/test_rf11_4_legal_enumeration_benchmark.py tests/test_rf11_5_production_guard_decision.py -q

py -3 -m traffic_eval.gates.rf11_0_legal_unit_index_gate --corpus data/laws/runtime/corpus/current/corpus_v1_chunks.jsonl --out-dir data/laws/runtime/legal_index/current --ci
py -3 -m traffic_eval.gates.rf11_1_legal_evidence_pack_gate --ci
py -3 -m traffic_eval.gates.rf11_2_citation_auditor_gate --ci
py -3 -m traffic_eval.gates.rf11_3_runtime_integration_gate --ci
py -3 -m traffic_eval.gates.rf11_4_legal_enumeration_benchmark_gate --ci
py -3 -m traffic_eval.gates.rf11_5_production_guard_decision_gate --ci
```

Results:

- RF11.0: `rf11_0_legal_unit_index_pass_with_warnings`
- RF11.1: `rf11_1_legal_evidence_pack_pass`
- RF11.2: `rf11_2_citation_auditor_pass`
- RF11.3: `rf11_3_runtime_integration_pass`
- RF11.4: `rf11_4_legal_enumeration_benchmark_pass`
- RF11.5: `rf11_enable_for_legal_location_queries`
- Tests: `23 passed`

RF11.4 currently runs a deterministic smoke benchmark over the generated RF11.1/RF11.2 artifacts. This is sufficient for the RF11.5 limited-scope decision, but not sufficient to enable RF11 for all answer generation. The all-traffic decision still requires a larger official benchmark, as described above.

## Final Success Criteria

RF11 is successful only when:

- RF11.1 evidence pack passes.
- RF11.2 citation auditor passes.
- RF11.3 runtime integration passes.
- RF11.4 benchmark passes.
- invented citation count is `0`.
- citation audit pass rate is at least `0.98`.
- enumeration completeness is at least `0.90`.
- required fact coverage is at least `0.90`.
- no regression versus RF10.3/RF10.4 answer quality is observed.
