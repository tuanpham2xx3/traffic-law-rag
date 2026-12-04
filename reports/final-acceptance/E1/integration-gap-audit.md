# E1 integration-gap audit

Date: 2026-10-04. Scope: read-only review of the new shadow contracts and their
relationship to serving. This document does not approve promotion or certify a
release. The new 10-case completeness experiment was not finished when this
audit was written; its scores must be read from a separately pinned result.

## What the contracts establish

- `proposition_review.validate_partition` establishes exact full-draft character
  coverage. Its independent reviewer rechecks extracted labels, including claims
  the extractor marked conversational. It does not prove that partition labels,
  actor/action relationships or semantic support are correct.
- `proposition_review.validate_review` requires all segment IDs and exact quotes
  from actual cited, admitted source bodies. It rejects missing checks, invented
  citation IDs and inexact provenance. A correct exact quote can still be paired
  with a wrong actor, number role or assertion if the reviewer misjudges semantics.
- `answer_completeness` independently extracts query obligations without seeing
  the draft or Gold. It pins question/context inputs, requires every obligation
  ID in the final review, and requires source bindings for legal addressed/partial
  content. Missing and not-answerable remain unresolved, not full successes.
- Exact query/context origin quotes do not prove a request was interpreted
  correctly or that every requested intent was extracted. Matching an expected
  count of two is not a semantic extraction audit.
- All these outputs explicitly remain advisory. Neither contract has a serving
  import or permission to bypass the current hard guard. Unit tests protect the
  contract implementation, not population-level legal accuracy.

## Concrete prerequisites still blocking safe serving

1. **Semantic actor/action/condition verification:** the validators cannot
   deterministically distinguish "Bộ Tài chính" from "Bộ Xây dựng" when the model
   supplies an exact but irrelevant source quote and says supported. Likewise a
   quote containing the right number is not proof it applies to the right vehicle.
   Paired role, polarity, exception and condition controls plus repeated borderline
   runs must be evaluated before considering any change to the hard guard.
2. **Independent intent identity and omission checks:** an extractor could produce
   two duplicated or narrowed intentions and satisfy a count-only metric. Audit
   request meaning, original scope and necessary conjunctions separately. The new
   controls test five top-level paired intents, not all natural-language inputs.
3. **Unasked additional claims:** completeness alone can pass while the draft
   invents an additional legal statement. Whole-answer proposition review must
   remain a separate, compulsory check; successful completeness cannot compensate
   for unsupported assertions.
4. **Conversational masking:** a model could label a legal query conversational.
   The JSON kind field is not trusted intent evidence. The final whole-answer
   reviewer must recheck actual text; conversational fallback must never produce
   factual legal advice without sources.
5. **Partial and not-answerable semantics:** exact draft snippets cannot prove a
   limitation is justified. Not-answerable is a local evidence judgment, not proof
   that no governing law exists. Partial results require supported retained facts
   plus an explicit unresolved intent, not a generic refusal or full-pass score.
6. **Caller-established context provenance:** the extraction contract accepts
   allowlisted context records, but it cannot establish guest ownership or turn
   trust. Serving must build context from the current owned session only, separate
   user facts from assumptions, and never copy an earlier bot's unsupported answer
   into trusted legal evidence. Follow-up after refusal and corrections need tests.
7. **Numeric semantics:** lexical value/unit/operator checks do not verify roles
   or applicability. Working/calendar days, area versus length, fraction scores,
   references and exceptions require source-scoped controls. Any uncertainty must
   remain explicit; a lexical match must not waive an existing semantic failure.
8. **Input drift and provenance:** bind draft, question/context, admitted evidence,
   actual citations, headings, model/prompt/contract versions and every effective
   normalization to one request. Serving caches need the same identity. Technical
   normalization may strip outer quote whitespace only when the result remains an
   exact source substring; preserve original failure and normalization audit.
9. **Model/provider failure:** missing outputs, malformed JSON, timeout and 429
   currently appear as offline failures. No serving state machine, cancellation,
   bounded queue, deadline or recovery contract has been implemented by these
   shadow modules. Do not interpret provider failure as out-of-domain law.
10. **Performance and operational evidence:** additional planner and verifier
    calls can multiply latency/token usage. Existing single-call P50/P95 numbers
    are not end-to-end chat measurements. Measure the complete candidate path,
    repair path and 1/5/10 guest load before choosing production budgets.
11. **Evidence validity limits:** source-hash correctness is not original PDF/OCR
    correctness, amendment applicability or current-law validity. Declare the
    corpus/time boundary; do not fabricate effective/expiry dates. PDF citation
    correctness and inline viewer behavior still need release-specific audit.
12. **Matched quality comparison and release safety:** the existing full90 gate
    was previously FAIL. A 10-case success cannot replace E2's full90, new80 paired
    drafts,20 journeys, retrieval/rerank metrics or E3/E4 deployment gates. Confirm
    live version/manifest independently; local code cannot be assumed to match it.

## Possible bounded integration architecture, after evidence gates

1. Owned session context and user input enter a structured interpretation layer.
   It may propose scope and separate assumptions, but cannot answer legal questions
   from its own knowledge. Query obligation extraction is independent of the draft.
2. Retrieval/admission produces source-bound evidence and source identities.
   Grounded synthesis receives only the admitted pack, question and explicit scope.
3. Independently partition the entire produced draft and review all claims against
   actual cited sources. Independently review coverage against the previously
   extracted query obligations. Keep numeric/source checks as distinct signals.
4. A candidate is not promoted merely because both models vote pass. Define and
   version the decision contract after E2. Until then, these checks run shadow-only
   and the pinned serving guard remains unchanged.
5. If an intent is unresolved, one protocol-bounded source-only repair may be
   considered. It must retain verified facts, disclose missing facts/evidence, and
   be rechecked for both whole-answer support and completeness. No repeated
   best-of generation, assumption invention, universal legal fallback or loop.
6. Exhausted budget or provider error produces a distinct technical/partial state
   preserving conversation context. An existing pinned safe response may be used
   only if it passes its own unchanged checks for this same input/evidence; never
   use another user's answer or ungrounded earlier answer as fallback.
7. Deploy only via default-off candidate flag with pinned release artifacts,
   cancellation/deadline handling and a tested rollback. Freeze the total calls,
   retry/repair count, tokens, context and time budget before live acceptance.

## Evidence interpretation

The new module has57 contract tests; its combined local suite with proposition
and requirement contracts has197 passing tests. These are not full BE/FE suites.
The existing source-disjoint20 paired proposition controls and the new10 paired
completeness drafts answer different questions: support of written statements
versus coverage of requested intentions. Neither is an end-to-end answer-generation
or retrieval benchmark. Preserve original denominators, raw failures and repaired
results separately. E1 remains a research gate until independent extraction audit,
omission results and all applicable counterexamples are reviewed; full E2 remains
separate and cannot be inferred from these small sets.
