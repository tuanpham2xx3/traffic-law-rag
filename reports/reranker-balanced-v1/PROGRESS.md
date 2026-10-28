# Balanced dataset execution checkpoints

## 2026-10-28 — inventory and split revision

Plan: `docs/superpowers/plans/2026-10-28-balanced-legal-reranker-dataset.md`.
No question generation, training, or deployment has occurred. Provider usage
for a separately bounded feasibility pilot is recorded below when completed.

- Task 1: `PASS_INVENTORY`. Actual corpus: 5,616 rows, 5,015 canonical
  article chunks, 507 canonical article families, 582 table facts and 19
  non-article context rows. All rows have a disposition. Semantic proposition
  count and pair-384 verification remain pending.
- First harness invocation: Task 1 passed; Task 2 failed before export because
  `utf8-sig` was an invalid codec name. An integration regression reproduced
  the failure, corrected to `utf-8-sig`, then passed. Resume retained Task 1.
- Task 2 v1 exported `PASS_SPLIT` from structural graph checks. Independent
  review **withdraws permission to use that result for admission or API**:
  `ND-241-2026::dieu_16` remained train although its amendment relation to
  `ND-165-2024::dieu_30` reaches a Gold component. The stage omitted the pinned
  document amendment metadata. No data had been admitted to training.
- A second defect excluded all 582 table facts from split because they lacked
  canonical article headings. They require their own source nodes or explicit
  quarantine with provenance. Generic absence of reference witnesses must not
  be reported as verified closure.
- P0/P1 v1 bytes and the old execution ledger are preserved. New registry
  `tools/ops/balanced_dataset_pipeline_v2.json` uses a separate ledger and
  P0/P1 output paths. This is a corrected edition, not a downstream hash reset.

The v1 graph counts (398 Gold / 84 quarantine / 19 train / 3 validation /
3 test families) are **withdrawn as admission evidence**. Its default-cap
diagnostic of 114 queries is not corpus capacity: cap exceptions and tables
were unresolved. Do not conclude that the corpus has no remaining knowledge.

Next locked action: finish and independently review source split v2; run it
through the separate registry, then follow its actual PASS/STOP gate before
authoring any proposition.

## Corrected v2 verification

- V2 ran through the harness: `PASS_INVENTORY`, `PASS_SPLIT`. Independent
  review confirmed the ND241/ND165 amendment gap is closed. 582 table rows
  are represented by 41 source groups, all Gold blocked. Every v1/v2 output
  manifest was verified read-only with zero output-hash mismatches.
- V2 canonical families: 410 Gold blocked, 76 quarantined, 16 train,
  2 validation, 3 test. There are 13,640 conservative relation edges and
  489 unresolved-reference witnesses; affected components remain quarantined
  or Gold blocked. These are source dependency guards, not legal-validity proof.
- Preflight `P2-default-cap-preflight-v1/gate.json` records
  `STOP_NOT_MET_FEASIBILITY_DEFAULT_CAP`: the current 16 train articles and
  zero train table groups allow at most 96 queries under the unexcepted cap
  of 6/article, below the 350 distinct-unit requirement. This does not prove
  semantic corpus exhaustion. 139 train chunks are not 139 verified units.
- Verification: 49 tests passed covering inventory, split, capacity preflight,
  harness and supervisor. Active pipeline ledger stops at Task 3 implementation;
  the capacity preflight separately blocks bulk proposition/query authoring.
- User asks to use 9router to reduce Codex usage: delegate reading/extraction
  and independent Silver judging where possible. Retain raw/provider usage;
  Codex coordinates source checks and reviews. A bounded two-article pilot may
  investigate whether cap exceptions have actual evidence; it cannot lift the
  whole-edition feasibility gate by itself.

## 9router feasibility pilot — completed

`P2-feasibility-pilot-v1/summary.json` records two actual requests through
9router Antigravity, model `ag/gemini-3.8-flash-high`: author and separate judge.
Author proposed 8 propositions/article (16 total); deterministic quote/schema
checks found zero errors. The article-level judge accepted the proposal for
LAW-DUONGBO Article 39 and rejected TTATGTDB Article 83 for missing inherited
conditions and fragmentation of a cumulative list. Individual proposition
acceptance was not requested and is not inferred.

Reported usage: 34,515 prompt + 3,930 completion = 38,445 total tokens,
2/4 request budget used. Nested reasoning usage remains raw; it is not added
again because provider accounting overlap is unspecified. Cap exceptions
approved: 0. Train samples admitted: 0. This is a two-article Silver pilot,
not full-corpus semantic validation. Both calls use the same model, so judge
errors may correlate. Source-default feasibility STOP remains active.

Next locked action: a separate bounded relation/split precision review and
source-backed exception feasibility revision; bulk generation remains blocked
until its allocation target becomes feasible. Prefer Gemini workers for source
reading and first-pass reviews, retain deterministic validation and independent
review before admission.

## Relation precision advisory checkpoint — completed

Plan: `docs/superpowers/plans/2026-10-28-relation-precision-feasibility.md`.
Artifacts: `P1-relation-precision-v1/` (packets, immutable receipts, raw
author/judge responses, validation, summary and manifest).

Actual 9router usage: 2 requests, 37,793 prompt + 3,288 completion =
41,081 reported total tokens. Both separate same-model calls classify 11/12
targeted witnesses generic/ambiguous and 1/12 a specific dependency; zero
ID/schema/exact-quote validation errors and zero classification disagreements.
This targeted sample is not a corpus precision estimate, and same-model
judges may share mistakes. Cumulative completed pilots: 4 requests and
79,526 reported tokens. No edge or eligibility was changed.

Codex directly verified two wrong-target source references against raw text:
08VBHN Article 3 mentions TT55 Article 1, and Road Law Article 84 mentions
Electricity Law Article 51. The current regex assumes the hosting document.
This verifies a relation-mapping defect, not an OCR-content defect.

Gate: `SILVER_RELATION_PRECISION_ADVISORY`; the current allocation remains
`STOP_NOT_MET_FEASIBILITY_DEFAULT_CAP`. The next locked implementation is a
scoped reference resolver in a new relation edition: explicit foreign-document
scope first, enclosing amendment target second, same-document resolution only
with sufficient context; unknown targets quarantined. Retain Gold bans,
verified amendment relations, exact/near duplicate controls and old group
closures. No bulk authoring or train admission until the revised graph passes
independent source/leakage review and feasibility is recomputed.

## V3 branch closeout

Harness v3 completed inventory PASS -> split PASS ->
`STOP_NOT_MET_FEASIBILITY_DEFAULT_CAP`. Actual bound 108 queries (18 eligible
articles, cap6), zero train table groups. Target350 units remains unmet.
58 relevant tests pass; independent review residuals had RED->GREEN fixes;
all15 declared stage output hashes verified. Details and locked next action:
`V3_CLOSEOUT.md`. No new API request, training or deployment in this branch.

## V4 continuation — source assignment and semantic campaign

The user requested continued end-to-end execution beyond the v3 structural
STOP. Read-only ablations proved removing generic document/table edges alone
does not improve the 108-slot bound. The next action therefore resolved
unassigned components under Task 2 instead of weakening dependency/Gold bans.

`source-assignment-feasibility-v1.json` recomputed all source pins and verified
54 components / 65 families have only a missing assignment, with no explicit
Gold, corrected-origin or unresolved-reference node. Three components with
prior train assignments remain train. Whole-component allocation preserves
every old split and achieves train59 / validation12 / test17 families.
Independent source review confirmed all379 affected rows are canonical and
road-domain allowed; all13484 edge endpoints stay within their components.

Implemented apply stage rechecks the proposal by exact deterministic rebuild,
then exports a separate assigned-v4 edition and identical relation edge bytes.
Structural feasibility is explicitly separated from semantic capacity:
`PASS_STRUCTURAL_FEASIBILITY` permits proposition review, never training.

Harness: `tools/ops/balanced_dataset_pipeline_v4.json`, ledger
`execution-ledger-v4.json`. Invocation: Python3.12
`tools/ops/balanced_dataset_supervisor.py run --json`. It passed inventory,
source assignment and structural preflight and entered the actual 9router
author/judge pilot. Budget64 requests/1M reported tokens,180s/request,
one pilot revision; sources are train-only, no heldout prompt examples.

Verification before run:46 tests passed for source assignment, proposal,
preflight, proposition schema, harness and CLI. Two Codex workers hit the
product usage limit; main inspected/completed their files and verified tests
before invoking stages. This was not a 9router quota failure.

## End-to-end semantic campaign completed — controlled STOP

See `SEMANTIC_CLOSEOUT.md` for actual commands, scope, usage and blockers.
All59 train articles processed through actual9router author/judge. Raw-backed
reconstruction:327 Silver /332 judged proposals,58 represented families,
zero unprocessed articles. The output is not train-ready; default cap6 leaves
254 units and registration2/licence-points0 remain major content gaps.

v4 stopped on batch5 client timeout after98 accepted propositions; v5 retained
raw and ran batch2/600s until the initial1M budget; v6 explicitly raised the
cumulative limit to1.3M for the last6 articles and finished at
`STOP_NOT_MET_FEASIBILITY_SEMANTIC`. Counters were never reset. Final54 requests,
1,052,819 reported tokens plus58,115 unknown-usage reservation proxy.
All143 stage output hashes match. No train/query/model/deploy mutation occurred.

Next locked action requires a source/study-scope decision: independently
reviewed non-Gold source expansion or an explicitly narrower study protocol.

## 2026-10-28 next direction after semantic feasibility STOP

The next locked action is a separate source-expansion feasibility edition,
specified in `docs/superpowers/plans/2026-10-28-balanced-reranker-source-expansion.md`.
Do not continue query authoring or train from v6. The expansion target is at
least 140 raw propositions from at least three independently eligible source
components, seeking at least 110 accepted additions and at least 96 additions
that survive cap6. Official documents found during discovery are candidates
only; relation/duplicate/Gold closure precedes OCR and LLM use. In particular,
consolidated fee text is a control witness rather than presumed train data.
The five documents initially recorded are discovery seeds, not the complete
road-law universe. S1 now requires a domain-wide matrix covering enforcement,
licensing, training, load/size permits, registration, inspection, fees,
insurance, infrastructure, transport operations and all amendment lineages.
Do not claim the parent plan complete or fill counts by paraphrase.

## 2026-10-28 source expansion / OCR intake checkpoint

Downloads verified: S1-discovery-v4 contains 10 instruments / 13 PDFs / 931
pages; S1-discovery-v6 adds 5 instruments / 5 PDFs / 223 pages. S1-v5 included
TT40/2025/BXD, but S2-v2 detected that its identity already exists in candidate-v5;
the separate v6 discovery excludes it. Old ledgers and failed preflights remain
immutable. S2-v1/v3 are preliminary identity/text checks only, not completed
relation or heldout closure. A zero-reference result from image-only PDFs is
not evidence of zero relations. Raw text extraction is being used to obtain
witnesses before semantic relation review; it grants no training eligibility.

Five deterministic OCR drafts completed: ND176 6 pages, TT155 6, ND156 44,
TT73 41, ND67 126 (223 total). The next 13 physical PDFs are processing through
OCR-v2 in isolated runs. User requires no garbage before manual review; every
page remains blocked until source-backed cleanup and review disposition.

Initial OCR preflight 401 was caused by an invocation without the existing local
bearer key, not provider quota. Authenticated /models succeeded. Requested
ag/gemini-3.8-flash-high returned gemini-3.8-flash-n; high mode is unverified.
Added an explicit expected-response model pin, retained requested/actual names,
and included the pin in cache identity. Unexpected names still fail. Separate
Pro-low probe returned 503. A six-page image-review pilot is running with the
observed response identity pinned; results are not yet complete.

Fixed OCR frontmatter's unconditional Gemini claim: new unreviewed output now
has ocr_review null, reviewed output records the configured model. Existing
drafts retain original bytes; use run_manifest review counters as authority.
Regression evidence: tests/test_ocr_response_model_pin.py and
tests/test_ocr_frontmatter_provenance.py were RED before implementation, then
38/38 focused ingestion/discovery tests passed. Train admission remains zero.

### OCR extraction complete; two source-checked review pilots

All18 expected physical PDF hashes now have complete OCR-v2 raw runs:1154
pages from15 legal instruments. This is extraction completion, not a clean or
train-ready declaration. Four PDFs had native text; the remaining image-only
PDFs required OCR. Raw runs and old failures remain unchanged.

`clean-pilot-nd176-v3` has6 pages checked against rendered PDF images by Codex,
with Gemini image review on all6 pages (high-alias p1-p5; low-alias p6).
Page6 high-alias attempts timed out; the low-alias retry succeeded. Codex
restored the chapter/Article8/Article9 reading order, removed incoming-stamp
and signature/recipient furniture, and caught a Gemini miss: `tiên hành` ->
`tiến hành`. Requested high/low settings are provenance only; upstream
response identity remained `gemini-3.8-flash-n` and high-mode behavior is not
independently certified.

`clean-pilot-tt155-v1` has6 source-image checked pages. Its normative fee
appendix was rebuilt into13 leaf rows with explicit regionI/II values; merged
price cells applying across both regions were repeated in both output columns
and documented. It is a normative schedule, not a blank form. Printed repeated
words in the source were preserved instead of silently editorially rewriting
them. Both pilots are unapproved manual-review drafts; no training admission.

One combined HTML: `source-expansion-v1/manual-review-pilot-v2/ocr-review.html`
(12 pages,2 sources). The queue verifies parent output hashes, nonempty page
text, valid PDF href and physical pages1-6. Local-server launch was rejected
by automatic tool policy; Playwright also blocks the file protocol. Browser
visual QA is therefore NOT claimed. The file remains available for ordinary
manual opening. Renderer was copied into this repo from the previous workflow,
so regeneration no longer imports the old project.

Independent narrow review found two important new-helper defects: overlapping
substring occurrences could look unique, and source PDF identity alone did not
bind review to page text/image. Both are fixed. Tests cover repeated/overlapping
occurrences, NaN confidence, changed raw text, wrong docID and wrong image key.
Packet keys are rebuilt against the actual source-image bytes and page text;
raw page hashes are retained. Model cache hits now revalidate identity and
review content. Date emphasis is idempotent; repeat cleaning no longer creates
`****date****`. Fresh focused verification:77 tests passed. Graphify AST update
completed; optional SQL parser dependency remains absent, unrelated to OCR.

Successful pilot reviews report ND17690181 + TT15530470 =120651 tokens.
Timed-out request usage is unknown; do not count it as free or infer pool quota
exhaustion. Nested reasoning counters are not added twice.

### Bounded next image-review wave — running

Scope: ND15644 + TT7341 + ND67126 =211 pages. Command:
`python -m tools.ops.run_source_ocr_review_wave`; budget300 requests and3M
token reservations,160dpi,3 review workers, Gemini Flash-low alias.
Wavev1 stopped with37/44 valid ND156 page reviews:6 invalid exact originals and
1HTTP error. The quote gate was not weakened. Recovery command:
`python -m tools.ops.recover_source_ocr_review_wave`; separate `review-wave-v2`
retains v1's45 reserved requests/440000 reserved tokens before any new calls.
It reuses valid exact packet caches, retries missing pages, archives new request
packets/raw responses, and continues independent documents. Live checkpoint:
`source-expansion-v1/review-wave-v2/checkpoint.json`. A finished image-review
wave still requires source-backed residual cleanup and manual review. No
proposition/query generation, training or production mutation has occurred.

### Independent follow-up review and verification

Two further important findings were fixed before reuse: budget accounting now
adds above-reservation actual usage to prior charges, keeps pending/unknown
reservations and never refunds/reset counters; bundle creation now rehashes
each externally linked PDF against its pinned source hash before creating the
output. New regressions cover prior charges, simultaneous reservations, unknown
usage, restart state and a changed PDF byte. Fresh broader ingestion/OCR test
run:117 passed. Both source-clean review bundles remain unapproved.

The active wave-v2 process was launched before the budget-helper correction;
do not claim it hot-reloaded the new code. Its receipt-based conservative
charge is audited independently during this run and remains below3M at this
checkpoint. The new helper governs future launches. The reservation limit is
a conservative operating budget, not a guarantee of an exact provider bill;
responses arriving above their reservation set an overrun/stop flag.

At this checkpoint ND156 is43/44 valid (37 cache hits), TT73 is38/41 valid,
and ND67 is still running. The four remaining pages are exact-original quote
failures, not confirmed quota exhaustion. The next action is to finish ND67,
recover only missing pages with source-backed review, then clean remaining
residuals/real tables/forms before the full manual-review edition. The2-file
HTML is a pilot and must never be reported as all18 PDFs cleaned.

### Page-review recovery checkpoint

Wavev2 ended at ND15643/44, TT7338/41, ND67107/126:188/211 valid legacy image
reviews. Twenty-three pages failed quote reproduction. A separate explicit
line-binding contract was implemented and tested: source PDF/text/image hashes,
strict document/page/packet identity and integer line bounds, no overlaps,
exact packet-derived originals/offsets, numeric-change flags, manual review true
and train admission zero. It does not weaken/relabel legacy quote failures.
New proposal support is `packet_line_range`, deliberately not automatic image
certification; the existing auto-patch policy leaves such proposals unresolved.

`review-wave-v3-line-binding/checkpoint.json` reached
`PASS_LINE_BINDING_PROPOSALS_PENDING_SOURCE_REVIEW`:23/23 valid proposals in26
new calls, cumulative245 requests/2440000 token reservations. Main inspected
four source images and representative proposals. Proposals can restore unwanted
signer/stamp metadata, so protocol PASS must not be confused with clean text.
Prompt v2 addresses that cleanup policy and retains explicit v1 compatibility.
All211 pages now have review/proposal artifacts; only the2 pilot files were
fully source-image checked and prepared for manual review.

Read-only remaining-source preflight passed13 PDFs/931 pages/931 raw bindings;
ledger hash626a50fae1a83051fbf8b61941aeb96e55567523964b65d38c5158603f8869ff.
Remaining runner/tests and line-helper tests were independently implemented,
then main read and integrated them. Fresh full focused run:156 tests passed.
The next approved tranche raises the cumulative envelope to1500 requests/15M
reservations, retains prior245/2440000, and runs only those13 PDFs. Per-page
raw receipts, provider circuit and final REPORT.md preserve progress even if
the chat is not being polled. No claim of all18 files clean is authorized.

Canonical/source relation check also verified TT13 Article11 explicitly amends
TT73. All14 related chunks join the frozen Gold-blocked component registry
(component08-VBHN-BTC-2023::dieu_1;109 Gold members). This does not assert TT13
Article11 itself is a direct Gold member or production contamination. TT73 is
held from TRAIN; OCR cleanup may continue. Exact quote and all three input
hashes were verified in `source-relation-dispositions-v1.json`. Other candidate
sources remain subject to their own relation/duplicate/split audit.

### Live status verification — 2026-10-28

Read-only checkpoint inspection found remaining-image-review-v2 at271/931
completed pages,270 valid structural proposals,529 cumulative reserved requests
and5280000 reserved tokens; provider_consecutive_errors=0. The checkpoint still
says RUNNING, but Win32_Process confirms execution_pid21672 is absent and no
remaining OCR worker is alive. This is an interrupted/stale checkpoint, not an
active run or evidence of quota exhaustion. Together with the prior211 pages,
482/1154 pages have review attempts recorded; only12 pilot pages have received
the main reviewer's full source-image check. Next action: preserve interruption
provenance, reconcile receipts and safely resume into a new output revision;
then finish residual/table/form checks and the combined manual-review HTML.

Resume command: `python -m tools.ops.run_remaining_source_ocr_wave --resume-from
remaining-image-review-v2 --output-name remaining-image-review-v3`. Confirmed
new PID24100 alive, only one OCR worker. Initial checkpoint reused160 pages
with fresh validation and no additional API calls (529 requests/5280000
reservations unchanged). Focused helper/resume/budget regression suite:46/46
passed. V2 interruption evidence is preserved beside its unchanged checkpoint.
Independent agents monitor execution and inspect prior blocked proposals;
neither structural validation nor cache reuse grants source-clean admission.

Subsequent live check: v3 PID24100 remains active at637/931 completed,
636 structurally valid proposals,907 cumulative requests/9065225 reserved
tokens and0 consecutive provider errors. Broad OCR/ingestion/source/resume
regression suite passed161/161 tests. ND158 PART1 physical page106 returned
empty content with finish_reason=recitation in both v2 attempts; this is not
an OCR schema or proven quota failure. Independent Codex image transcription
and PDF/raw hash provenance are preserved in `codex-page-proposals-v1`,
pending user review, with0 train admission. A create-only draft assembler is
being prepared independently; line proposals remain distinct from confirmed
source-image edits and do not grant clean status.

Draft assembler implemented in `tools/data/build_line_review_drafts.py`; root
independently reran assembler+line-helper tests:42/42 passed (9 new cases).
It rebuilds exact packets against PDF rendering and raw/hash bindings,
revalidates raw responses, retains blocked/uncertain pages and original text,
and emits only BLOCKED unapproved drafts. Supervisor is authorized to execute
it as `line-proposal-drafts-v1` after v3 finishes, never against active inputs.
Commit attempted but blocked by `.git/index.lock`; Git processes are present
and ownership was not safely established, so no lock/process was removed.
No unrelated files were staged. Commit remains pending; source review worker
is unaffected. Graphify AST update invoked via explicit Python312 Scripts
executable because graphify is absent from shell PATH.

V3 exit cause confirmed from session23373 traceback: WinError5 replacing
checkpoint.tmp in review finally block. All446 new request receipts had
responses;975/9745225 carried unchanged to v4. New checkpoint writer uses
same-directory unique temp, flush/fsync/close, bounded retries only for access
or sharing errors, and preserves old bytes on permanent failure. Root relevant
suite174/174 passed plus residual-audit4/4 separately. V4 PID37120 resumed;
latest check648 pages revalidated/processed,977 requests/9765225 reservations.
Residual p54 TT14 has contradictory JSON objects/prose, not a safe mechanical
JSON repair. Separate Codex image proposal preserves all22 raw lines and DAT
30-second/5-minute rules, pending manual review.

Prior211-page audit exposed37 ND156 legacy cache-only pages without raw
provider responses.151 other legacy pages have raw response receipts and23
failed pages have line recoveries. Exact missing37 selection and mixed adapter
are being implemented; new API revalidation must carry v4's final counters,
not reset the budget. No source cleanup or training admission claimed.

Mixed211-page draft export completed at `../prior-mixed-drafts-v1`; full source
and receipt checks passed with37 cache-only pages explicitly blocked. Selection
v2 rederived from full211-page validation and missing receipts (not cache_hit
alone), SHA256 b3f37c7694623f5ef605551e828156beb6a47fbf4a59d10f05a489ed37636f48.
Residual audit v2 fixed Vietnamese uppercase false positives in mojibake
heuristic;926 flags remain (486 numerical edits,177 unresolved issues,117
unresolved/blocked pages,61 repeated-character and85 placeholder flags).
These are review flags, not926 proven OCR defects. Original v1 audit preserved.
Root latest combined implementation suite:88/88 passed. Separate broader OCR
suite previously174/174 passed. Root source-image review caught an inferred
word 'thì' in ND158p106 proposal; corrected v2 preserves v1 and provenance.

Git lock recovery: repeated inspection eventually confirmed zero active Git
processes and an old zero-byte lock; archived recoverably as
`.git/index.lock.ocr-recovery-v4-20261028`, without deleting or killing processes.
Targeted commit can now proceed; no unrelated artifacts should be staged.

Commit560e2234 records recovery/provenance implementation. Pilot normalization
completed12 pages in `../pilot-source-drafts-v1`; root tests pilots+overlay18/18.
Root inspected synthetic full-review HTML screenshot: visible OCR/draft panels,
PDF frame and reviewer/unresolved provenance. Actual full-source export remains
locked pending cleanup; synthetic screenshot is not real1154-page QA.

Independent6-page source-image pilot found specific semantic/layout defects
despite structural valid/unresolved0: ND151p40 incorrect diacritics and dotted
blank filler; TT12BCAp120 nine header cells vs17 leaf columns; TT12BCAp54 loses
three-column list grouping. Other three checked pages had no substantive
mismatch found; this sample is not a corpus-wide accuracy estimate. User
notified immediately. Separate Codex proposals are being prepared; extend
table/form source checks before clean admission or final manual-review bundle.

V4 reached final `STOP_NOT_MET_LINE_PROTOCOL`:931/931 completed,927 valid,
4 blocked,1205 cumulative requests/12045225 reservations,0 provider errors.
Four failures: ND158p106 recitation, TT14p54 conflicting malformed JSON,
TT12BXDp20 invalid line range andp25 recitation. Separate Codex proposals
restore source text/tables, including p25 omitted legal-basis paragraph and
two missing field rows; p20/p25 continuations require adjacent-page checks.
Never reinterpret this final protocol STOP as clean PASS.

Root launched37 new image reviews with selection-v2 pin and v4 final budget,
session72950, output `legacy-source-image-revalidation-v1`. Prior failed-page
list/gate remain recorded and aggregate source review stays BLOCKED. Concurrent
read-only create-only assembly of931 page proposals is permitted; no parallel
API tranche or reset of prior reservations. Root reviewed TT12BCAp120 source
image and confirmed17 leaf columns and7 printed blank/report rows.

### Resume — 2026-10-29

Verified actual artifacts before resuming: legacy37 final37/37 structurally
valid at1242 requests/12415225 reservations; full931-page line draft exists.
Root assembled `../remaining-source-drafts-v2` with11 source-image Codex
overlays, preserving prior revision and history. Together with prior-v2 and
pilot roots there are18 PDFs/1154 pages. Independent verifier checked all
input/output hashes for line/prior/pilot roots, no mismatch. Source cleanup
remains blocked:88 remaining-root pages and82 prior-root pages unresolved.
Residual remaining-root report records3696 heuristic flags, including2108
repeat runs (2094 periods,13 ellipses,1 dash), not3696 proven garbage errors.
Never globally delete ellipses: legal lists, table placeholders and literal
examples may use them. Root broader regression suite245/245 passed.
Next: targeted image review of current draft on exact170 unresolved pages,
retaining original raw/draft/source hashes and remaining258-request envelope.
No corpus/train promotion or all-clean certification has occurred.

Cleanup pilot3 used3 new calls, cumulative1245/12445225;2 valid proposals and
1 low-confidence form correction kept blocked. Independent image review
confirmed ND67p1 2019->2015 is source-correct; TT12BCAp40 restores contents but
still has malformed table separators/tabs, ND158p108 remains noisy. Separate
Codex pilot proposals preserve original receipts. Do not scale generic v2
prompt blindly; opt-in cleanup prompt-v3/table contract is being tested.

Empty-page inventory identified13 empty draft pages. Final full-size image
audit corrected the initial collage interpretation: ten ND158 pages and
TT73p34 are blank/metadata-only; TT73p39 is a rotated cover form andp40 a
rotated17-column table. Only those two TT73 pages lost source content.
All13 now have source-image proposals/dispositions in
`codex-empty-page-review-v1`, overlaid into draft-v4 revisions. The initial
TT73p34 appendix-heading inference was incorrect and is superseded here.

Current-draft cleanup final:170/170 reviewed,141 resolved proposals and29
low-confidence/uncertain,1415 cumulative requests/14145225 reservations,
0 provider errors.141 resolved pages were overlaid in new-v3 roots; source
Codex quality/blank-page corrections were then overlaid in-v4 roots. No
clean or TRAIN admission. Remaining29 source-legibility audit resumed as
three independent tracks (12ND158,11BCA/ND236,6other); previous unfinished
Markdown files without provenance are not accepted as verified artifacts.

Final29 source audit complete:14 source-verified corrections overlaid in
`../remaining-source-drafts-v5` (13) and `../prior-mixed-drafts-v5` (1).
Fifteen remain blocked: ND158p162/164/166/168/170/172/174 watermarked/occluded;
TT12BCAp53/57 mirrored damaged scans andp113–116 small security facsimiles;
TT14BXDp19/21 calendar group/cell mapping pending. Source dispositions and
source/crop hashes are in codex-final-unresolved-{nd158,bca,other}-v1;
other/source-dispositions-v2.json supersedes initial layout eligibility.
No additional API calls; cumulative1415/14145225 remains unchanged.

Post-v5 residual reports retain3318+337 heuristic flags:1266 numerical edit
flags (not proven errors),2045 repeated-character flags,253 placeholder flags,
65 table-layout flags and26 unresolved-page/issue flags. These counts may
overlap and include legitimate form furniture; zero Unicode warnings is not
proof of clean semantic content. The corpus is NOT certified100% clean.
Source legibility/layout blockers prevent S3 PASS; manual source review or
better source PDFs are needed for those pages. All18PDF/1154pages retained.
Obsolete v4 manifest preflight PID12584 was stopped after exact command/output
absence checks; no output was created. Preparing review-only v5 manifest.

Review-only publication completed: `../full-source-review-input-v2/`
manifest SHA2566f99aaf74f33b137478e6810bdd88462104f748b52c186de3e4509fb434260a8,
18 sources/1154 physical pages, TRAIN0. HTML at
`../full-source-manual-review-v1/ocr-review.html` (11863801 bytes),1154 page
cards and1154 PDF links. Playwright loaded actual HTTP page at127.0.0.1:5508,
verified18 document options,1154 navigation items, reviewer/raw/draft panels,
iframe and source link page1. One console error remains unclassified; no
claim of exhaustive browser QA. File navigation was browser-blocked, so a
localhost-only Python HTTP server session54705 serves the review.
Review queue reports24 unresolved issue units across15 blocked physical pages;
757 high-priority pages include numerical-edit flags, not757 proven defects.
Source promotion remains STOP_NOT_MET_SOURCE_LEGIBILITY_AND_LAYOUT.
Completed implementation commits176bf8ed,0609f151,d87fd588,34ef8803; final
source dispositions committed separately. No extra provider calls after1415.
