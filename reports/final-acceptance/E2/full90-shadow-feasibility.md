# Full90 fresh grounded shadow: feasibility audit

Date: 2026-10-04. Read-only code inspection; no model calls, benchmarks, deployment
or reported new scores. Remaining iteration budget supplied by main: **at most
200 provider attempts**, including errors/retries. This is not enough to execute
the complete new generation + independent intent + support + completeness + repair
pipeline for90questions.

## Reusable components and their actual limits

| Component | Useful existing behavior | Limit requiring explicit handling |
| --- | --- | --- |
| `RuntimeRetriever` / `RuntimeRetrieverConfig` | Actual original-question retrieval, candidate pool, ranked IDs and optional ONNX reranker | Default reranker is off. Pin all settings/model hashes and raw ranks; do not assume defaults reproduce live. Existing router/profile targets are pre-existing development choices, not fresh Gold input. |
| `semantic_shadow_prepare` | Planner reads only question; `retrieve_aspects` combines original and query-derived retrieval; `bounded_sources` selects actual retrieved eligible bodies | CLI currently requires explicit case-ID list, creates baseline and per-aspect assessor jobs, and defaults to3research cases. No create-only full input/code/prompt manifest. Planner max4aspects. Both assessment variants double calls. |
| `semantic_coverage.verified_support_pack` + `synthesis_prompt` | Exact extractive support/source context, independent aspects, partial evidence-gap guidance, structured answer/citations | Needs prior validated planner AND assessor output. Source votes advisory. `source_context_for_quote` may fall back to quote-only context for paragraphs>2500chars, dropping surrounding conditions; flag needs review. Body-only evidence payload omits article headings. |
| `semantic_shadow_synthesis` | Fresh synthesis from assessed actual source packs; Gold loaded only in report stage | Silently skips unsuccessful assessor outputs during prepare and reports only synthesis contracts; full90denominator adapter must preserve skipped planned cases. Existing writers overwrite files. Not a complete verifier/citation/intent review. |
| `requirement_shadow` / `requirement_ledger` | Source ledger, independent requirements review, at most one repair, recheck | A ledger measures listed requirements inside assessed source contexts, not every user intent or every written extra claim. All stages add calls; existing reporting requires particular source artifacts and Gold IDs and is not create-only/prompt-hash-pinned like newer drivers. |
| New `proposition_review` + create-only shadow driver | Whole-answer support, exact source/heading/draft provenance, independent model review | New validated support semantics still advisory. Deterministic whole-draft partition can avoid extraction calls but must be separately declared; not evidence of model claim-extraction completeness. |
| New `answer_completeness` + create-only shadow driver | Independent question/context obligations, final coverage review against actual draft/citations/sources | Requires separate extraction and review calls. A support pass does not replace completeness; count agreement alone is not intent correctness. |
| `semantic_shadow_worker` / Daytona transfer wrapper | Existing isolated Antigravity transport, per-job raw result/prompt identity/usage/error | Freeze unique immutable run/output paths; no serving provider switch or runtime restart. Preserve all failed attempts and transport failures in the planned denominator. |

The runtime implementation is `traffic_rag/runtime/__init__.py`, not a hypothetical
`runtime/core.py`. `ProductionRuntime.answer` includes routing, RF15 leaf behavior,
reviewed answers, caches, evidence gates, synthesis and verification. Calling the
retriever plus a shadow prompt does **not** exercise that complete serving flow.
Calling `answer` with live credentials could make extra planner/retry calls and use
reviewed deterministic paths, so it cannot guarantee fresh generated90drafts or the
200-attempt cap without a dedicated instrumentation adapter.

## Minimal no-Gold-source workflow

1. **Freeze questions only:** copy just `{id, question}` from the exact90-case
   inventory. Evaluation labels/facts/expected legal units are separate files used
   only after generated artifacts are frozen. The synthesis/repair provider must
   never receive Gold source IDs, facts, answers, reviewer expected labels or a
   target-specific source pack assembled from Gold.
2. **Retrieve from actual input:** reuse `RuntimeRetriever.retrieve(question)`
   with pinned corpus/config/reranker settings. Save original ranked candidate IDs,
   scores/ranks, filters and source record hashes. Admit only IDs actually returned
   by that run and the declared bounded-source eligibility policy. No supplementation
   from Gold or selection by which answer scores better. Freeze source pools before
   generation. Avoid running planner/per-aspect retrieval if its calls are not in
   this iteration's protocol.
3. **Fresh grounded drafts:** reuse `_prompt`'s existing legal evidence construction
   or a versioned minimal grounded draft adapter, with actual allowed citation IDs
   and admitted source bodies only. Preserve article/vehicle headings as separately
   pinned context. If adapting the refusal instruction to allow supported partial
   answers, freeze that generic prompt version before outputs; label as a candidate
   component experiment, not unchanged production behavior. Do not pretend an
   unassessed raw source pack is a `verified_support_pack` with supported statuses.
4. **Validate before downstream jobs:** use `validate_structured_response`, citation
   admission checks and exact source identity. Record bad JSON/provider error/unknown
   citations/empty answer for the original case, not silently drop it. Run the
   existing hard verifier offline and record its result; new advisory review cannot
   override it or serve a candidate answer.
5. **Independent source support:** reuse the new whole-answer reviewer on the actual
   generated text and cited admitted sources. A protocol-declared deterministic
   whole-draft factual partition avoids a separate model extraction call while
   still requiring the reviewer to check every clause. Keep original errors and
   any explicit permitted technical boundary normalization separately.
6. **Evaluate after freeze:** scorer alone can load original Gold facts/citation
   targets for recall/precision and compare with frozen generated drafts and actual
   raw ranks. New source support, citation legal-unit IDs, exact chunk identity and
   user-intent completeness remain distinct. Heuristic fact scores are not certified
   legal accuracy. Do not replace the original90 denominator with only drafted or
   reviewer-successful cases.

## What fits in200attempts, and what does not

| Proposed bounded run | Maximum attempts | What it establishes |
| --- | ---: | --- |
| Fresh drafts for all90questions |90| Actual source-pack-conditioned generation; failures remain in90denominator |
| One whole-answer support review per generated case |90| Up to90support judgments; fewer if generation contract fails, never remove failed original cases |
| Independent obligation extraction + completeness review for a preselected10-question stratified diagnostic subset |20| Limited10-question intent/coverage diagnostic, not full90completeness |
| **Maximum** |**200**| Component shadow only; no repairs/retries and no matched fresh baseline generation |

Preselect the diagnostic10 before scores, using declared categories rather than
choosing only candidate failures. Freeze its rationale and input allowlist. All200
slots include provider failures; no replacement calls beyond cap. If code/preflight
is not ready, do not consume calls just to produce an apparently full result.

A proper full90 fresh synthesis + independent query extraction + source support +
completeness review requires **at least360attempts** before a model partition,
planner, source assessor, retry or repair. The old planner→assessor→synthesis route
alone is at least270calls for one assessment variant; the existing two-variant
prepare flow is360calls before final reviewers. Therefore a claim of full90new
pipeline acceptance within200would omit essential stages or reuse artifacts;
either must be explicitly described, not hidden.

A repair-inclusive workflow is feasible only on a smaller predeclared subset. Reuse
`requirement_shadow.repair_prompt` after source-ledger validation and review, then
recheck both support and completeness once. Do not call repair on all90under this
cap, splice best drafts across runs, or obtain missing evidence from Gold. The
suggested200-call design intentionally reserves **no repair calls**.

## Blocking implementation/measurement gaps before executing

- A create-only full90 preparation adapter is needed. It must pin fixture,
  original90IDs, corpus, ranks, source selection, code/model/prompt hashes and stage
  budgets; current older CLI writers are not safe acceptance artifacts as-is.
- Actual local vs live retrieval/reranker versions and dependency/model artifacts
  must be verified. A BM25-only local run must not be described as the live reranked
  pipeline. Named source references already encoded in the existing retriever need
  disclosure as legacy development logic, not evidence of independent held-out recall.
- Generation/source/heading schema needs explicit alignment. Body truncation in
  `_prompt` and `source_context_for_quote` can omit required qualifiers; retained
  text and truncation indicators must be pinned and checked, not silently treat the
  full corpus body as what generation saw.
- Full90includes expected answer/refusal/clarification/partial/technical states.
  The basic shadow answer/citations schema lacks a robust independent disposition
  classifier. Do not infer all empty-citation answers are lawful refusals or mark all
  model drafts `refused=False`, as some older report paths do.
- The source ledger alone does not inspect extra unrequested legal claims; the
  whole-answer support review remains required. Conversely support-only grading
  does not discover omitted requested intents. This iteration's subset does not
  solve that gap for all90.
- Existing stored v83answers are not automatically a matched fresh baseline. Pin
  which baseline conditions differ; within200there is no budget for90baseline
  generation plus90candidate generation plus both complete independent reviews.
  No causal improvement claim without matched data/settings/scorers.
- Retrieval MRR/Recall/nDCG need full raw ranked outputs; generated citation lists
  cannot substitute for ranking metrics. Live endpoint, guest identity, UI/PDF,
  security, latency/capacity and conversation journeys are separate later tests.

Decision: **feasible as a bounded fresh-generation/source-support research replay
after the small adapter/preflight is completed; infeasible as full end-to-end90case
new-pipeline acceptance within the current200attempt cap.** This memo changes no
plan gate, threshold, serving guard or existing result.
