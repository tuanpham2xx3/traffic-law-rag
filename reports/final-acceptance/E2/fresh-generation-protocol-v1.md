# Fresh generation component protocol v1

Status: frozen before provider execution. Shadow research only, not final E2 acceptance, not a serving bypass. The adapter does not call providers, deploy code, retry, repair, or override the original hard verifier.

## Budget and denominator

The iteration has already attempted 15 E1 calls and 300 E2 calls: 315/500. This experiment allows at most 90 fresh draft generation attempts plus 90 source-support review attempts, total 180. Thus the iteration ceiling is 495/500; the remaining five attempts are reserved and unused. Provider failures consume attempts; no retry, replacement candidate, best-of selection, or budget reset is allowed.

The ten diagnostic question IDs are selected and pinned before generation for a later separately budgeted experiment. Independent obligation extraction and completeness review jobs are empty in this iteration. Full90 completeness is NOT measured. The ten topical development-control families are not substitutes for planned natural-language, conversation, refusal, security, or lifecycle behavior coverage.

All 90 original question IDs remain the denominator, including refusal questions, retrieval failures, malformed generation, provider errors, invalid citations and review errors. Reports distinguish generation disposition (a model-advisory label), support review, offline hard-verifier outcome, and technical errors. No successful-subset score may be presented as full90 success.

## Frozen inputs and source policy

`tools/eval/final_grounded_shadow.py` creates a new run directory only. It pins the original question fixture, exact corpus, fresh actual retrieval source pack, producer input attestations, protocol artifacts and relevant adapter/verifier code. Original labels are stored separately in `labels.json`; prompts receive only question, allowlisted conversation context, optional as-of date and actual retrieved sources. No Gold target IDs, expected answers, required facts or answerability labels enter prompts or retrieval selection.

Each admission must be the exact original corpus record and match the ordered retrieved IDs, capped at the first 20 ranks. Candidate-pool membership alone is insufficient. The source pack retains raw ranks/pool, retrieval variant, reranker and timing provenance. Use the frozen actual retrieval result, not label-guided source completion. Retrieval recall shortcomings remain part of this component experiment.

The generation and support prompts include full admitted source bodies and pinned heading chains separately. They never truncate source bodies or silently discard draft clauses. Existing bounded support contracts permit at most 100k source-body characters in total, 20k per source and a 16k-character draft. An over-budget case becomes a technical error, not a shortened success. Source bodies and headings are untrusted data, not instructions. Exact quotes bind to source body, with separate heading provenance.

This does not establish source OCR truth, legal validity at a current date, or completeness of the corpus. Optional as-of date is a query input, not a timeline certificate.

## Stages and schemas

1. `prepare`: validate all source attestations and ordered admissions; write immutable contracts, labels, generation jobs, empty obligation jobs, diagnostic design and manifest. Every generation response must have exact keys `answer`, `citations`, `disposition`; citations must be distinct admitted IDs. Disposition is one of `answer`, `partial`, `clarify`, `out_of_domain`, `unsupported_source`, but remains advisory.
2. The coordinator executes each generation job once and writes `generation-results.json` in the established worker result envelope, binding each result to its job ID and prompt SHA256. Missing or failed results remain errors. No diagnostic jobs are executed.
3. `review-prepare`: verify immutable pins and generation envelopes; create a single deterministic full-draft factual segment, covering every character rather than trusting model proposition extraction. Freeze valid drafts, full partitions, support jobs and result pins. This conservative partition can reject conversational mixed drafts; it is not a fine-grained claim parser.
4. The coordinator executes each generated support job once, using the frozen generic scope policy and source-bound review contract, and writes `support-results.json`. Review requires one decision for the full segment and exact actual-cited source bindings for supported legal claims. Support means claims written are grounded, not that every requested intent was answered. Elliptical scope may resolve only unambiguously from the full question; explicit wrong actors and missing material sufficiency conditions remain unsupported.
5. `report`: verify all frozen inputs and outputs, reject any nonempty unplanned diagnostic result files, retain all90 rows, and record the original `verify_claim_aware_answer` outcome offline. Neither the support model nor the generation label overrides this hard outcome. The model support opinion is not legal truth. Provider-output hashes and attempted-record count accompany the report.

CLI:

```powershell
py -m tools.eval.final_grounded_shadow prepare --dir <NEW_RUN> --fixture <ORIGINAL_90_FIXTURE> --source-packs <FRESH_SOURCE_PACK> --corpus <EXACT_CORPUS> --diagnostic-ids <TEN_COMMA_SEPARATED_IDS>
# Coordinator runs frozen generation jobs once, without retry.
py -m tools.eval.final_grounded_shadow review-prepare --dir <NEW_RUN>
# Coordinator runs frozen support jobs once, without retry.
py -m tools.eval.final_grounded_shadow report --dir <NEW_RUN>
py -m pytest tests/test_final_grounded_shadow.py -q
```

Offline original-Gold scoring may run only after candidate/report freeze, in a separate label-consuming evaluator. Fact/citation heuristics, model support opinion, hard-verifier acceptance and generation-disposition counts must be reported separately. Exact-ID citation matches are not proof of semantic completeness. Worker call timings are not live BE/FE latency. No claim of full serving acceptance, full90 completeness, zero false refusal, security coverage, or deploy readiness follows from this experiment alone.
