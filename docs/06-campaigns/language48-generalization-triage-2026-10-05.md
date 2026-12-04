# Language48 generalization triage — 2026-10-05

Read-only inspection of `reports/end-flow-v1/language48-scope-v1/generated.json` and `cases.json`. No source edits, regenerated answers, provider calls or gate changes by this audit. Support/completeness review is a separate campaign; pending/advisory review is not a legal certificate.

## Observed stop-rule result

- 48 valid generated records: **34 answered,13 evidence gaps,1 partial** under the frozen legacy per-unit policy.
- Typed repair candidate adds **0 repairs** on these48, despite repairing3 earlier canary cases.
- Every one of the13 blocked drafts already cites admitted evidence.
- Actual blocker codes: **12 claim-citation-missing,1 unsupported polarity;0 unsupported-number,0 no-citation**.
- These are policy/component outcomes, not population accuracy, retrieval scores, live false-refusal rates or current legal validity.

This is a **generalization failure of the narrow repair route**, not evidence that all13 drafts are wrong or all13 should be approved. Do not extend Gold-specific question/prose grammars until these cases pass. Preserve this frozen test and stop promotion of the current narrow approach as a general solution.

## Exact blocked IDs and evidence-based diagnosis

| ID | Recorded blocker | Source inspection / unresolved question |
| --- | --- | --- |
| `pack1-n4` | claim mapping | TT79 Article38(2)(b) expressly repeals Article2 TT28. Query's target Article2 is not the source's own Article38 locator. Draft names the repealing instrument using metadata; source contains the operative repeal relation. |
| `pack1-n14` | claim mapping | Same explicit repeal source. Broad “nội dung liên quan” needs an independently scoped completeness check; the draft largely repeats target description and does not clearly name the repealing TT79. Do not declare full-answer correctness from word overlap. |
| `pack1-n18` | claim mapping; contextual input | Explicit repeal relation exists. Context discusses instrument validity but does not itself prove current applicability. Draft normalizes source's malformed date wording; this is not a numeric-gate failure. |
| `pack2-n2` | claim mapping; class ambiguity | Cited TT65 Article6(3)(c) contains B20minutes/30questions/27threshold/fatal rule. User says B2/B; no cited bridge establishes B2-to-B equivalence. Qualified B answer may be useful, but complete user-class coverage is unverified. |
| `pack2-n3` | claim mapping; action distinction | LAW Article58(3) expressly permits participation in the knowledge check after at least6months. User asks when they can register. Participation and registration timing must not be silently equated. |
| `pack2-n14` | claim mapping; modality | TT65 Article6(5)(b) expressly contains the two checks, sequencing and1year preservation. Query's “phải kiểm tra” is not answered by a keyword-only mandatory-modality match. Amendment/current applicability is separate and not established by this source alone. |
| `pack2-n18` | unsupported polarity | Same source expressly preserves passed theory for1year if simulation fails. Draft's “không bị hủy” is a scoped logical interpretation of retention, not an arbitrary negation licence. Context states theory was passed. Temporal/amendment applicability still remains separate. |
| `pack3-n4` | claim mapping; referenced target | ND165 Article55(1)(b) expressly directs the PPP authority to act under Article48 LAW. Source's own locator55 differs from referenced target48; PPP abbreviation needs a structured subject interpretation. |
| `pack3-n5` | claim mapping; document ambiguity | LAW Article88(2) expressly gives the date for Article10(3). Source locator88 differs from target10. User's generic “luat giao thong2024” does not independently resolve the correct law; a deictic “Luật này” answer does not fix that. |
| `pack3-n12` | claim mapping; comparison | ND165 Article55(1)(a/b) contains separate public-investment and PPP branches. Source procedural instructions need not literally say “thủ tục”. Both comparison arms and their authority/action relations must be covered independently. |
| `pack3-n13` | claim mapping; possible incompleteness | ND165 Article56(2) expressly says authority must determine investment form **before**31/12/2025. Source says only “cơ quan có thẩm quyền”, not a named agency. Draft repeats that phrase; it does not fully resolve the requested “cơ quan nào”. |
| `pack3-n19` | claim mapping; follow-up | Same source supplies the deadline even though its sentence does not literally contain “thời hạn”. Context links the already-operating motorway and undefined investment form. Preserve comparator `before`, not `on or before`. |
| `pack3-n20` | claim mapping; contextual reference | ND165 Article55 public-investment source contains the relevant investment action; instrument identity comes from trusted metadata. Previous turn references LAW Article86 delegation. A verified document/action bridge is needed, not source-word matching against “văn bản nào”. |

Thematic partition of13: repeal3; exam/restoration4; motorway5; exceptional-date1. Four blocked cases carry prior context: `pack1-n18`, `pack2-n18`, `pack3-n19`, `pack3-n20`.

No blocked draft was classified here as wholly lacking legal evidence. That does **not** mean all statements and requested facts are proved. At least the class, registration-action, document-identity and named-authority issues above are genuine scope/completeness risks, not reasons to bypass verification.

## The separate partial case

`pack3-n8`: broad request “Quy định đối với trạm dừng nghỉ?”. Draft explicitly limits itself to the admitted transitional investment-form/deadline source and states that broader standards/operation information was not supplied. The legal unit passes legacy checks and stays **partial**. Do not turn this into a full answer just to improve a completion percentage; source absence is relative to this admission, not proof the entire corpus has no such rules.

## Why the current approach does not generalize

1. Legacy mapping uses query phrases/modalities, own-location hints and lexical requirements as proxies for evidence relation. Here `Điều2/10/48` are target references; `thời hạn`, `thủ tục`, `GPLX` or `phải` need not occur literally in the governing source sentence.
2. Generated natural language varies broadly; full-prose/query grammars only cover isolated forms. More paraphrase strings do not solve document identity, relation direction, user action/class scope or multi-intent omission.
3. One model obligation can contain multiple requested facts. Its exact span/hash proves provenance, not semantic completeness. The90 reused development cases and this small three-pack expansion cannot certify population behavior.
4. A whole-unit boolean rejection discards supported facts together with incomplete/unknown parts. This makes a source gap, scope ambiguity and lexical mapping failure look identical to the user.

## Systemic next direction — not per-Gold phrase patches

1. **Structured query interpretation:** user-origin spans plus actor/class/action/purpose/comparison/target-document references, with explicit unknowns. Use a bounded model planner for interpretation, not answers or hard approvals. Independently assess omitted requested facts.
2. **Evidence-role graph:** pin document identities, document purpose, source heading scope, cited provision versus referenced target, repeal/replacement edges and parent conditions. Scope bridge reads a real Article1 source, not inferred topics or a TT-number lookup. Keep each supporting source quote/hash/citation separate.
3. **Separate assertion support and question completeness:** resolve each assertion against the correctly scoped source relation; then check each independently assessed requested fact. Source-supported statements can become scoped partial answers without certifying missing agency/class/action facts.
4. **Typed operations across language variants:** dates, thresholds, retained-validity, exemptions and relation direction operate on structured facts, not raw phrase membership. Model extraction remains advisory; unknown/failure is never automatically promoted. A verified canonical renderer should name its purpose and assumptions.
5. **Behavior taxonomy and continuation:** return answer/qualified partial/one targeted clarification/missing source/technical error distinctly. Keep the supported part and conversation context; do not pretend a lexical mismatch is an out-of-domain refusal.
6. **Freeze validation before implementation:** new family/document-group holdout, reversed relation/actor/condition controls, registration-versus-participation controls, class conversion ambiguity, missing agency, before-versus-inclusive deadline, context corrections and source contradiction. Freeze score gates and report unknown separately. Do not reuse these48 as an unseen acceptance set after tuning.

Proceed only after the separate support/completeness review artifacts are complete, disputed labels are source-audited, and a new protocol demonstrates genuine improvement without wrong accepts. Same-provider AI votes remain advisory. Until then keep the live lineage unchanged; this campaign is a research stop-rule outcome, not end-to-end demo acceptance.
