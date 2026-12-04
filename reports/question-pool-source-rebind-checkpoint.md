# Question pool source rebind checkpoint — 2026-10-30

Author/reviewer: Codex source-binding worker. Scope: Task2 deterministic source
reconstruction only; no semantic review, new questions, label approval, TRAIN
admission or production change.

Current artifact is `reports/question-pool-source-rebind-v4/`. Census remains
`reports/question-pool-reconciliation-v2/`, with 661 selected IDs and all old
editions unchanged. Source ledger SHA256 is
`5a3113dac963c6e43afa030a067ebbac91aaa472e1f0b10cdd2ecc2c75984ecb`.

## Verified results

- 661 rows accounted: 154 source_equal, 81 rebound, 404 protected, 17 ambiguous,
  5 unmatched. The 235 uniquely bound unprotected rows proceed to semantic
  review; they are not new admissions. Ambiguous/unmatched rows remain source
  quarantined individually.
- All 132 existing admitted memberships are source_equal and retained without
  semantic/label recertification. No retained row maps to protected, ambiguous
  or unmatched. This does not certify all current labels or runtime scope.
- Protected means explicit Gold OR frozen validation/test/heldout registry,
  with per-destination registry record/hash or exact Gold-file regex witness.
  The 404 count is not a model-contamination finding.
- Six upstream manifests verified read-only, together with pinned Gold input
  files. Current output manifest verifies. Independent reconstruction into a
  temporary directory reproduces the final source ledger bytes and hash.
- `authoring-wave-manual-04` uses an existing admitted supplemental boundary
  repair, not an invented current-corpus chunk. Its existing exact passage is
  present in the hashed MD source with actual line255 article29 heading. The
  ledger records this supplementary authority and preserves existing page
  metadata as metadata, not a new PDF-page verification.

## Commands and checks

`py -m tools.data.question_pool_source_rebind --output reports/question-pool-source-rebind-v4`

`py -m pytest --confcutdir=tests tests/test_question_pool_source_rebind.py tests/test_question_pool_campaign.py -q`

Combined focused suite: 26 PASS at checkpoint. Tests cover corrected inline
heading/containing article, missing Gold registry, ID without source bytes,
mixed-family ambiguity, retained non-recertification, amount-preserving quote
diagnostics, tampered manifests, unverified heading exclusion, exact source
boundary containment, supplemental source hash/article checks and stable order.
Initial tests were observed failing before implementation; reconstruction also
exposed a real nondeterministic evidence-order defect, fixed by sorting.

## Rulings and prior attempts

- Runtime passage is exact canonical chunk.text; for the 132 retained rows,
  an exact existing admitted passage may be retained after source containment.
  Heading metadata is explicitly `scope_context_unverified_not_runtime`; no
  unverified heading text is prepended to the runtime passage.
- Source identity is verified MD file/hash where available. Otherwise the
  ledger records the actual pinned corpus snapshot path/hash with
  `source_revision_kind=corpus_snapshot`; it does not invent a missing MD hash.
  Missing frozen group/split assignments remain null with explicit flags.
- v1 is preserved as superseded: it assembled canonical heading metadata into
  runtime before the root's raw-passage ruling arrived. v2 applied raw passages
  but lacked the supplemental admitted boundary and source-revision metadata.
  v3 fixed those, then a read-only rebuild found differing mapping_evidence
  ordering. That tempfile comparison differed on three rows; it was initially
  conflated with the later v3-to-v4 comparison. Exact on-disk v3-to-v4 comparison
  shows four ambiguous IDs changed only mapping_evidence order: s500_0013,
  s500_0041, s500_0182, s500_0207. v4 is byte reproducible. All 235 unprotected
  uniquely bound rows are unchanged from v3, as are all 12 semantic pilot rows.
- No upstream manifest was regenerated or edited to make a check pass.

Next action: Task3 exact runtime semantic review for eligible rows and truthful
source quarantine/protected dispositions for the other rows. Stage receipt and
campaign decision integration belong to the root; `audit.json.passed` states
that source accounting completed, not a complete campaign or TRAIN-ready gate.

## Source-stage bridge checkpoint

`tools/data/question_pool_source_stage.py` exported the create-only package
`reports/question-pool-source-stage-v1/`. Its 661-row source-accounting ledger
retains 132 existing memberships without semantic recertification, emits 404
protected and 22 quarantine final-decision receipts, and leaves 103 additional
rows pending semantic review. The controller accepts SOURCE_REBIND and reports
CONTINUE_SEMANTIC_REVIEW, 426 verified final decisions, 235 pending decisions,
no issues and train_ready=false. No final TRAIN receipts were fabricated.

Commands: `py -m tools.data.question_pool_source_stage --output reports/question-pool-source-stage-v1`
and `py -m pytest --confcutdir=tests tests/test_question_pool_source_stage.py tests/test_question_pool_source_rebind.py tests/test_question_pool_campaign.py -q`.
Combined suite: 33 PASS. Read-only reconstruction of controller status equals
the stored status; package manifest verification reports no issues. This bridge
did not modify the campaign module or any input manifest.

Next independent preparation is a read-only audit of current 132 candidate
label reuse under the new packet/source/runtime contract; no relabeling or API
calls are authorized by that preparation.

## Label reuse preparation checkpoint

Final diagnostic: `reports/question-pool-label-reuse-audit-v2/`, generated by
`py -m tools.data.question_pool_label_reuse_audit --output reports/question-pool-label-reuse-audit-v2`.
All 132 existing positives match the new semantic packet's query, facts,
runtime passage, visible bytes, token IDs and pinned tokenizer. All 309 existing
negative records rebind to the claimed canonical families with exact source
spans; none are protected or lack canonical family, split, group or visibility.
Their query, fact strings, visible bytes and pair token counts match. All 132
questions retain at least two content-distinct compatible candidate payloads.

No verdict was transferred or rejudged. Compatible payloads still require the
raw judge lineage/protocol check or a current-protocol rejudge before admitting
new label receipts. 76 negative records omit their own nested query/facts and
are explicitly bound through their exact admitted parent row. Existing negative
fact hashes equal existing row hashes for 233 records; all 132 new positive
packet fact hashes differ from the legacy hash contract despite equal actual
query/facts. Hash-contract differences alone are not stale-content evidence.

Initial audit v1 is preserved as superseded. Its adapter compared 101 legacy
required_facts string arrays directly with modern fact/quote object arrays and
therefore undercounted compatible payloads. An observed failing regression test
now checks this schema; v2 correctly compares exact fact strings. This was an
adapter representation error, not 101 corrupt legal facts.

Output manifest verification has no issues. Independent temporary rebuild
reproduces all five output files byte-for-byte. Combined source/campaign/bridge/
label-reuse focused suite: 37 PASS. API calls=0, labels modified=false,
memberships modified=false, negative verdicts recertified=0. Next Task4 action
is verified judge-lineage reuse or truthful current negative review, including
the newly eligible 103 questions with no admitted negative package.

## Ten independently rejected scope/fact repairs — draft checkpoint

`py -m tools.data.question_pool_scope_repair --output reports/question-pool-semantic-repair-drafts-v1`
created ten drafts from the exact root rejection packets. None is current TRAIN.
All original queries are preserved. Nine drafts add verified actual parent
article text from hashed NĐ166 MD: article22/Cục Đăng kiểm Việt Nam at decoded
line417 or article24/Sở Giao thông vận tải at line444. Clause lead and selected
point are independently matched inside that actual article, including the
noncontiguous a/b-point cases; old heading_chain is not used as evidence.

s500_0472 replaces the generic topic fact with five concrete requirements:
compact arrangement, secure restraint, no danger to road users/vehicles,
unobstructed driver view, and no obscuring lights/plate. Each has an exact
visible quote. Its existing source body is unchanged.

All ten drafts pass deterministic source-span and pair384 visibility checks;
pair lengths range131–164 tokens. They remain independent-review-pending,
semantic_verdict=null and train_admitted=false. New source-assembly/fact hashes
invalidate old verdicts and related negative verdicts. This is neither a new
Gold/TRAIN assignment nor a claim of present legal effect.

Evidence: every stored decoded-source character span reproduces exactly from
`Path.read_text(encoding='utf-8-sig')`; input/output manifests verify without
issues; independent temporary regeneration reproduces all files byte-for-byte.
Three adapter tests were observed RED then GREEN. Combined focused suite is
40 PASS. No API call or upstream source/census/label mutation occurred.

Next action: root independent semantic/scope review of all ten draft revisions,
then current-fact negative review and remaining campaign gates. Do not reuse
the prior positive or negative verdict merely because the text repair is small.

## Raw-bound semantic integration checkpoint

Current artifact `reports/question-pool-semantic-current-verdicts-v4/` was built
by `py -m tools.data.question_pool_semantic_finalize --merge-recoveries --output reports/question-pool-semantic-current-verdicts-v4`.
It verifies 235 original packets and every successful model attempt against
exact projected query/facts/visible passage, request prompt/hash, raw response,
model, per-ID verdict, packet/source/fact hashes and named-authority controls.
Subject labels may be descriptive, but quoted evidence must be an exact visible
substring and every required authority must be inside an evidence quote.

Latest schema-valid attempts produce 229 schema-valid model decisions (223
positive, six negative); six invalid model decisions stay visible. Actual
independent Codex decisions override the current semantic disposition without
rewriting Gemini raw: 42 original IDs independently reviewed, 26 positive and
16 negative; 193 model-positive IDs remain pending independent review. The two
root schema reviews and four invalid known-bad controls are bound to exact
packet/fact hashes. All ten known-bad original controls have actual root
negative reviews. Ten root-approved repairs remain separate revision records,
never substituted into the original census. Six failed historical response
rows preserve the real JSONDecodeError provenance; this was not quota proof.

Semantic stage remains locked and no TRAIN admission is emitted. Independent
temporary regeneration reproduces all six output files byte-for-byte; manifests
verify. Combined focused tests: 69 PASS. No API calls were made by this worker.
V1–V3 integration artifacts remain preserved as superseded checkpoints. Next
independent preparation is raw negative-verdict lineage for existing 309
negative records, followed by source-bound draft negative jobs for newly
eligible paths; current positive-scope failures continue to block their rows.

## Existing negative lineage and new path preparation

Final `reports/question-pool-negative-lineage-v2/` verifies all 309 historical
negative reviews: 101 exact LLM prompt/request/raw/model/verdict reconstructions,
60 Codex exact packet/decision/visible-hash records and 148 explicit Codex
parent-candidate reviews. All match the current admitted query/fact strings and
source/visible bytes. This recognizes real Codex provenance without inventing
Gemini responses. No current strict-protocol negative recertification is implied;
changed facts, such as strengthened authoring-v3-02, still invalidate transfer.

`reports/question-pool-new-path-negative-jobs-v1/` uses the exact latest split
resolution v6. Of 32 nonretained inherited TRAIN-component paths, three original
revisions were already held (coverage_309dd7981b2d544d, s500_0098, s500_0472).
Twenty-nine paths received two source-bound candidates each, all explicitly
unlabeled and review-pending. Existing negative labels apply only to their
original parent queries. New jobs keep exact original fact hashes and packet
hashes; no repair revision is silently substituted. Candidates were selected by
word-overlap diagnostic over the verified nonprotected source pool, not a claim
of production retrieval or zero-fact support.

Both final manifests verify and independent temporary reconstruction reproduces
their complete output bytes. Combined focused suite at this point: 70 PASS.
Lineage v1 is superseded because the module acquired the job-generation entry
point after v1 pinned its source hash; v2 pins the final module bytes.

Root then authorized bounded new-candidate Gemini review. Latest independent
all223 audit excludes 14 of the 58 jobs, leaving 44 jobs for 22 independently
accepted original query/fact revisions. Actual preflight: 123 prior shared
requests, 11 planned requests (batch4), total134/180 and reservation3,850,456/6m.
No held positive is converted to a negative. Results remain Silver, require
independent negative review, and never grant TRAIN by themselves.

Completed new-path negative review:
`py -m tools.data.question_pool_negative_review --output reports/question-pool-new-path-negative-review-v1`.
All 44 eligible jobs returned schema-valid zero-fact negative verdicts; 22
queries each have two content-distinct negative candidates. All 14 newly held
jobs remain excluded; no positive rejection was renamed a negative. Eleven
requests were used. Raw/request files remain under the shared semantic budget
directory, with all paths and hashes pinned by the output manifest.

The read-only verifier reconstructed all 44 prompt/raw/model/verdict/fact-hash
decisions and matched the saved decisions exactly; output manifest has no issues.
Negative schema gates reject string booleans, boolean fact indices, stale fact
hashes and changed prompts; partial/full/uncertain remain separate labels.
Combined focused suite is now 72 PASS. Independent negative review remains
pending and TRAIN/semantic-stage approval remains false. No further calls are
needed for this assigned 44-job wave.

The subsequent actual manual semantic read of all 44 candidate packets found
one Gemini false-negative: coverage_59061252bcd15ca6::new-negative-draft::2
explicitly contains theory/practical training contents and therefore partially
supports the curriculum fact. Root was alerted immediately. It is preserved as
partial, excluded from negatives only, not deleted from all data. The other 43
have per-fact concrete zero-support contrasts in
`reports/question-pool-negative-independent-review-v1/reviews.json`.
A replacement from the source-bound insurance-liability50-million/VND clause
was manually read against the exact same curriculum query/facts and supports
zero facts. Replacement/current pair384 provenance is stored separately in
`replacement.json`; the original partial remains visible. This restores two
content-distinct manual negative decisions for22 queries, not TRAIN admission.
Reviewer is truthfully Codex /root/pool_source_rebind, independent of Gemini
verdicts but involved in earlier mining; that limitation is disclosed. No API.
Manifest and all44 packet/fact hash bindings verify, every fact has an actual
manual reason, and the replacement hash matches its reviewed packet.

## Negative-review checkpoint (2026-10-30)

- Historical current-fact review resumed to 266/266 jobs: 88 earlier raw decisions preserved and 178 new jobs processed in 45 calls using the configured Gemini 3.8 route. Summary: 254 negative, 5 partial, 7 unlabeled (including one missing result ID and six non-decisive/invalid outcomes); 111/115 queries currently have at least two negatives. Four query IDs still lack the minimum pair: `s500_0011`, `s500_0046`, `s500_0077`, `s500_0405`. Results remain Silver and require independent review; no TRAIN admission.
- Repair-wave negative review completed 114/114 jobs: 114 schema-valid negatives, two distinct candidates for each of 57 repaired questions, 29 calls. Independent review is still pending; no TRAIN admission.
- Verification: the focused semantic/finalize/split tests passed (35). A broader question-pool suite was blocked at collection because `tests/test_question_pool_current_admission.py` imports the absent module `tools.data.question_pool_current_admission`; this is recorded as a pre-existing suite blocker, not a failure in the focused code path.
- Next: review the historical Silver labels, fill the four negative-pair deficits with source-bound candidates, run independent review, then rerun the label/token/split gate. Training remains locked until all gates pass.


## Coverage/model-route checkpoint (2026-10-30)

Root reviewed all 29 normalized pilot units in `reports/question-pool-semantic-review-v1/coverage-contract-controls-gemini38-normalizer-v1/`. Read-only input/output hash verification found no drift; all 29 quotes are exact source substrings and all 20 body dispositions biject to their target bodies. Root gate: `reports/question-pool-semantic-review-v1/coverage-contract-controls-gemini38-root-gate-v1/root-review.json`, decision `PASS_CONTROL_PILOT_SEMANTICS`. This authorizes bulk coverage extraction as Silver only; it is not TRAIN approval or a corpus-wide denominator proof.

Deficit review exposed a routing defect: api286 and api287 asked for Gemini 3.8 but returned `gemini-3-flash` due the legacy sender hardcode. Both stay unlabeled. api289 codegen timed out at 60.11s and produced no response or usage record; quota status remains unknown. v6 coverage totals are stale (280 prior requests), so do not use that runner. Current budget was 290 cumulative reservations / 6,340,082 reserved tokens at last check.

Next actions: implement/test isolated fail-closed route verification without another provider call; generate a fresh preflight that includes every shared reservation; then execute coverage and candidate review only when request route and actual wire alias match. Current question-pool campaign remains not train-ready (661 total, 132 retained TRAIN, 483 resolved, 178 pending).


## Checkpoint: coverage pilot timeout (2026-10-30)

- Negative deficit v3 completed 8/8 Gemini judgments on the requested `ag/gemini-3.8-flash-high`; both wire files reported `gemini-3.8-flash-n`. Root independently checked all eight passages against their query/facts and accepted eight zero-support negatives; 4/4 questions now have two content-distinct root-checked negatives. Evidence is separate in `reports/question-pool-historical-negative-deficit-v3-root-review/`; all remain Silver/out of TRAIN pending campaign gates. Actual Gemini usage for the two calls: 11,321 tokens.
- Coverage v8 fresh preflight: 92 source families, 102 packets/555 target bodies, 3 fresh controls required, 0 reusable, 102 planned calls/1,767,112 reserved; total projected 394 calls/8,135,776 reserved, within 500/15m. Preflight and manifests verified.
- First v8 pilot request (`api-292`) timed out in the Python client at 60.14 seconds; local `.wire.json`/response body is absent, so this response is unusable and the three controls did not pass. 9router `usageHistory` separately records this upstream request as status `ok`, requested model `gemini-3.8-flash-high`, prompt 3,192/completion 4,471/total 7,663 tokens; this establishes that the client timeout is not evidence of exhausted quota, but it does not recover the response body or verify actual wire alias. Keep the packet unlabeled/control-failed.
- Runner v3 mislabeled missing-wire timeout as confirmed model mismatch and overwrote the low-level timeout error. A v3.1 revision is being prepared: isolated 180-second coverage timeout, preserve the original error, classify missing-wire timeout as unverified, and circuit-break without sending later controls. No retry or bulk calls until new tests, source/code manifest and cumulative preflight pass.
- Current ledger after api292: 293 reserved requests / 6,390,866 tokens. Coverage v8 remains immutable and stale for execution; next execution requires a new output revision and exact fresh preflight/hash. No coverage extraction or TRAIN admission has occurred.


## Coverage execution checkpoint — 2026-10-30

v3.2 recovery runner and tests are at `tools/data/question_pool_coverage_execution_v3_2.py` and `tests/test_question_pool_coverage_execution_v3_2.py`; fresh artifact is `reports/question-pool-semantic-review-v1/coverage-full92-v9-execution-v3_2/` (preflight SHA `c6674f9a0c7eab99332389b98de78d4e82bcdafa20d70fc4412d693cc7074633`). Root independently ran the focused suite: **60 passed**. Manifest issues: none; 317 input hashes match. Recovery reconstructs api293 from its immutable wire (`gemini-3.8-flash-n`) after removing one exact outer JSON fence in a derived artifact. The existing raw `.json` remains a parser error and its raw/request/wire receipts are unchanged. Root reviewed controls: **29 propositions / 20 source bodies**, gate `PASS_FRESH_COVERAGE_CONTROLS` (Silver only).

The bulk run stopped at api346 after **52 successful new provider responses total (including the two fresh pilot controls)**; api293 is a reused response, not a new call. Independent receipt verification confirms 53 valid packet outputs including recovered api293. api346 (`ND-156-2024::dieu_9::coverage_batch_1`) hit the 180-second client timeout, with no wire/model and no corresponding 9router usageHistory row. Nineteen recent Gemini 3.8 history entries through api345 were `ok`; do not call this quota exhaustion. It remains unlabeled. Runner saved its error and stopped before sending subsequent packets; **49 packet IDs remain** (the failed packet plus 48 never sent). Live ledger: **347 / 7,306,937** reservations/tokens.

Next: isolated v3.3, 300-second timeout, carry forward only hash-verified successful receipts, preserve api346 failure history, reserve and execute exactly 49 remaining requests under a new live preflight. No training admission or denominator/coverage claim until complete validation and semantic review.


## Coverage v3.4 schema checkpoint (2026-10-30)

- v3.3 reached 76/102 attempted packets: 75 schema-valid, one schema-only failure at api369 (`ND-236-2026::dieu_17::coverage_batch_1`). api367 was valid; the earlier progress message attributing the schema stop to api367 was corrected by inspecting `state.json`. All three api369 body dispositions had status `extracted` and reason `null`; this was the only failed schema condition. Actual wire alias was `gemini-3.8-flash-n`.
- v3.4 accepts null reason only for extracted dispositions through an in-memory derived validation view. Non-extracted null reasons remain invalid; provider raw/request/wire and legal text are unchanged. Three regression tests pass, including the actual api369 receipt and hash immutability. No semantic verdict is created by this adapter.
- Active artifact: `reports/question-pool-semantic-review-v1/coverage-full92-v11-execution-v3_4b/`. Preflight SHA `a51a2da4bbadb59d79abddea2052c4de20c812fc6bdea69086577358827f93d0`; root gate SHA `e5211bf3eae1ad7aa44a82f1f4b9ef5ca180f6f1b31e6111e47958cf33b1cbe1`. Manifest/input hashes and root gate independently verified. Carries76 verified packet receipts (including derived schema acceptance for api369), retains the historical api346 timeout, sends26 never-completed packets. Budget:370/7,695,577 prior +26/478,979 reserved =396/8,174,556 projected.
- Initial preparatory `coverage-full92-v11-execution-v3_4/` was never executed and is superseded by v3_4b after correcting a stale derived summary field from49 to26. Do not execute it.
- Independent read-only check during the run verified9 new response/request/wire sets,67 extracted units at schema level, actual aliases all `gemini-3.8-flash-n`, no schema/identity errors. This is progress evidence, not full-batch or semantic approval.
- `graphify` is absent on PATH; `py -m graphify update .` produced no output and was interrupted after approximately70 seconds. Graph update is not claimed complete.
- Remaining: finish26-packet run, reconstruct all102 successful packet receipts from immutable wires, then semantic review/normalization and coverage denominator mapping. TRAIN and production remain locked.


## Full102 coverage extraction completed (2026-10-30)

v3_4b bulk exited0 with102/102 identity/schema-valid packet attempts and no
unlabeled packet IDs. Root independently reconstructed every attempt from
pinned packet/request/raw/wire receipts, using existing api293 recovery and
the v3.4 extracted-null-reason schema view. Verified:102 packets,555 target
bodies,555 dispositions,613 extracted units; all wire aliases
`gemini-3.8-flash-n`, zero receipt/schema errors, zero extracted-without-unit
or non-extracted-with-unit flags, zero same-family exact fact duplicate groups.
Body dispositions:533 extracted,7 heading_locator,15 reference_dependency.
Model classifications:471 normative,69 administrative,55 amendment,18 validity;
606 road_domain=true /7 false are model labels, not independent acceptance.

Provider-reported usage for these102 successful packet responses:1,120,820
prompt tokens +213,596 completion =1,334,416 reported total. Separately reported
reasoning tokens:706,144; not added to total a second time. Shared cumulative
ledger after extraction:396 requests /8,174,556 reserved tokens. This ledger
includes other campaign work and failed reservations; do not confuse it with
actual successful coverage usage above.

No semantic denominator or TRAIN admission. Existing legacy inventory scripts
do not consume this102-packet package. Root has issued one bounded9router
codegen request for the new offline receipt/Silver exporter under
`coverage-ledger-authoring-v1/`; raw code remains proposed until reviewed,
tested and integrated. This request is separate from legal semantic review.


## Worker latency change (2026-10-30)

User requested cutting off silent long-running workers and asking again. New
worker deadline90 seconds with at most one smaller-task retry; preserve all
request reservations and partial evidence. Gemini authoring api396 timed out
at300 seconds without wire and remains unusable; Sonnet authoring api397 is
being watched under the new90-second cancellation limit. No provider quota
exhaustion is established. This does not affect completed102 coverage outputs.


## Read-only LABEL_TOKEN_SPLIT reconciliation (2026-10-30)

Root rebuilt the semantic-stage manifest and controller from actual proof files:
no manifest/controller issues; SOURCE_REBIND and SEMANTIC_REVIEW passed for
original-revision accounting,661 total/132 retained/483 dispositions/178pending.
This does not promote the57 repaired revisions.

Independent worker reconciled negative job IDs:115 historical queries plus22
newpath queries, disjoint137/178.41 queries lack eligible current negative
coverage (40 have no jobs, s500_0267 has drafts but no eligible result). The
historical115 includes four deficits now filled by eight root-checked v3
negatives; that supplement does not fill the other41 queries. Supported178
split states:70 reconciled inherited TRAIN component,68 verified inherited
TRAIN component,40 pending relation/component. These are mapping states, not
final admission receipts.

Historical Sonnet independent sample:42 items,4 resolved,38pending across31
query IDs. pending-single-item-packets.json is stale at39 and repeats already
resolved amendment-question-005::historical-rejudge::1. Resume must derive the
38 actual pending IDs from partial-progress.json and reconstruct resolved
receipts; preflight-v4 budget is stale. There is no compatible existing safe
singleton resume runner. api281 cross-record contamination invalidates its
rows; api282 singleton supersedes #005, root separately decided #009.

Repair negatives belong to57 quarantined original revisions, no overlap with
178 supported originals:114 Gemini Silver negatives; independent sample12/114,
102 not independently reviewed. Do not count them as resolved original labels.

Next label work: verify missing41 ID set against registry/current facts, mine
source-bound candidates only where split eligibility is proved, resolve/hold
40 source relations with explicit evidence, complete38 independent singleton
sample reviews in a new pinned/durable runner, then rerun label/token/split
gates. No silent rerun of old historical first-pass or repair export commands.


## s500_0267 negative completion and source-group reconciliation (2026-10-30)

Exact-set reconciliation shows40 no-job supported questions ==40 supported
source/split-pending relation IDs; these are not41 unmined eligible questions.
Of138 currently split-eligible supported originals,137 had reviewed negative
candidate coverage; s500_0267 was the only adapter omission. Its current all235
positive audit matches the original packet/fact hash; old all223 lacks its row.

Root manually read both draft passages against the exact15m2-per-instrument
fact and recorded two zero-support reasons in
`reports/question-pool-s5000267-negative-root-review-v1/`. Initial source-group
uncertainty was resolved by reading the actual latest wave24 admitted train,
exact chunk split decision, document component registry and v6 lineage. The
ND67 d6 candidate's old new::ND67/quarantine inventory is pre-admission metadata,
not a proven current conflict. The exact candidate occurs in the manifest-
verified frozen train record under amendment-doc-group::ND-105-2025. Parent
question's historic negative label was NOT reused for the current question.

New immutable derivative:
`reports/question-pool-s5000267-negative-completion-v2/`. Two content-distinct
manual zero-support negatives; exact source-body hashes verified; tokenizer
recaptured actual query+passage at133/109 tokens under384, full query/passage
visible, tokenizer hash matched. Only candidate2 source-group metadata is
rebound; fact/query/passage/canonical family unchanged. Manifest verifies.
No provider calls; current labels remain out of TRAIN pending global gates.
These two are easy cross-topic negatives, not a hard-negative mining claim.

40 supported IDs remain quarantined in13 relation jobs; missing article/doc
closure cannot be replaced by empty gold_members. Latest wave24 group closure
does not cover these13 families; amendment source texts are retained.


## Count semantics and independent completion proof (2026-10-30)

Do not add historical retained132 to eligible138. The178 currently supported
originals comprise115 historically admitted IDs and63 other IDs. Of these,
138 have resolved TRAIN-component paths (115 historical +23 other);40 other
IDs remain relation/split-quarantined. The57 semantic-quarantine originals
comprise17 historical admitted IDs and40 others; these are current-protocol
dispositions, not a claim about actual production model training lineage.
Current final decisions reconstruct to404 gold_reserved +22 quarantined_source
+57 quarantined_scope =483, leaving178 pending. There are no newly recertified
TRAIN receipts in that controller edition.

s5000267 completion-v2 independently reviewed in a separate immutable folder:
`reports/question-pool-s5000267-negative-completion-v2-independent-review-v1/`.
Reviewer Codex /root/fill_four_negative_deficits; actual two passages/facts,
source bindings/token captures/rebound groups and all hash inputs checked.
Manifest SHA b0eddcb562891f8c75486b86300e23d695879ee3456027dbf9522110db735d0d;
zero verifier issues;2/2 zero-support negative labels, no global/TRAIN gate.

Graph update completed successfully with `py -u -X utf8 -m graphify update .`:
21,509 nodes,69,274 edges,675 communities; AST-only/no LLM. Optional SQL parser
missing and one virtualenv header syntax warning do not certify those files.


## Resume gate verification (2026-10-30)

User renewed end-to-end continuation and explicitly permitted 9router workers.
Codex coordinates and verifies; new implementation authoring stays with router
workers. Three independent tracks resumed: receipt-ledger implementation/tests,
38 historical independent singleton judgments, and source/split quarantine proof.

Read-only manifest verification passed for census-v2, source-rebind-v4,
semantic-stage-v1, split-resolution-v6, s5000267 completion-v2 and its independent
review, and historical-negative-deficit-v3-root-review (7 packages, zero issues).
Focused command `py -m pytest --confcutdir=tests tests/test_question_pool_campaign.py
tests/test_question_pool_label_gate.py tests/test_question_pool_semantic_stage.py -q`
passed 31 tests. These tests cover existing harness behavior, not the unfinished
current label-adapter or legal semantic correctness. Do not execute the obsolete
question_pool_label_gate.export as a current final gate: it hardcodes earlier
review folders and does not consume later singleton/deficit/s5000267 receipts.

Current controller remains CONTINUE_LABEL_TOKEN_SPLIT; no TRAIN promotion,
new model training or production changes occurred in this resume checkpoint.


## Current supported source/token proof

New immutable `reports/question-pool-supported-split-proof-v1/` was produced
by Codex /root/split_gate_finish and independently manifest/partition-checked
by root. All178 supported originals have exact runtime384 and quote recaptures.
Eligible138 =115 historical +23 other; quarantined40 =24 relation-component
pending +16 component-split pending. The40 supported rows occupy10 families;
13 relation jobs cover71 originals overall. Earlier shorthand13 families for
the40 supported subset was imprecise and is superseded by these exact counts.
70 Gold input hashes checked; zero direct matches among40 is not proof of no
relation-based overlap. Gate is source/token accounting only, labels and TRAIN
remain false. Manifest SHA9b3e6f8758a7277b7c5e99a07314044344b8643b9e2e6843f97b9c1ea14f247d.


## Receipt ledger checkpoint PASS (2026-10-30)

9router-authored implementation integrated at
`tools/data/question_pool_coverage_receipt_ledger.py`; focused tests at
`tests/test_question_pool_coverage_receipt_ledger.py`. Root reran focused suite:
13 passed in6.28s, no skips. Fresh immutable export:
`reports/question-pool-coverage-receipt-ledger-v1/`; root verified manifest with
zero issues and observed102 packets/555 bodies/613 Silver units/555 bindings.
Manifest SHA ce50ef5f272839a26368a371641b25b54c5adb4620a3ce73e28d15c2c30f58b4.
Gate PASS_RECEIPT_SCHEMA_QUOTE_INTEGRITY_ONLY; semantic denominator null and
TRAIN false. Authoring checkpoint/provenance in coverage-ledger-authoring-
sonnet-module-v3/receipt-checkpoint.json. Continue LABEL_TOKEN_SPLIT; do not
confuse this checkpoint with full campaign PASS.

Independent negative sample found one uncertain s5000046 pair0 and one
inconsistent response for s5000077 pair0. Lineage verification corrected the
initial diagnosis: these were already unlabeled/partial in historical reviews,
not established false-accepted negatives. Both stay outside negatives; current
replacement pairs remain subject to exact-fact/source/token checks. Never infer
a false acceptance solely from reviewing a deliberately nonnegative control.


## Active model route cleanup
Current workers use question_pool_worker_route.make_client; model and accepted upstream aliases are configured in local .env (ignored).11 focused tests passed and actual api471 probe requested Gemini3.8 and received gemini-3.8-flash-n stop successfully. Historical safe_sender hardcoded3Flash and ignored client model; preserve pinned archival source bytes, never invoke for new jobs. New CLI rejects legacy execution. Route proof manifest verified zero issues. Model route configuration fix does not recertify old labels or finish pool reconciliation.
