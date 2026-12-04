# Next direction after the failed canary

Do not train reranker, prune citations or lower overlap thresholds to hide these
failures. Oracle-evidence canary already contains the relevant source bodies.

## 1. Separate intent from answer support

Keep the intent layer for requested topics, uncertainties and conversation.
Do NOT require every query phrase, input number or target locator to appear in
one source leaf to establish answer truth. Independently extract/check every
actual answer proposition, including extra unrequested assertions.

## 2. Typed source-relative facts

For each proposition bind subject/class, action/result, condition, exception,
value+unit+role+comparator, governing/target provision and source edition.

- User scenario22/25 != statutory minimum21/25. Comparing them requires an
  explicitly scoped calculation, and the fatal-question exception remains.
- General effective date != exception effective date. Match each date to its
  source-bound target, never a global set of numbers anywhere in the citations.
- Result negation (not counted as passing) != generic prohibition/permission.
- Heading context is separately pinned, never forged into a body quote.
- Cross-clause support requires explicit links and the same subject scope.
- Unverified timeline stays unverified; source-relative statements are not a
  certificate that every old clause remains applicable today.

Structured model judgments remain untrusted/advisory. Server checks must enforce
exact spans/provenance, complete draft coverage, typed consistency and known
contradiction controls. Missing or ambiguous fields remain unknown; do not create
a hard decision by renaming a model vote.

## 3. Response policy

Render complete verified units; preserve verified parts with a named gap. For
uncertain applicability, a separately labelled exact source excerpt may be
useful, but it cannot masquerade as a personalized legal conclusion or full
answer. Keep sessions/context after partial/evidence-gap/true refusal outcomes.

## 4. Acceptance before expansion

- Existing16 contrasts: no false accepts; restore the3 exact supported controls
  without dropping exceptions/class scope.
- Add and lock adversarial date swaps, input-vs-norm quantity laundering, wrong
  class/unit/comparator, quoted/disclaimed statements, source/heading/context
  mutations, and incomplete review mappings.
- Re-run the frozen12 canary without rewriting questions/Gold. Require at most2
  unresolved possible false refusals, no observed negative-control false accepts,
  and no unknown review records treated as passes before expanding remaining48.
- All60 are synthetic source-relative development cases, not independent Gold
  or a population accuracy estimate. Independent review/holdout remains needed.
- Measure full retrieval, per-claim citations, actual multi-turn session behavior,
  latency/resource/security/PDF E2E only after the unit gate is suitable.

## 5. Deployment

Port narrowly into the confirmed live release with flags, release/code hashes,
separate cache identity and rollback. Do not deploy the older local tree wholesale.
