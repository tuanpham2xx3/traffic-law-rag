# Gold authoring findings — 2026-10-10

## What the first complete source review establishes

Draft-v2 contains100 planned slots, not100 approved questions. A separate reviewer model received original PDF page images and source text. All50 review jobs returned, covering100case IDs. The strict aggregator records63 source-relative AI-reviewed cases,26 rejected cases and11 pending cases. These numbers evaluate the proposed test oracle; they are NOT chatbot accuracy, legal expert certification or production acceptance.

## Failure mechanisms and prospective changes

1. The original250-character quote constraint encouraged truncation of conditions/exceptions. Exact substring matching was therefore necessary but insufficient: a quote can be exact while failing to entail the asserted fact. The repair prompt permits a complete necessary source span up to1200characters and2–8 atomic facts, without inventing supporting evidence.
2. Some chunks contain only the end of a procedure or an introductory sentence. Asking for the whole procedure makes the oracle incomplete even when the answer matches that chunk. Questions must target the supplied step/provision, or use a genuinely complete source. Original PDF context is required to detect omitted steps.
3. Generic obligations, definitions and institutional responsibilities do not automatically qualify as procedures. Eleven invalid slots have explicit replacement-source proposals; these include institutional operations, not necessarily citizen-facing application procedures. Final source/category review remains mandatory.
4. A bare `pass` without reasons does not establish review completion. The aggregator retains the raw verdict but marks such cases pending. Unknown verdicts, missing fields and outstanding conditions do not count as approved.

## Novelty and limitations

The first draft overlapped historical article families and was discarded from independent holdout preparation. Draft-v2 excludes408article families from66historical inputs; its80different chunks belong to61new article groups. Several cases in the same group are dependent and must stay in the same split. Confidence intervals should operate at the grouped level where appropriate.

Lexical diagnostics against1036historical questions found0exact collisions and0high-similarity flags. This does not certify semantic novelty or consumer-domain representativeness. A highly restrictive unseen-source split can skew the evaluation toward less common institutional topics; report this alongside any future benchmark result.

## Bounded repair outcome

The second full review covers all100slots. Raw model review gives89source-relative pass/7pending/4reject. Two negative-scope controls were wrongly rejected by the reviewer for being outside the80answerable cases; an independent policy-only adjudication preserves the original review and yields91source-relative pass/7pending/2reject. Neither control has a factual legal answer or receives legal certification.

Eight unresolved procedure slots are041,042,043,045,046,047,055,056. Sources describe obligations, rules or incomplete procedural information and cannot be forced into the intended slice. Case072 still truncates the consequence of a24-month condition in a supporting quote. All9 remain outside the accepted set. Do not redefine the denominator or call91accepted slots Gold100.

The accepted preparation count rose63→89raw→91after explicit adjudication.19questions,11sources and other oracle fields changed during repair, so this is NOT a matched RAG experiment, BE accuracy improvement or evidence of production quality. No official benchmark was run. The prescribed bounded repair endpoint is `STOP_NOT_MET_GOLD_PREPARATION`.

Final source pool:80unique chunks in54article groups,9PDFs with valid physical-page bounds. Lexical diagnostics still show0exact collisions against1036historical questions; semantic novelty and representativeness remain separate limitations.166gateway attempts were recorded against the10000internal campaign cap; upstream internal retries and billed costs are not inferred from that count.

Next locked action is a dataset-design audit of the promised procedure slice and restrictive unseen-family split. Keep this result and the unchanged runtime; do not begin another repair loop or fine-tuning campaign under a claim that this Gold is already valid.

### Artifacts retained

Raw author/reviewer responses, timeout failures, source hashes, quote offsets, PDF hashes/page ranges and provenance are preserved in `draft-v2/` and `draft-v3/`. The final `draft-v3/gold100-review-adjudicated.html` shows every case and original PDF links; parent hashes and the first results are retained.

Bounded repair and review are complete with `STOP_NOT_MET`. No production-quality claim or matched baseline/candidate benchmark is authorized by this preparation report alone. Provider attempt budget10000 is an internal campaign ceiling, not upstream quota or public request rate limit.
