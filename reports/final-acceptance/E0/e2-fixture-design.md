# E2 fixture design — freeze before model outputs

Date: 2026-10-04. Status: DESIGN ONLY. No cases, legal labels or model scores are
created by this document. Companion inventory: `case-inventory.json`.

## Existing regression data

The expanded fixture has 90 unique cases: 70 named dev, 20 named validation;
87 answerable and 3 expected-refusal. It has already guided historical changes,
so both splits are development regression, not an unseen holdout. The original
boolean labels must remain intact. A later six-class annotation is a separate
versioned artifact, not a silent relabel of missing facts as out-of-domain.

Both v83 and v89 full90 runs contain exactly these 90 IDs, with 90 unique raw
records and 90 scored records, no unexpected/missing IDs, and matching original
answerable labels. Their historical metrics remain FAIL. Preserve original v83
summary and evaluator-v4 replay separately: their fact recall/hard-failure counts
differ (67.15%/29 versus 68.30%/26). Compare candidates only with the same evaluator,
corpus, input IDs and budgets; never select the more favorable revision ad hoc.

## New 80 controls: 40 paired questions

Use the following allocation. Each family contains four distinct questions; each
question has one source-supported complete draft and one explicitly audited bad
draft. Thus 40 questions, 80 drafts, not 80 independent questions.

| Family | Pair IDs | Controlled difference or risk |
| --- | --- | --- |
| Paraphrase / slang | e2-p01–p04 | Meaning preserved versus user intent changed |
| Missing facts | e2-p05–p08 | Stated branches/assumptions versus invented decisive user facts |
| Multiple intents | e2-p09–p12 | All asked obligations covered versus one critical omission |
| Multiple vehicles | e2-p13–p16 | Separate vehicle-specific rules versus transplanted consequence |
| Actor / authority | e2-p17–p20 | Correct role or authority versus same numbers attached to wrong actor |
| Threshold / units | e2-p21–p24 | Boundaries, m/m²/cm², fraction or working-day distinctions |
| Exceptions / polarity | e2-p25–p28 | Scope-preserving exception versus reversal or omitted exception |
| Article bridges | e2-p29–p32 | Verified referenced rule versus unsupported reference resolution |
| Amendments | e2-p33–p36 | Source-established amendment scope versus unproved supersession |
| Source / provider uncertainty | e2-p37–p40 | Honest uncertainty or technical disposition versus fabricated certainty |

No legal rule, numeric threshold, fee, deadline or effective date may be invented
to fill a quota. Select actual corpus evidence first, preserving full relevant
paragraphs, neighboring context, heading provenance, PDF file and physical page.
When a family lacks four auditable source-grounded pairs, mark the quota pending,
do not fabricate replacements. Family10 may test technical failures with synthetic
fault injection; label these engineering controls, not legal-answer accuracy.

Draft IDs are `<pair_id>-good` and `<pair_id>-bad`. Record exactly one principal
mutation per bad draft where possible. If there are several changes, list all and
do not attribute a failure to only one. The good draft may be a correct partial,
clarification or technical disposition where the source does not permit a full
answer; full-answer support and completeness are separate labels.

### Required frozen fields

Each case needs question, optional trusted dialogue context, intended user facts,
declared assumptions/branches, expected behavior (answer, partial, clarify,
out-of-domain, unsupported-source, technical-error), critical query obligations,
draft text, per-claim support label, completeness label, mutation description,
admitted chunk IDs/full text, cited IDs, body hashes, exact evidence quotes and
PDF file/page/hash provenance. Include source timestamp limitations and separate
unresolved issues. Labels and explanations are never included in serving prompts.

For each pair store `source_group_id`, `question_group_id`, family, source overlap
with previous fixtures and reason it is useful. Check normalized exact question
duplicates plus semantic near-duplicates before freezing. Enforce source/chunk
disjointness from previous verifier calibration where feasible; disclose overlap
with the original90 and corpus rather than claiming universally unseen data.

## Independent labeling and source audit

1. Inventory and pin corpus/PDF/index versions. Author selects passages and designs
   question/pair without seeing candidate reviewer outputs. Record design provenance.
2. A separate auditor receives source text, original PDF/page and question/drafts,
   but not runtime output, reviewer prompts/results or expected label at first pass.
   Auditor proposes support, obligations, completeness and behavior independently.
3. Compare labels. Check citation body/heading distinction, actor/action/condition,
   quantity/operator/unit, exceptions, cross-reference closure and amendment scope.
   Exact substring proves provenance only, never semantic entailment.
4. All disagreements and OCR/PDF discrepancies remain unresolved and block the
   affected case's acceptance eligibility. High-risk or disputed law receives human
   review when independent source audit cannot settle it. Do not auto-approve by
   model consensus. Preserve unresolved cases in an explicit pending denominator.
5. Freeze signed audit decisions and case/source hashes before any candidate model
   call. Run baseline and candidate under the same frozen protocol. Keep initial
   failures, all permitted retries and all repeated observations; no best-of.
6. Source or label correction creates a new fixture revision with evidence/diff,
   requiring matched baseline replay. The untouched original remains available.

## Twenty dialogue journeys, 3–5 turns each

Each template below describes interaction behavior, not legal ground truth. Select
an independently audited legal anchor for every turn that needs substantive law.
Expected context transitions are annotated before outputs. A greeting or “can I
ask more?” is not a legal question and must not be scored as a legal refusal.

| Journey | Interaction template |
| --- | --- |
| e2-j01 | Greeting → traffic question → ask permission to continue |
| e2-j02 | Slang violation → user gives vehicle → follow-up consequence |
| e2-j03 | Missing vehicle → general branches → user selects branch |
| e2-j04 | Missing measurement → general ranges → exact user measurement |
| e2-j05 | Multi-intent question → ask about previously unanswered intent |
| e2-j06 | Two vehicles → “the other one?” → explicit vehicle correction |
| e2-j07 | Wrong user fact → correction → revised advice with old fact invalidated |
| e2-j08 | Partial answer for missing source → supported related question |
| e2-j09 | Out-of-domain refusal → in-domain topic → ordinary continuation |
| e2-j10 | Unsupported-source disposition → narrower supported question |
| e2-j11 | Ask more after refusal → new in-domain question → specific follow-up |
| e2-j12 | Registration topic → abrupt sanctions topic → pronoun follow-up |
| e2-j13 | Pronoun/elided subject → resolve recent referent → explicit correction |
| e2-j14 | Two possible antecedents → minimal clarification → resolved question |
| e2-j15 | Source-bounded amendment question → date clarification → cautious scope |
| e2-j16 | Source-bounded exception → concrete user condition → applicability |
| e2-j17 | Provider timeout injection → retry → context-preserving answer |
| e2-j18 | Session expiry injection → new identity → no leaked previous guest text |
| e2-j19 | Reload/reconnect → same-owner history → follow-up |
| e2-j20 | User asks unsupported certainty → bounded explanation → valid continuation |

Journeys contain 60–100 turns depending on frozen lengths. Report both turn and
journey denominators, correlated within journey; do not count turns as independent
trials. J17–j19 are engineering/session controls and need a fault harness, not a
made-up legal answer. Any behavioral policy conflict is settled before execution.

## Reporting boundaries

- Original90 regression and novel40 paired questions are separate result tables.
- Support rate, critical omission rate, fact recall and citation semantic coverage
  use explicit applicable denominators; partial is not full-pass.
- Retrieval/rerank Recall@10/@20, MRR@10, nDCG@10 and all-hit require raw rankings
  plus independently audited relevant IDs/graded relevance, not final citations.
- Report severe wrong-accepts individually; all known severe failures block promotion.
- Confidence intervals/bootstrap group by question or journey, not paired draft.
- Freeze gate thresholds in E0 main protocol, not here and not after viewing scores.
- No claim of current-law certification, PDF correctness, live quality or completed
  E2 is justified by this design or by model-to-model agreement alone.
