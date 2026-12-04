# Complex article extraction recovery pilot

Command: `py -m tools.data.question_pool_proposition_pilot --recover --output reports/question-pool-semantic-review-v1/denominator-complex-pilot-v2 --budget-root reports/question-pool-semantic-review-v1`.
Focused combined verification: 15 PASS.

The prior full ND151 Điều11 call failed JSON parsing; no original wire was saved
by the old shared helper, so truncation was a hypothesis rather than a verified
finish reason. The new owned sender preserves full provider wire, usage and
finish_reason, including failed parses. No central provider helper was changed.

The complete 39-source-body article is partitioned into four target packets,
with a standalone heading recorded as locator and full parent/dependency text
available only for scope. Targets contain 3,752 / 3,999 / 3,802 / 1,839 characters.
Exactly three calls were authorized and executed. All three returned finish_reason
`stop`, exact-quote/hash/ID/type validation passed, yielding 10 / 13 / 12 proposed
atomic units. These 35 units are extractor output pending independent root review,
not a verified semantic denominator. Administrative content is retained.

All 39 bodies have dispositions. The six target bodies in packet4 remain uncalled;
the family is explicitly incomplete. Root must review atomicity, subject and full
scope across packets1–3 before continuation. Headings alone cannot count as units;
the initial TT17 Điều8 heading pseudo-proposition is rejected under the new local
validator and retained in the immutable prior epoch for provenance.

Shared campaign after this pilot: 122 requests reserved, cumulative reservation
3,623,831 of parent policy 180 / 6,000,000. Remaining 58 calls and 2,376,169
reservation units are not enough to assume a one-call-per-92-family full pass;
large families may need multiple calls. Whole-scope feasibility requires measured
packet counts and batching decisions after root pilot review. No automatic expansion
or further retry was issued. Gate WAIT_ROOT_COMPLEX_PILOT_REVIEW.
