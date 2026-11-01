# Whole question pool reconciliation implementation plan

> **For agentic workers:** Use executing-plans or subagent-driven-development;
> continue without asking at intermediate checkpoints. Record commands,
> artifacts, metrics and rulings here. Checkboxes describe actual completion.

**Goal:** Account for all661 existing questionIDs, reuse valid work, measure
semantic coverage and fill only verified gaps before choosing a training set.

**Architecture:** Immutable input registry plus revision-bound decision receipts
and sequential stage gates. Current132 TRAIN is retained as an existing package;
the529 remaining rows receive explicit source/label/split dispositions.

**Tech Stack:** Python3.12, JSON/JSONL, pytest, existing tokenizer384 and source,
split, label and coverage verifiers. Optional bounded9router workers.

**Spec:** `docs/superpowers/specs/2026-10-30-question-pool-reconciliation-design.md`

## Global constraints

Latest actual controller checkpoint: `reports/question-pool-semantic-stage-v1/status.json`
continues to report `CONTINUE_LABEL_TOKEN_SPLIT`: 661 unique questions, 132 retained
current TRAIN, 483 verified dispositions, 178 pending, `train_ready=false`. The earlier
coverage-full92-v6 preflight and model contract are stale; do not launch that runner.

Latest coverage execution is `coverage-full92-v11-execution-v3_4b`, prepared
against 370 cumulative requests / 7,695,577 reserved tokens. Its remaining26
requests project396 / 8,174,556 under the shared500 / 15,000,000 cap. Check the
live request ledger for current consumption; these are preflight figures.
Historical api286/api287 route-mismatched judgments remain invalid. Their eight
deficit candidates were subsequently reviewed on the verified Gemini3.8 route
and independently root-checked in the v3 deficit review; they remain Silver.
Client timeout alone is not evidence of exhausted provider quota.

Coverage controls are now independently root-reviewed in
`reports/question-pool-semantic-review-v1/coverage-contract-controls-gemini38-root-gate-v1/`.
The normalized control revision passes 29/29 exact quote bindings and 20/20 source-body
dispositions. This gate permits extraction-only bulk work as Silver; it does not pass
whole-corpus denominator, question labels, split, or TRAIN gates. A new runner must
validate the actual wire model alias `gemini-3.8-flash-n` and use fresh cumulative
preflight before any bulk call. Existing v6 totals (280 prior requests) are obsolete.


- No automatic re-generation, source mutation, hidden admission or softened Gold
  protection. All historical rows and hashes stay traceable.
-661 is initial pool cardinality;132 is admittedsubset;529 need reconciliation.
- Future question/fact/source edits create revisions and invalidate old reviews.
- Canonical source-family, runtime384, exact facts and real review provenance
  are mandatory. `answer=null` is valid when facts/evidence are complete.
- Stop only at the terminal stage or a documented real blocker. Routine failures
  are diagnosed/fixed/retested. A worker usage error is not an account-wide verdict.

## Review focus

- Mixed historical schemas and previously corrected queries must not lose data.
- A legacy accepted flag must not admit an excluded or protected family.
- Revision duplicates are not newquestions; semantic paraphrases are not newcoverage.
- Changed decision packets or missing proof files must invalidate stagePASS.
- A source-relative amendment question must not become a current-law claim.

## Task1 — census and harness (deliver now)

Files: `tools/data/question_pool_campaign.py`, `tests/test_question_pool_campaign.py`.
Interfaces: `inventory(collections)->dict`, `validate_receipts(rows,receipts,root)->dict`,
`campaign_status(census,receipts,stage_receipts,root)->dict`.

- [x] Test nested500/plain87/mixed132 adapters, overlap handling, latest revision,
  missing query/ID, duplicateID within a source and stringadmission booleans.
- [x] Watch tests fail; implement minimal census without inheritedPASS.
- [x] Test stale rowhash, missingproof, proofhashdrift, unknown/duplicate decisions
  and later-stage skip; implement receipt-gated sequential status.
- [x] Run `py -m pytest --confcutdir=tests tests/test_question_pool_campaign.py -q`.
- [x] Run init into final `reports/question-pool-reconciliation-v2`; require661IDs,
  132 retained admissions and529 source-rebind jobs plus132 protocol rechecks. Test status reports
  `CONTINUE_SOURCE_REBIND`, not finalREADY. Commit exact files.

## Task2 — source rebinding for all661

Use census `registry.jsonl` and `revision-history.jsonl`; inputs are locked by
`manifest.json`. Each source job captures query/facts/passage from selected
row revision and compares canonical article + source-group + accepted edition.

- [x] Reconstruct historical source mappings using current canonical core and
  expansion revisions, Gold registry and packet source bytes. Check containing
  article rather than accepting an inline reference heading.
- [x] Emit `source-rebind.jsonl` with exact old/newids, sourcehash, mapping,
  eligibility, page/URL when verified and perrow evidence; no inventedmetadata.
- [x] Source equal -> semanticreview; correctedsource -> newfact/verdictrevision;
  protectedfamily -> gold_reserved/validation/test; missing -> quarantined_source.
- [x] Test erroneous heading, mixedfamily and absentGoldregistry; rerun actual
  source verifier before recording `SOURCE_REBIND` receipt. All661 accounted.

## Task3 — semantic audit and repair, not new generation

- [ ] Build packets from exact currentruntime query+passage+facts. Check complete
  enumerations, subject/vehicle, amounts/units, polarity and amendment scope.
- [ ] Reuse historical review only after verifying exact packet/fact/sourcehash
  and matching protocol; otherwise call9router or truthful Codex rejudge.
- [ ] Detect exact/semantic duplicate groups, record retainedID and reason;
  do not use question keywords to infer sourcefamily.
- [ ] Repair ordinary text/scope cases with newrevisions; quarantine ambiguous
  scope. Independent reviewer audits failures and a stratifiedaccepted sample;
  any falseaccept expands audit to the affected wave, not a silentthreshold change.
- [ ] Save rawresponses, requestbudget and stageproof; decisions never rely on
  globalPASS boolean alone. Record `SEMANTIC_REVIEW` receipt after all applicable
  questions have current verdicts or evidence-backed exclusions.

## Task4 — labels, runtime and split

- [ ] For each usablequestion rejudge all candidates against currentatomicfacts;
  preservepositive/partial/unlabeled, verify>=2 contentdistinct zerofactnegatives.
- [ ] Run exact tokenizer384 capture and quotevisibility, strictboolean/index
  tests, currentfacthash matching and allsourcefamily/group/Gold conflicts.
- [ ] Save label/split audit and final perID dispositions; no candidatepool miss
  is called rerankermiss. Record `LABEL_TOKEN_SPLIT` receipt and evidence ledger.

## Task5 — actual coverage and deficit allocation

- [ ] Freeze unifiedsemantic taxonomy for all currentaccepted core+expansion
  answerunits. Reconcile legacytopiclabels; do not label bydocumentID.
- [ ] Enumerate normativeunits, excludeforms/admin/outoftraffic with dispositions.
  Link every retainedquestion to supportedunits using exactquotes+scope review.
- [ ] Publish `coverage-by-unit.jsonl`, subject/vehicle/action/condition/threshold/
  exception matrix, covered/uncovered/protected/uncertainunits and source coverage.
  Queryvariants and distinctunits must be separatecounts.
- [ ] Record `COVERAGE` receipt only when denominatorandmapping evidenceverified.
  Missingcoverage -> deficitjobs prioritized by contentcomplexity/need, never
  evenly perarticle or arbitraryquestioncount.

## Task6 — gap-only generation and freeze

- [ ] If no eligible deficit: record justifiedzerojobproof. Otherwise authoronly
  missingunits, independentlyjudge and rerun Task4 pernewquestion.
- [ ] Expandedpool uses newinputrevision beyond661; preserve original661
  dispositionledger and do not mutate the initialcensus. Repeat gap assessment.
- [ ] Freeze separate TRAIN/validation/test, manifestsandPDFcitation metadata.
  All initial661 have exactlyone currentdisposition with evidence.
- [ ] Record `GAP_FILL` receipt with sourceunitcoverage and currentpoollineage.

## Task7 — sufficiency assessment and end condition

- [ ] Verify validation/testindependence; previousobservedtest is regressiononly.
- [ ] Measure sameprotocol base+candidate retrieval/conditionalreranking separately.
  Learningcurve selects byvalidation; no testguidedfixes within frozenedition.
- [ ] Predeclare budgetandacceptance beforetraining. Improvement -> freezebest;
  flat/regression -> retainbase, diagnose insufficientdata vsretrieval/context
  and report boundedSTOP_MODEL_NOT_IMPROVED, never claim countguarantees quality.
- [ ] Produce thesis-readyreport: datasetflowcounts, corpusunitcoverage, split,
  MRR/nDCG/Recall/allhit where meaningful, limitations, cost/resourceandlineage.
- [ ] Record `EVALUATION` receipt; terminal `PASS_POOL_RECONCILIATION` only after
  every mandatory stage and disposition verifies. Training/deployment is separate
  authority; thisplan does not authorize replacing production.

## Execution rules

`init` writes new immutable census; `status` is readonly; a new export uses a
newdirectory. Pendingjobs are work, not a blocker. Review/stagereceipts must
match rowhash and on-disk proofhash. Persist providerbudget acrossrestart;
one failedmodel is disabled for thatwave, no quota assumptions from404/timeouts.

TerminalSTOP requires concrete missingauthority/secret/budget/unresolvable
sourcecontradiction with evidenceandlockednextaction. Never stop because a
wavefinished while another mandatorytask is available. User need only review
highrisk sourceconflicts that cannot be resolved from accepted evidence.

## Harness usage and current checkpoint

Current stage: `CONTINUE_SOURCE_REBIND`; no semantic recertification or new
question generation occurred while building this harness.

```powershell
py -m tools.data.question_pool_campaign status --campaign reports/question-pool-reconciliation-v2
py -m tools.data.question_pool_campaign status --campaign reports/question-pool-reconciliation-v2 --decisions PATH_TO_DECISIONS.jsonl --stages PATH_TO_STAGE_RECEIPTS.json
```

For a new approved input edition, use `init --output reports/NEW_UNIQUE_REVISION`.
Never re-init an existing outputdirectory. Templates are inside the censusfolder.
Workqueue includes529 canonical-source jobs and132 current-package rechecks.
Initial final-dispositions pending661 is intentional:132 memberships are retained,
not recertified under the new whole-pool protocol.

The controller ships census, immutable input/hash checks, revision history,
perID decisions and sequential evidence-driven stage control. Semantic source
rebinding, label repair, coverage review and GPU evaluation remain Tasks2–7;
this command does not fabricate those results. Existing verifier modules are
reused by those tasks, not rerun implicitly by reading historicalPASS flags.

Final split decisions must use specialized authoritative adapters. Initial
trainadapter recognizes the existing132 package after manifest and exactrow
verification. Handwritten `checks=true` cannot admit any of the529. Task4 must
register a verified new admission edition/newcensus before newly accepted rows
can receive TRAIN status. Validation/test freeze adapters likewise remain
explicit Task4 work, not generic JSON approvals.

All stage receipts bind registryhash, currentdecisionledgerhash and predecessor
proofhash. Updating any decision invalidates the prior stagechain. Evidence
files are contenthashed; missing/tampered files, stringbooleans and skipped
stages fail closed. Excluded/quarantined decisions remain visible and never
certify modelquality or corpuscoverage.

Verification:14 focusedtests PASS after observedRED→GREEN fixes for fakeadmission
proofs and stale stageledger binding. Independent read-only review found those
two issues; regressiontests now reproduce and block both. Actual init/status:
719 source records,58 historical revisionoccurrences removed,661 selectedIDs,
132 retainedTRAIN and529 pendingreconciliation. Outputs and inputhashes verify.
Prototype censusv1 remains preserved; downstream work must use finalv2.

Git byte-fidelity check: initial staging normalized CRLF in the new reportfolder.
Added `.gitattributes` rule preserving exact artifactbytes, restaged without
changing pinned workingcopy bytes, and verified every staged outputblob SHA256
against manifest. All matched. Combined harness/adjacent regression suite21 PASS.

No9router calls were needed for plan/controller creation. Optional worker
budget, sourceconflict and review handling remain governed by the execution
rules above. Next action is Task2, starting with the529 unadmitted rows; do not
start another arbitrary24-question generation wave.

## Execution checkpoint — source and scope groundwork

Ruling: semantic rejudge uses a new offline dataset contract
`question-pool-offline-pair384-v1`: exact current censusquery and exact accepted
canonical chunkbody, pinned tokenizer344e…/longest-first384. Existing admitted
passages may be retained when separately bound. No live normalization/capture
claim; no automatic `heading_chain` prepend. Metadata scope context is not
runtime evidence until source-verified under a new assemblyrevision.

Final source edition is `reports/question-pool-source-rebind-v4`:661 accounted,
154source_equal,81rebound,404protected,17ambiguous,5unmatched. All132 retained
TRAIN are source_equal; no protected/ambiguous/unmatched retained row. The known
NĐ156 Điều29 boundary-repair supplemental chunk was bound by exact hashed MD
span and verified parent article, without mutating the canonical corpus.
V3→V4 changes only mapping-evidence order for four ambiguous IDs; all235 eligible
rows and all12 pilot packets are unchanged. Earlier preliminary comparisons
were superseded, not evidence of content change.

Coverage groundwork `reports/question-pool-coverage-inventory-v2` keeps9351
structural units;347 have tentative quote matches from505 queryvariants. No
verified whole-corpus semantic denominator exists yet; coveragepercent=null,
protectedcount=null. Existing327 reviewed proposition references are retained
separately. No gapgeneration or COVERAGE receipt until denominator verified.

Provider:3 tiny probes bounded and persisted.3.6high and3.1prolow returned404;
`ag/gemini-3-flash` succeeded. This is not quotaexhaustion. New semanticpilot
must cover all available historical schemas and include current132 controls;
independent root inspection is required before whole eligible batch.

Root completed independent reading of all12 pilot query/facts/visible passages,
reconstructed every raw verdict/prompt/hash and recorded12 distinct audit reasons:
`reports/question-pool-semantic-review-v1/packets-v2/root-independent-audit.json`.
`root-independent-gate.json`: unlocked,0missing audits,0observed falseaccepts.
This is semantic-positive review only, not negative/split/TRAIN certification.
Only8 pilot rows are among235 eligible;4 pilot rows remain protected.
Remaining227 semantic jobs use batch6:38 further calls,47 total including
3probes+6pilot; projected reservation1,984,871 within existing2m/60call budget.
Actual usage at pilot checkpoint:9calls,72,252 provider-reported tokens.
No budget reset and no automatic retry beyond persistent provider gate.

Verification command: `py -m pytest --confcutdir=tests
tests/test_question_pool_campaign.py tests/test_question_pool_source_rebind.py
tests/test_question_pool_semantic_review.py tests/test_question_pool_coverage_inventory.py -q`
=>40PASS. A verified-current-source adapter now resolves protected canonical
families from sourcev4 rather than stale legacy family claims; regression test
uses differing old/current families and pinned authoritative registry.

Task2 accepted by actual readonly controller: `reports/question-pool-source-stage-v1`.
`SOURCE_REBIND` passed;426 final dispositions (404protected+22sourcequarantine),
235 pending final dispositions. Existing132 memberships retained, not falsely
recertified. Accounting ledger covers661; actual status `CONTINUE_SEMANTIC_REVIEW`,
issues[]. Source bridge5 regression tests pass; all pinned manifests verified.

Duplicate groundwork: `reports/question-pool-duplicate-audit-v1`:0 exactnormalized
query groups,1 samefact/quote/family variantgroup,22 unresolvedsource rows.
No automatic exclusion; same evidence can support legitimately different questions.
Semantic dedup remains uncompleted;3 RED→GREEN focused tests preserve numbers,
polarity and sourcefamily and reject stale bindings.

Semantic v1 full review completed235 eligible rows (8pilot+227remaining), with
239 total reviews including4protectedpilot. Raw reconstruction passes, but root
stratified inspection found confirmed falseaccepts s500_0116/s500_0342 (specific
SởGTVT subject absent from runtime) ands500_0472 (topicdescription instead of
concretefacts). Entirewave remains LOCKED; no SEMANTIC_REVIEW receipt or TRAIN
admission. Deterministic scope screen covers235, flags10 for actual contextual
review; lackofflags does not certify remaining225. Source-stage receipts remain
valid and unaffected. This is source-context/label quality, not verified OCR error.

V1 cost:47requests,1,054,476 reportedtokens; reservation1,984,871/2m. Root found
tokenID/offset/sequence arrays were unnecessarily serialized to LLM. Ruling:
new strictreview revision sends slim semantic payload while retaining exact full
packet/token proof locally. Root authorizes cumulative100requests/4mreservation
for this recovery revision, carrying all47priorrequests/reservations; not a reset
or claim of providerquotaexhaustion. Require3knownbad+3good controls and independent
audit before any full rejudge. No newquestion generation or modeltraining.

Split preparation `reports/question-pool-split-resolution-v1`: among103newrows,
30 have verified existing TRAIN relationcomponent,52 need componentmapping and21
have component quarantine/pending. Among132retained,56 inheritedtraincomponent,
3 missingcomponent,73pending/quarantine. Existingmembership is not recertification;
0observed Goldcomponentconflicts among235. Freeze remains blocked until resolved.

Refinement supersedes preliminary splitdiagnosis: finalsplitresolutionv2 proves
55 prior 'missingcomponent' cases actually have components with mismatched old
groupclaims. Among103new:30exactTRAINcomponent+2uniquereconciledTRAINcomponent,
21quarantine+50mismatchpending. No absence-based TRAINassignment.32 are paths to
split verification, not admissions. Broader4770pending bodies include4769explicit
quarantines+1nosplit. Freeze is still locked;87 family relationjobs remain.

Labelreuse audit finalv2:132 currentpositive packets exactcontent/query/facts/token
match;309 existingnegative records exactsource/visiblebytes/query/factstrings
match, all nonprotected with knownfamily/group/split;each132 has>=2distinct
compatible negatives. Verdict/protocol transfer remains unverified. Earlier v1
adapter miscompared string[] and dict[] historicalfacts; regression fixed, old
artifact retained.76nested negative fact/query bindings are explicitly via parent.
Old/new factrevision hashes differ by contract; equalcontent is not equalrevision.

Independent scope review expanded to all10 flagged packets and confirmed all10
need revision, each outside132admitted. Root reviews and packet/facthash reasons
saved in `reports/question-pool-scope-screen-v1/root-independent-rejections.json`.
No unflaggedpositive certification or law-content mutation follows from this screen.

## Latest checkpoint — strict review recovery

Source/accounting commit: `06cb06d2`. Strict review stopped at228 entries because
one upstream response could not parse JSON, not because accounts exhausted quota.
222 successful entries retained;13 missing/failed entries recovered in7 calls,
batch2, into `strict-v2-full-review-recovery-v1`, preserving all failed raw.
Offline finalizer reconstructed235 exact packet/raw/request/prompt bindings at
`reports/question-pool-semantic-revalidation-v1`:177 schema-valid,176 provisional
positive,58 malformed evidence schemas and1 valid rejection. All10 known-bad
controls rejected (no falseaccept among those controls); this is not full semantic
certification. Schema failures include paraphrased or ellipsis-containing quotes
instead of exact visible substrings. They are review failures, not58 OCR errors.

Ten source repairs independently reviewed by root with real sourcehash/span and
same-article-boundary checks: `reports/question-pool-semantic-repair-drafts-v1/
root-independent-review.json`. All10 positive repairs supported; no TRAIN admission,
negative reviews invalidated, census/sourceassembly revision still required.

Bounded exactquote recovery:24/58 reviewed,22 schema-valid positive,2 remain
invalid. Third batch returned JSONDecodeError again; raw preserved in
`strict-v2-full-review` and `exact-quote-recovery-v1`. Total98/100 reservedcalls;
2calls remain, insufficient for34unreviewed+2invalid at the reliable smallbatch2
protocol (18calls needed). Controlled checkpoint `STOP_NOT_MET_REVIEW_BUDGET`:
do not increase budget again or declare acceptedpool trainready. Provider malformed
JSON is not accountquotaexhaustion. Next locked action is a new bounded review
revision for36 remaining schema jobs plus independent acceptance audit, then
labels/split/coverage. Existing132TRAIN andproduction remain unchanged.
Focused campaign/semantic/finalizer/repair regression command passed45tests.

User renewed end-to-end execution after this checkpoint and rejected stopping
on the agent-imposed100call limit. Superseding ruling: cumulative180calls/6m
reservation, all98 previouscalls retained; exactquote recoveryv2 reviews only36
remaining jobs in batches2. This is renewed work authority, not a reset or claim
that old malformed judgments became valid. Proceed to independent acceptance
audit and downstream tasks; no routine confirmation required.

Stage remains SEMANTIC_REVIEW, locked: provisional176 still need independent
accepted-sample review,58 invalid outputs need exact-evidence repair/review, and
split/labels/coverage/evaluation tasks remain. Never label this whole plan done.
## Active continuation — renewed end-to-end authority

This checkpoint supersedes the prior self-imposed STOP at100calls. Recoveryv2
completed36 jobs in18calls:30schema-valid,25positive;6invalid cannot approve.
Current raw-bound merged235ledger has223provisionalSilverpositive,6validnegative,
6invalid; independent root decisions separately resolve4knownbad invalid to
rejected originals and2other schemafailures to supported originals. Gemini raw
is unchanged. These counts are not independent semantic certification.

Independent30sample (10eachschema) found6defects: coverage_309dd7981b2d544d
omitted military/police exception;authoring-v3-02 incomplete night-shift condition;
s500_0098 omitted actual-time/customer-confirmation cost condition;s500_0102
genericcertificatefact;s500_0109 wrongcertificate type;s500_0165 missingactor.
Root confirmed source content; strengthen conditions with new factrevision, not
silently overwrite old rootpilotPASS. Sixrepairs plus remainingaccepted audit
are active. No newly admittedTRAIN or modeltraining.

Final splitlineagev6 corrects old metadata diagnosis: all132 retained have actual
latestadmission componentproof;new103 have32TRAINpaths and71pending across13families.
Latesttrain bytes explicitly pinned.164paths cover92families;120currentquote-bound
Silverproposition references in18families,74needatomicinventory. Existing references
do not certify exhaustive denominator.3family extractionpilot is authorized using
the shared cumulative180call/6m budget; no new questiongeneration yet.

Root independently reviewed all6 sample-derived repairs, including verified
Article26 actor and exact clause5 from MD. Receipt is
`reports/question-pool-independent-positive-audit-v1/repair-drafts/root-independent-review.json`.
This explicitly supersedes the earlier pilot acceptance of authoring-v3-02 for
the stronger required-condition contract; no historical verdict silently changed.
Current merged semantic ledger v4 has42 independently reviewed originalIDs
(26supported,16rejected),193modelpositives still needing independent review.
Two root schema reviews and10 original rejections are truthful Codex overrides,
not invented Gemini output. Six approved repairrevisions remain separate.

Whole remaining semantic audit continues,105 reviewed at the intermediate
checkpoint; more missingactor/genericfact/conditional omissions found and queued
for revision. No count from that intermediate checkpoint is a final gate.
Denominatorpilot3calls: ND176Article9 three administrativepropositions supported;
TT17Article8 headingonly locator must be separate from four substantive units;
ND151Article11 largepacket malformedJSON, truncation suspected but unverified
because oldhelper omitted rawwire/finishreason. New bounded helper preserves
those fields, splits complexarticle by verifiedbody with dependency markers.
No wholecorpus denominator or coveragepercent certified from pilot.


## Checkpoint 2026-10-30 ? coverage control semantic gate

- The Gemini 3.8 raw controls v1 had schema variants; immutable raw was normalized in the separate `coverage-contract-controls-gemini38-normalizer-v1` revision. Root reviewed the normalized propositions and source quotes; independent manifest/input/output hash check returned no issues, 29/29 quote substrings bind to exact source bodies, and 20/20 body dispositions map bijectively. The root gate is `PASS_CONTROL_PILOT_SEMANTICS` in `reports/question-pool-semantic-review-v1/coverage-contract-controls-gemini38-root-gate-v1/`; it permits bulk extraction only as Silver, not training.
- Gemini raw output had one merged ND39 proposition, split by root into parking-location suitability and parking-lot type enumeration. TT17 p4 and p8 quotes were widened to the contiguous clauses needed to support inherited scope. Source and raw inputs remain immutable.
- Deficit candidate calls api286/api287 requested `ag/gemini-3.8-flash-high` but actually used `ag/gemini-3-flash` because the v1 sender hardcodes its model. Both verdicts are invalidated as unlabeled; no negative admitted. Codegen request api289 timed out after 60.11 seconds, with no response/model/usage. This does not prove provider quota exhaustion. The scoped repair is to use a fail-closed v2 runner that checks the saved wire alias before interpreting any verdict.
- Current shared budget last independently reported after api289: 290 reservations / 6,340,082 reserved tokens (limits 500 / 15,000,000). Re-read the live ledger before every new provider wave; do not use stale v6 preflight totals (which stop at 280 prior requests).
- Coverage v6's model contract only accepts old Gemini Flash or Sonnet and its totals are stale. Do not launch its bulk runner. A new execution revision must explicitly verify actual Gemini 3.8 wire alias `gemini-3.8-flash-n`, carry cumulative budget, and preserve control prompt/packet lineage.
- Current overall campaign is still `CONTINUE_LABEL_TOKEN_SPLIT`: 661 unique questions; 132 retained current TRAIN; 483 verified dispositions; 178 pending; `train_ready=false`. No data is admitted to TRAIN.
- Next locked actions: finish local tests for the isolated actual-model checkers; prepare a fresh cumulative preflight for coverage and deficit review; run only after the expected route is proven from raw wire; then independently review Silver outputs and resume label/token/split gates.


## Checkpoint: coverage pilot timeout (2026-10-30)

- Negative deficit v3 completed 8/8 Gemini judgments on the requested `ag/gemini-3.8-flash-high`; both wire files reported `gemini-3.8-flash-n`. Root independently checked all eight passages against their query/facts and accepted eight zero-support negatives; 4/4 questions now have two content-distinct root-checked negatives. Evidence is separate in `reports/question-pool-historical-negative-deficit-v3-root-review/`; all remain Silver/out of TRAIN pending campaign gates. Actual Gemini usage for the two calls: 11,321 tokens.
- Coverage v8 fresh preflight: 92 source families, 102 packets/555 target bodies, 3 fresh controls required, 0 reusable, 102 planned calls/1,767,112 reserved; total projected 394 calls/8,135,776 reserved, within 500/15m. Preflight and manifests verified.
- First v8 pilot request (`api-292`) timed out in the Python client at 60.14 seconds; local `.wire.json`/response body is absent, so this response is unusable and the three controls did not pass. 9router `usageHistory` separately records this upstream request as status `ok`, requested model `gemini-3.8-flash-high`, prompt 3,192/completion 4,471/total 7,663 tokens; this establishes that the client timeout is not evidence of exhausted quota, but it does not recover the response body or verify actual wire alias. Keep the packet unlabeled/control-failed.
- Runner v3 mislabeled missing-wire timeout as confirmed model mismatch and overwrote the low-level timeout error. A v3.1 revision is being prepared: isolated 180-second coverage timeout, preserve the original error, classify missing-wire timeout as unverified, and circuit-break without sending later controls. No retry or bulk calls until new tests, source/code manifest and cumulative preflight pass.
- Current ledger after api292: 293 reserved requests / 6,390,866 tokens. Coverage v8 remains immutable and stale for execution; next execution requires a new output revision and exact fresh preflight/hash. No coverage extraction or TRAIN admission has occurred.


## Checkpoint: coverage v3.2 recovery and bulk timeout (2026-10-30)

- Root recovered api293 without rewriting its raw/request/wire receipts. The local raw failure was caused by the exact outer ```json fence not being handled; the wire reported `gemini-3.8-flash-n`, finish `stop`. Derived parser recovery passed the packet schema and root-authorized the existing ND39 p2 split into p2a/p2b. Receipt hashes are recorded in `coverage-full92-v9-execution-v3_2/`; raw API293 hashes remain unchanged.
- v3.2 fixes the attempt recorder `NameError`, classifies no-wire timeouts as unverified, raises request deadline to 180 seconds and circuit-breaks on the first unknown route/schema result. Focused suite: 60 passed. Fresh preflight SHA `c6674f9a0c7eab99332389b98de78d4e82bcdafa20d70fc4412d693cc7074633`; at preparation ledger was 294 / 6,413,068, with 101 planned requests / 1,767,112 reserved, projected 395 / 8,180,180 (within 500 / 15m). All 317 input hashes and the output manifest verified.
- Root reviewed the three controls: 29 propositions across 20 source bodies; all body dispositions were complete and all three controls had the expected actual wire alias and schema. Root gate `PASS_FRESH_COVERAGE_CONTROLS` is pinned in the execution runtime and authorizes Silver coverage extraction only.
- Bulk stopped safely after 53 new reservations, at packet `ND-156-2024::dieu_9::coverage_batch_1` (api346): client `TimeoutError` at 180 seconds, no local wire/actual model. The live router usage history has 19 recent Gemini 3.8 rows with status `ok` up to api345, but no usage row for api346. This proves neither quota exhaustion nor an upstream account failure; keep api346 unlabeled and do not retry inside the same revision. There are 52 successful new provider responses total (including the two fresh pilot controls), plus the reused/recovered api293 response; independent receipt verification confirms 53 successful packet outputs. 49 packet IDs remain. Current shared ledger is 347 reservations / 7,306,937 reserved tokens.
- New locked action: create isolated v3.3 recovery revision with 300-second deadline, verify and carry forward the 53 valid packet outputs without changing them, retain api346 as failed-attempt history, and plan exactly 49 remaining calls (retry api346 once plus 48 never-sent packets). Regenerate a live preflight and test/manifest gates before executing. No TRAIN admission or coverage-percent claim.


## Coverage v3.4 schema checkpoint (2026-10-30)

Active: `coverage-full92-v11-execution-v3_4b`; preflight SHA
`a51a2da4bbadb59d79abddea2052c4de20c812fc6bdea69086577358827f93d0`.
Carries76 verified receipts;26 remaining calls project396 requests /8,174,556
reserved tokens. Three schema regression tests pass. api369 had null reasons
for extracted dispositions; derived validation accepts this without modifying
raw receipts or legal content. Initial unexecuted v3_4 preparation is superseded.

Detailed commands/provenance/progress and graphify limitation are recorded in
`reports/question-pool-source-rebind-checkpoint.md`, section of the same name.
Next: complete batch, verify all102 receipts, then review semantics and coverage
denominator. No TRAIN admission or completed-plan claim.


### Next implementation checkpoint: offline102 receipt ledger

Worker investigation confirmed existing inventory/review scripts do not consume
the current102 execution receipts. After this provider batch, implement a new
read-only exporter/verifier in a fresh revision; do not invoke the unrelated
legacy coverage campaigns. Delegate authoring to9router after the active shared
ledger run ends; concurrent external calls would invalidate its budget binding.

Required outputs: packet-receipts.jsonl, units.silver.jsonl,
body-dispositions.jsonl, source-bindings.jsonl, summary.json and manifest.json.
Input must be the pinned execution package, exact102 packets and555 target
bodies. Reconstruct packet/prompt/request/raw/wire bindings and actual model
identity; require one successful receipt per packet with no duplicate/reused
packet ID. Handle api293 from its existing verified derived recovery and pin
the unchanged wire plus authorized split; normalize extracted null reasons
only in a derived schema view. Require an explicit reason field: missing reason
is not the same as an explicit null. No old source/code revision is rewritten.

Map each projected bN alias back to the exact source body and source records.
Attach the locally derived unchanged full-body quote with truthful provenance;
keep model fields separately. Stable unit IDs must include packet/revision,
not reuse bare p1 across packets. Body dispositions must biject to all555
targets. Flag extracted-with-no-unit or unit-with-non-extracted-disposition for
semantic review; no automatic legal text or label repair. Preserve family/split
and Gold-protection lineage from the source inventory without assuming road
domain or current validity from document identity.

Gate tests: missing/changed request/raw/wire, wrong model, duplicate packet,
response source-hash mismatch, body-set mismatch, explicit-null vs missing
reason, recovered control provenance and a mixed-domain source fixture.
The exporter may establish receipt/schema/quote integrity only. Set
semantic_denominator_verified=false, train_admitted=false and denominator=null
until actual semantic review, completeness, road-domain decisions and cross-unit
dedup are verified. Counts of units or exact quotes are not semantic coverage.

Persistence risk: v3.2 execution core saves raw/request/wire per call but saves
state.attempts after the sequence ends. Never rerun this batch from stale state
after interruption. Reconstruct already completed raw receipts offline, preserve
failed attempts, and prepare a new revision/budget covering only missing packets.
A future runner must durably checkpoint each verified attempt before the next
request; fix this in a new revision after current pinned execution finishes.


### Full102 checkpoint outcome

v3_4b completed102/102 packet attempts. Independent receipt reconstruction
verified555/555 body dispositions and613 schema-valid extracted units, no
receipt/schema errors; actual wire aliases all Gemini3.8. Detailed counts,
reported usage and provenance are in the checkpoint report. Coverage semantic
denominator and TRAIN remain unapproved. Next offline-ledger authoring was
delegated to9router; verify proposed code/tests before integrating.


### Return to sequential gate after offline receipt checkpoint

Coverage extraction is independent groundwork, not a passed COVERAGE stage.
After receipt-export tool/tests pass, return to current LABEL_TOKEN_SPLIT gate:
s5000267 pair omission now has root + independent review in immutable v2
proofs; complete38 remaining historical independent sample reviews with a
new durable singleton protocol, record40 relation/split quarantine dispositions
with source evidence, and verify all applicable current fact/token/source/Gold
checks before a new controller edition. Do not expand generation or train while
this gate is incomplete. Only then continue semantic denominator/taxonomy and
coverage mappings for the92 currently eligible families, with protected/pending
corpus scope reported separately. Historical132 is not additive to eligible138.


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


## Risk-closure continuation (user approved 2026-10-30)

Scope: enforce archived-provider CLI lockdown without modifying pinned source
bytes; rejudge only missing current fact-bound labels through the .env factory;
resolve or explicitly quarantine source40; assess source-bound coverage units
without treating integrity-only outputs as semantic certification. Three workers
run independent tracks, shared provider budget/history retained. Current limit
600 cumulative requests /15,000,000 reserved tokens; this supersedes former
500 request checkpoint and does not reset any reservation. Labels have priority
over coverage provider calls; fresh preflight must prove both fit.
No generation, model training or production replacement is authorized by this
risk repair. Terminal risk checkpoint requires enforced legacy guard tests,
actual label perID receipts/dispositions, source quarantine enforcement and
coverage semantic verdict/gaps; unresolved evidence stays blocked, never forced
PASS. Continue ordinary failures autonomously.


Ruling: risk-closure provider cap may extend to700 cumulative requests while
retaining15m token reservation and all prior attempts. Reason: coverage18-body
pilot timed out90s, requiring one smaller6-body pilot and potentially93 small
calls; labels retain priority. Extension is not quota reset or semantic approval.
Fresh actual preflight and successful smaller pilot required before any bulk.
A second silent response stops that route revision; do not infer quota or keep
retrying. Archive CLI guard integration passed71tests and committed870e9082.


## Handoff checkpoint: latest completed work (2026-10-30)

Latest Git commit at this checkpoint:870e9082 (archived provider CLI guard).
Earlier1992bd58 env-driven model route;698f6792 pinned-byte attributes.
Uncommitted completed source/coverage containment: admission_guard.py,
risk_gate_receipts.py and tests; actual export
reports/question-pool-risk-closure-admission-receipts-v1/source-risk-gates-v1/.
Source138 prerequisite receipts;40IDs/10families excluded;613coverage excluded
frompromotion (13 supported,600 unreviewed), noTRAIN/controllerPASS.

Labels worker now COMPLETE146/146 selected current negative receipts:144fresh
in72calls actualgemini-3.8-flash-n plus2exactreusedSonnet. No retries/timeouts/
schemafailures;335495new reportedtokens. Frozen proof
reports/question-pool-current-negative-route-v1/manifest.json and
final-receipt-summary.json. Shared548requests/10263949reserved (notactualusage).
Earlier public74/146 and100/146 counts superseded.
NEXT: independently verify final labels manifest/raw, integrate byquery with
existingvalidnegatives and sourceguard, persistnegative-role receipts and perID
readiness; runfocusedtests; scopedcommit completedriskwork (avoidold dirty
files). Coveragebulk STOP_NOT_MET_PROVIDER_LATENCY remains bounded,600unreviewed
unitsblocked. Do not claimwholeplancomplete/trainready. Newchat must readthis
plan/checkpoint andAGENTS; chatmemory is not the source oftruth.


## Latest verified checkpoint (2026-10-30, supersedes partial status above)

Current negative route review is complete146/146. Integrated source/label
ledger: `reports/question-pool-current-label-ledger-v1/`, manifest SHA
c68568c4a45521b45fc65f289e4e9767fa67dd09bdcb43700a354346035f29d5;
independent read-only verifier returned0 manifest issues. It revalidates all
146 request/raw/wire/fact/query receipts and labels through the existing strict
adjudicator. Of138 source-eligible original questions,89 have >=2 distinct current
negative passages;49 still miss the minimum because25 candidate passage sources
are not in the guard's accepted latest-admission chunk registry. Source-role
receipts total225. Do not accept these25 merely from model labels; verify exact
current chunk split/admission and Gold closure or leave blocked. TRAIN/controller
remain false. Full source quarantine/coverage containment were linked and rechecked.

Coverage risk closure remains bounded at13 semantic-supported units/9 bodies;
600 units/546 bodies unreviewed and all613 units excluded from promotion.
Two 90s batch timeouts, one6body retry timeout, one3body retry success; no quota
exhaustion conclusion. Gate `STOP_NOT_MET_PROVIDER_LATENCY` applies to remaining
coverage run only. The 40 source IDs/10 families remain quarantined; 138 rows are
source prerequisites only and72 lack exact current train-admission witness.

Current integration suite command:
`py -m pytest --confcutdir=tests tests/test_question_pool_admission_guard.py tests/test_question_pool_risk_gate_receipts.py tests/test_question_pool_legacy_cli_guard.py tests/test_question_pool_worker_route.py tests/test_question_pool_coverage_receipt_ledger.py -q`
Result97 passed in15.15s. Next: close/reaffirm exact source evidence for25 candidate
passages, produce new ledger revision if any become eligible, and commit scoped
risk-gate artifacts. Do not reuse earlier status74/146 or89-query denominator
as final after any source rebind.


### Exact lineage audit for the25 blocked negative candidates

New immutable recovery audit `reports/question-pool-current-label-source-candidate-
recovery-v1/` matches all25 route candidate IDs to their prepared family/chunk/body
metadata, but source bytes fail independent verification:0/25 source-file hashes
match (24 accessible mismatch;1 unavailable). They remain source_candidate_unknown;
no source group promoted. Two other prior blocked entries are distinct from these25
route entries. Coverage stays89/138 queries meeting two negatives,49 below. The
reviewed recovery manifest verifies zero issues, no provider calls. Root's graphify
update completed:21,868 nodes,70,156 edges,654 communities; optional SQL parser
missing warning only.

Next bounded action: mine replacements only from the exact688 current accepted
TRAIN chunks inside SourceGate, not from source-family metadata alone. Current
deficit sum75 across49 queries; batch2 allows up to38 calls, within remaining52
request budget if a fresh actual reservation preflight fits. A pilot plus strict
source/token/zero-fact checks is required. No new query generation.

## Checkpoint: source-safe negative re-mine (2026-10-30)

The local 9router gateway was absent. Starting through the tray dropped the
`--host` argument and rebound to `0.0.0.0`; that process was stopped. The gateway
used for this run was started from `app/custom-server.js` with
`HOSTNAME=127.0.0.1`, verified by `/v1/models`=200 and a `127.0.0.1` listener.
No provider request was sent before health passed.

The first worker sender masked a transport failure by expecting a missing wire
file. An immutable route v2 helper and regression test were added. Diagnostic
request `api-549-68a05294d2e9aa06` passed request/raw/wire hashes, actual alias
`gemini-3.8-flash-n`, `finish_reason=stop`, schema and source gates. Codex
independently confirmed it as a strict zero-fact negative. `api-548` remains a
failed/no-wire receipt without a proven provider cause; do not call it quota
exhaustion.

The continuation reviewed 74 distinct candidate packets. Current dispositions:
69 strict negatives, one model-positive that root dispositioned as partial, one
further partial from a bounded timeout recovery, and three unlabeled (two
duplicate JSON keys in `api-581`; one timeout candidate `wave-b-10` after
`api-586`). Request `api-575` has no raw/wire and an unknown provider outcome;
retain its 13,214-token reservation. `api-576` was a new request ID for the
same candidate pair and succeeded; do not infer the exact outcome of `api-575`
from its static `reserved_before_send` field.

Codex independently replayed hashes, wire alias, finish reason, strict
adjudicator and exact current source/SourceGate bindings for all 74 packets and
the bounded `api-587` recovery. The repeated `wave-b-09` is explicitly linked
to `api-586` as a recovery attempt, not a second dataset row. Root audit:
`reports/question-pool-safe-negative-remine-v1/root-final-audit-v2.json`.
No TRAIN admission was made.

The prior ledger had 89/138 queries with at least two negatives. Adding 70
verified negatives (including the separately root-reviewed diagnostic) raises
this to 133/138. Five queries each still lack one verified negative:
`coverage_ed5e74e476b02bd8`, `s500_0454`, `s500_0458`, `wave-b-09`, and
`wave-b-10`. The two `api-581` candidates were not retried. The three
unresolved candidate rows are not negatives. Root marked the model-positive
case `partial`: the passage names vocational education institutions but does
not explicitly identify learners there. Keep it out of both positive and
negative roles.

Next: fresh preflight under the shared lock; retry the two `api-581` candidates
as single-candidate packets; mine three new exact-source-gated candidates for
the `coverage_ed5e...`, `wave-b-09`, and `wave-b-10` deficits. Preserve old
receipts, validate each new wire/hash/schema/quote/source and checkpoint before
the next send. Rebuild the per-query ledger after all dispositions are known.
Target: 138/138 queries with two verified negatives. If a row remains below
two after bounded attempts, leave it blocked. Risk coverage still has 600
unreviewed units and is separately blocked by provider latency; do not claim
TRAIN-ready.


## Checkpoint: source-safe negative re-mine closed (2026-10-30)

The bounded source-safe negative re-mine reached its target. The immutable ledger
derivative is `reports/question-pool-current-label-ledger-v2/`: 138/138 source-
eligible questions now have at least two distinct current negative passages;
the inventory contains 300 unique negative passages, up from 225. The derivative
adds exactly 75 audited negatives (70 from the prior audited continuation and 5
new root-adjudicated candidates). The old v1 ledger and its blocked/source/split/
Gold/controller/train dispositions remain unchanged. `train_admitted` and
`controller_admission` are false throughout.

Root independently checked the five new negatives against the exact query/facts,
visible passage, source file and current SourceGate mapping. The Gemini wire alias
was `gemini-3.8-flash-n`, with complete `stop` responses and valid schema. Two
other candidates were partial and one was positive; none entered the negative
ledger. `api-592` remains a request-only unknown outcome with its 11,020-token
reservation retained and no label. Root evidence: `reports/question-pool-safe-
negative-remine-v2/root-semantic-review-v1.json`; aggregate audit:
`reports/question-pool-safe-negative-remine-v2/root-final-audit-v3.json`.
The ledger SHA256 is `fe4d9fd5c43bd55ea675c3417416a3effbcb7427b6272d2042cce17f1a9fcbbc`;
the manifest SHA256 is `be477aed88acf3d37a632b5e876b1b123442762905226271d1143fed85fb9ff1`.

The run used 598/600 request slots and 10,917,414/15,000,000 reserved tokens;
the eight persisted responses report 33,464 actual tokens. Focused regression
suite: 100 passed. Graphify update completed (21,990 nodes, 70,663 edges, 692
communities).

This closes only the negative-minimum checkpoint. The separate coverage gate is
still `STOP_NOT_MET_PROVIDER_LATENCY`: 13/613 semantic units supported, 600
unreviewed across 546 bodies; all 613 remain excluded from promotion. No TRAIN
readiness or controller PASS is claimed. Next: keep this ledger frozen; resume
coverage work only after a fresh latency/call-budget plan with a successful small
pilot, then independently audit all completed receipts before moving to
question-set split/validation/test and training readiness.


## Checkpoint: semantic coverage resume and bounded stop (2026-10-31)

Resumed coverage from the 613-unit / 555-body / 92-family bounded Silver scope.
The old v2/v3 output was kept immutable and a fresh preflight was created under
`reports/question-pool-source-coverage-risk-closure-v1/semantic-remaining-v4/`.
That preflight found 546 unfinished bodies / 600 unfinished units; 92 calls
projected 690/700 cumulative requests and 12,522,026/15,000,000 reserved tokens.
The 3-body pilot `api-598` timed out at 90.11s without wire (14,106 tokens
reserved and retained). Its one-body retry `api-599` succeeded in 15.39s with
wire `gemini-3.8-flash-n`, 4,208 reported tokens, and root source review PASS.

A new v5 preflight included that failed reservation and successful retry. Its
2-body pilot `api-600` passed wire/schema/source checks in 22.92s (5,844 tokens).
The first 6-body batch `api-601` timed out at 90.09s; the allowed smaller
3-body retry `api-602` succeeded in 47.02s (9,286 tokens). Root review found two
supported facts and one explicit `exclude_non_normative` administrative
delegation. No source bytes or prior verdicts were rewritten.

The v6 preflight covered 540 bodies / 594 units in 90 six-body batches. It
projected 693/700 cumulative calls and 12,563,479/15,000,000 reserved tokens.
Two 6-body packets completed and passed receipt/schema/exact-source-quote
verification (`api-603`: 65.27s / 13,684 tokens; `api-604`: 85.22s / 15,771
tokens). `api-605` then timed out after 90.02s, and its single smaller 3-body
retry `api-606` also timed out after 90.09s without wire. Per the latency rule,
this route revision is stopped; both reservations remain in the shared ledger.
This is provider latency evidence, not proof of quota exhaustion.

Aggregate bounded status is recorded in
`reports/question-pool-source-coverage-risk-closure-v1/semantic-remaining-v6/root-progress-audit-v1.json`:
28 supported units, 2 excluded non-normative units, 1 unsupported unit, and 582
unreviewed; 24 bodies complete locally, 2 excluded, 1 unresolved, and 528
unreviewed. A point-2 fact that expands a referenced point 3(d) beyond its local
passage remains unsupported/unresolved; do not count the cross-reference as
evidence. The whole-corpus denominator is still unverified, and TRAIN/dataset
promotion remain false.

The focused question-pool suite passed 100 tests in 20.93s. Graphify's installed
binary was not on PATH; invoking the located Python Scripts binary with
`--update --code-only --no-viz` updated the AST graph to 21,676 nodes, 70,773
edges, 740 communities. Non-code extraction was skipped because no graphify LLM
key is configured; no Gemini call was made for graphify.

**Current gate: `STOP_NOT_MET_PROVIDER_LATENCY` for semantic coverage only.**
Next locked action: inspect local 9router diagnostics for `api-605`/`api-606`
without sending more provider requests; if a reliable route or smaller-payload
strategy is established, create a fresh immutable revision and cumulative
preflight. Keep all unfinished facts excluded from promotion and do not train.


## Checkpoint: streamed completion recovery and bulk preflight (2026-10-31)

Read-only 9router SQLite diagnostics found 9 nearby Antigravity / Gemini 3.8
`status=ok` rows, but no correlation IDs/raw responses; these cannot be bound to
api-598..606 and do not prove account quota. The route issue remains latency /
non-stream client behavior, not established quota exhaustion.

A one-body stream probe `api-607-3c6fa5c8186b677d` completed in 68.53 seconds,
reported 10,961 tokens (7,958 reasoning), actual alias `gemini-3.8-flash-n`, and
`finish_reason=stop`. This 9router build closed cleanly without `[DONE]`. The
first local transport parser wrongly required `[DONE]`, so the client result
remains a failed immutable receipt; exact SSE bytes are retained. A separate
recovery revision reconstructed only the exact outer JSON fence after binding
request/prompt/body/source hashes, model, clean EOF, stop, IDs and exact quote.
Codex root review passes source-relative support for this one unit only; no
whole-article, current-law or TRAIN claim. Recovery evidence is also indexed
beside the failed result so a new recovery-aware client may clear only the
consecutive-provider-failure counter after replaying all hashes and SSE content.
Pinned `question_pool_semantic_review.py` was restored to exact SHA256
`c9fadb64ca05ea085ba6b23002d5641fad6d4d24921775f277bc498aec9ee0c6`; its
historical artifacts remain valid.

Transport v2 accepts a normal EOF without `[DONE]` only when a verified model
and `finish_reason=stop` exist; timeouts/partial streams remain failures. New
recovery-aware adapter is passed through the current `.env` route factory. The
old attempted v7 preflight is preserved and marked stale before any provider
call; no reservation was made by it. Fresh v8 preflight covers 527 bodies / 581
units in 88 six-body batches, cumulative 608+88=696/700 requests and
12,603,079/15,000,000 reserved tokens, leaving 4 retry slots. Gate is feasible;
not a training gate.

Focused regression suite after restoring pinned bytes: 115 passed. Stream-only
suite: 11 passed. Actual recovery replay and v8 startup/preflight passed without
sending a provider call. Graphify code-only update completed: 21,798 nodes,
71,173 edges, 727 communities; 41 non-code docs skipped without an LLM key.
Progress artifact: `reports/question-pool-source-coverage-risk-closure-v1/
semantic-remaining-v8/root-progress-audit-v1.json`.

Next: execute v8 serially through `run.py --all`, verifying and checkpointing
each response. If a request times out, retain its reservation/raw bytes and use
at most one smaller retry in a new immutable child revision. Do not change or
promote any Gold/heldout data; coverage stays Silver and TRAIN remains false.


## Checkpoint: recovery adapter and final bulk revision prepared (2026-10-31)

A scoped recovery-aware client adapter now uses the unchanged current
`tools.data.question_pool_worker_route.make_client` factory and binds only its
request method. The pinned legacy semantic-review module and route factory both
remain byte-identical to HEAD; recovery requires replayable request/result/SSE,
model, prompt, stop, normalized JSON and evidence hashes, and affects only the
three-consecutive-failure guard. Regression: 115 passed in 19.77s; old pinned
ledger tests pass again.

Two preparations (v7/v8) were preserved as stale because their implementation
hashes no longer matched after the route-preserving adapter refinement. Neither
sent a provider request nor spent a reservation. The immutable final preflight
is `reports/question-pool-source-coverage-risk-closure-v1/semantic-remaining-v9/`.
It includes 527 remaining bodies / 581 units, 88 batches of six, prior 608
requests + 88 = 696/700, 12,603,079/15,000,000 reserved tokens, and four retry
slots. Startup and no-attempt verifier pass; the expected 527/581 are currently
blocked/unreviewed, not semantic PASS. Graphify code-only update after final
code: 21,817 nodes, 71,242 edges, 761 communities; 41 docs skipped without an
LLM key.

The older controller still reports 483/661 dispositions verified (~73.1%),
178 pending, `train_ready=false`. Negative minimum is 138/138. Bounded coverage
is 29 supported, 2 excluded nonnormative, 1 unsupported and 581 unreviewed of
613; it is not a whole-corpus denominator and is not train-ready.

Progress artifact: `reports/question-pool-source-coverage-risk-closure-v1/
semantic-remaining-v9/root-progress-audit-v1.json`.
Next: commit only these scoped files, then run v9 sequentially and record each
provider result before proceeding. If the route fails, retain raw/reservation,
use at most one smaller retry in a fresh child revision, and do not claim
coverage/train completion.


## Checkpoint: prompt serialization fixed before provider calls (2026-10-31)

V9 startup was fixed, but its per-batch prompt check caught a second issue
before sending: packet JSON object keys were serialized in stored alphabetical
order, while the prompt digest was calculated before round-trip. No provider
request or reservation was created. V9 is preserved with
`preflight-failure.json`. V10 canonicalizes JSON key order on both prepare and
send. Offline preflight recomputation passed all 88/88 prompt and packet hashes;
startup remains 608 prior requests + 88 = 696/700 and 12,603,079/15,000,000
reserved tokens, leaving four retries. No request has been sent for v10 yet.

Current aggregate remains controller 483/661 (~73.1%) with 178 pending;
negative minimum 138/138; bounded coverage 29 supported, 2 excluded, 1
unsupported and 581 unreviewed of 613. This is not whole-corpus coverage and
not train-ready. Progress evidence is at
`reports/question-pool-source-coverage-risk-closure-v1/semantic-remaining-v10/
root-progress-audit-v1.json`.

Next action: commit the v10 hash-pinned execution package, then run it serially.
Each Gemini response must have exact model alias, complete stop/EOF, strict JSON,
all IDs and exact source quote checks before the next batch. No training or
Gold/heldout promotion.


## Checkpoint: local Codex source review replaces provider route (2026-10-31)

User selected continuing with Codex instead of 9router. No new provider request
was sent. The prior two Gemini silent/incomplete attempts remain immutable and
are latency failures, not quota-exhaustion evidence. The bounded 9router
campaign is not resumed under this decision.

Created a separate derived review at
`reports/question-pool-source-coverage-risk-closure-v1/semantic-remaining-v11-codex/`.
Codex manually reviewed v10 batches 0-2 against the pinned clean source
`C:/PROJECT/GP-corpus-clean-v2/data/laws/workspace_v2/documents/normative/LAW-DUONGBO-2024.md`
and source-bound chunk records. It verified 17 atomic facts across 18 bodies:
17 supported, 17 body dispositions `complete_local`, and one Article 83
introductory locator excluded as a standalone fact. Cross-references in Article
54 were resolved to exact source chunks in the same article; the Article 83
heading/intro was used only as a dependency for its first duty. The review is
Codex-authored, not Gemini-authored.

The generated artifact and progress hashes verify against the v11 manifest.
Bounded coverage is now 46 supported, 2 excluded nonnormative, 1 unsupported,
and 564 unreviewed of 613 (49/613 reviewed, 7.99%). Body status: 42 complete
local, 3 excluded, 1 unresolved, 509 unreviewed of 555. No whole-corpus
denominator is established; `train_ready`, TRAIN admission, and dataset
promotion remain false. This checkpoint closes only the three manually
reviewed batches.

Next: continue Codex source review in small packet groups, with exact source
quotes, resolved same-document dependencies, and explicit locator/non-normative
exclusions. Do not use 9router, do not change source or Gold/heldout records,
and do not promote any review to TRAIN. Reconcile the full coverage ledger and
the separate 178 pending question dispositions only after all bounded source
packets have an auditable verdict; then complete protected split, independent
validation/test, and the train-readiness gate.


## Checkpoint: Codex-only source coverage batches 0-6 (2026-11-01)

Per the user's instruction, no 9router request was made in this checkpoint.
Gemini api-608/api-609 remain incomplete latency attempts and do not establish
quota exhaustion. The cumulative historical reservation ledger was counted as
610 request receipts / 11,092,017 reserved tokens; this checkpoint added zero.

Codex manually reviewed batches 0-6 from the immutable v10 packet set against
the exact source files and source-bound chunks in `GP-corpus-clean-v2`. The
reviewer is recorded as Codex, not Gemini. Result: 40 source-supported atomic
facts over 42 bodies; one introductory locator was excluded as a standalone
fact; one residual cross-law inspection duty is retained as an unresolved
dependency, not promoted to a fact. Same-article dependencies and heading
context were cited explicitly. Source files used: `LAW-DUONGBO-2024.md`,
`LAW-TTATGTDB-2024-P1.md`, and `LAW-TTATGTDB-2024-P2.md`.

The independent receipt/hash and exact-ID verifier passed. Current bounded
coverage is 69 supported, 2 excluded nonnormative, 1 unsupported, and 541
unreviewed of 613. Thus 72/613 (11.75%) have a disposition; 69/613 (11.26%)
are supported. Body status is 65 complete-local, 3 excluded, 1 unresolved, 1
excluded dependency, and 485 unreviewed of 555. The whole-corpus denominator
remains unverified; controller is still 483/661 with 178 pending. No TRAIN
admission or promotion is allowed.

Artifacts and hashes are in
`reports/question-pool-source-coverage-risk-closure-v1/semantic-remaining-v12-codex/`.
Graphify AST refresh completed at 22,275 nodes / 71,541 edges / 696 communities;
semantic document extraction was not run and no provider key was used.

Next locked action: continue Codex-only source review for batches 7-87 using a
new immutable child revision, preserving exact source quotes, reference
dependencies, and explicit body dispositions. After coverage review, reconcile
the 178 controller dispositions and complete the protected split, independent
validation/test, and train-readiness checks. Do not run 9router or promote any
Silver/source-relative verdict into TRAIN.


## Checkpoint: Codex-only source coverage batches 0-8 (2026-11-01)

Continued with Codex only; no 9router/provider calls. Manually inspected v10
source packets 7-8 against the pinned traffic-law source text. The added scope
contains 13 atomic facts across 12 source bodies: driver-license training
requirements and all listed upgrade paths, including the full trailer-class
list, plus the minimum education condition for upgrades to D1/D2/D. The fact
wording preserves the actors, classes, and conditions in the source. No current
legal-force or effective-date conclusion is implied.

The cumulative v13 derivative covers batches 0-8: 53 supported facts over 54
bodies. Two bodies remain explicit non-fact dispositions (one locator and one
cross-law dependency); the remaining 52 are complete-local. Independent
verification passed for exact batch/unit/body IDs, packet and source hashes,
fact hashes, source quote presence, dependency quotes, and aggregate progress.
Current bounded tally: 82 supported, 2 excluded nonnormative, 1 unsupported,
and 528 unreviewed of 613; 85/613 (13.87%) have a disposition. Body tally: 77
complete-local, 3 excluded, 1 unresolved, 1 excluded dependency, and 473
unreviewed of 555. Whole-corpus denominator is unverified. No TRAIN admission
or dataset promotion.

Artifacts: `reports/question-pool-source-coverage-risk-closure-v1/semantic-remaining-v13-codex/`.
Run `py -3 reports/question-pool-source-coverage-risk-closure-v1/semantic-remaining-v13-codex/verify_v13.py`;
the hash/ID/source/progress gate passed. This manual review used zero provider
calls.

Next locked action: continue Codex-only source review starting at v10 batch 9,
in a new hash-pinned child revision. Preserve exact evidence and keep every
source-relative result outside TRAIN. Only after all 613 bounded units are
reviewed may the workflow reconcile the separate 178 pending controller
dispositions, establish whole-corpus coverage, validate protected splits, and
evaluate train-readiness. Do not call 9router or treat this checkpoint as
training approval.


## Checkpoint: Codex-only source coverage batches 0-12 (2026-11-01)

Continued at batches 11-12 with Codex only. Reviewed 14 additional atomic facts
across 12 bodies in LAW-TTATGTDB Articles 8 and 80. The facts cover the
remaining listed international-cooperation activity and Ministry of Public
Security duties, accident-scene duties and exceptions, bystander duties,
emergency transport of injured people, and preservation of evidence/deceased
persons. Checked actors, exceptions, conditions, and the article-80 clause
references against the pinned source text; all 14 are source-supported.

The v15 independent hash/ID/source/progress gate passed. Cumulative bounded
tally: 111 supported, 2 unsupported, 2 excluded nonnormative, and 498
unreviewed of 613; 115/613 (18.76%) have a disposition. Body tally: 100
complete-local, 1 gap, 3 excluded, 1 unresolved, 1 excluded dependency, and
449 unreviewed of 555. Whole-corpus denominator remains unverified. The
batch-9 unsupported fact remains quarantined; nothing was admitted to TRAIN or
promoted.

Artifacts: `reports/question-pool-source-coverage-risk-closure-v1/semantic-remaining-v15-codex/`.
Run `py -3 reports/question-pool-source-coverage-risk-closure-v1/semantic-remaining-v15-codex/verify_v15.py`;
gate passed with zero provider calls.


## Checkpoint: Codex-only source coverage batches 0-20 (2026-11-01)

Continued without provider calls. The first pass of batches 17-18 was preserved
as immutable v18. A follow-up scope audit found that the ND-151 Article 11
clause 9(a) fact attached the database-wide general requirements to the
violator-info subitem; v19 supersedes that verdict as `unsupported` and marks
its body `gap`. This is a source-scope correction, not an OCR error. The
earlier v18 tally is historical and must not be used as the current tally.

Reviewed batches 19-20: 12 facts across 12 bodies, covering sanction metadata,
license-point deductions, journey/driver data, driving-time management, and
accident statistics/vehicle details. These 12 facts match the source wording.
The same scope audit also marked the batch-18 vehicle-violation fact
(`5e83adc94567f33a4214001daa1e259765923fbf`) unsupported because it narrows a
database-wide requirement to one subitem. It and the earlier two unsupported
facts remain outside promotion; their bodies are gaps. No fact text or source
edition was edited.

The v19 hash/ID/source/dependency/progress verifier passed. Current bounded
tally: 156 supported, 4 unsupported, 2 excluded nonnormative, and 451
unreviewed of 613; 162/613 (26.43%) have a disposition. Body tally: 144
complete-local, 4 gaps, 3 excluded, 1 unresolved, 2 excluded dependencies, and
401 unreviewed of 555. Whole-corpus denominator remains unverified; no TRAIN
admission or promotion.

Artifacts: immutable revisions v18 and v19 under
`reports/question-pool-source-coverage-risk-closure-v1/semantic-remaining-v18-codex/`
and `.../semantic-remaining-v19-codex/`. The latest verifier is
`py -3 reports/question-pool-source-coverage-risk-closure-v1/semantic-remaining-v19-codex/verify_v19.py`;
it passed with zero provider calls.

Next locked action: continue source review at v10 batch 21 in a new
hash-pinned revision. Keep the four unsupported facts and four gaps quarantined
until a separate fact revision and rejudge resolves them; do not call 9router.

Next locked action: continue Codex-only review at v10 batch 13 in a new
hash-pinned revision. Retain the unsupported fact/body gap from batch 9 pending
a new fact revision and rejudge; do not edit old revisions or call 9router.


## Checkpoint: Codex-only source coverage batches 0-16 (2026-11-01)

Reviewed v10 batches 15-16 against pinned source text: 10 atomic facts across
10 fact-bearing bodies, all source-supported. Also dispositioned two packet
bodies with no atomic fact. The Article 83 catch-all “other activities” has no
fact unit in this bounded packet, so it is explicitly `gap`, not silently
counted complete. ND-151 Article 11 clause 1 point b is only a cross-reference
to clause 2 point a; it is recorded as `excluded_dependency` with the exact
target chunk and quote, not counted as a standalone fact. The resolver was
extended to locate repo-relative pinned source text for this packet family.

The v17 independent verifier passed hashes, exact IDs, direct and dependency
quote presence, and aggregate counts. Bounded tally: 134 supported, 2
unsupported, 2 excluded nonnormative, and 475 unreviewed of 613; 138/613
(22.51%) have a disposition. Body tally: 122 complete-local, 2 gaps, 3
excluded, 1 unresolved, 2 excluded dependencies, and 425 unreviewed of 555.
Whole-corpus denominator remains unverified. No TRAIN admission or promotion.
The batch-9 unsupported fact remains quarantined.

Artifacts: `reports/question-pool-source-coverage-risk-closure-v1/semantic-remaining-v17-codex/`.
Run `py -3 reports/question-pool-source-coverage-risk-closure-v1/semantic-remaining-v17-codex/verify_v17.py`;
gate passed with zero provider calls.

Next locked action: continue Codex-only review at v10 batch 17 in a new
hash-pinned revision. Resolve explicit gaps as separate fact revisions or
documented exclusions; preserve dependency links and never promote the source
review directly into TRAIN.


## Checkpoint: Codex-only source coverage batches 0-14 (2026-11-01)

Reviewed v10 batches 13-14 against the pinned source. These contain 13 atomic
facts across 12 bodies in LAW-TTATGTDB Article 83: investigation/settlement
principles and the procedures for cases without an identified crime indication.
Checked the criminal-indicator branch, accident-scene examinations, custody,
statements, checks, searches, expert review, and scene reconstruction. All 13
facts match the source wording and conditions. No legal-currentness claim was
made.

The v16 independent verifier passed hashes, exact IDs, quote/dependency
presence, and cumulative counts. Bounded tally: 124 supported, 2 unsupported,
2 excluded nonnormative, and 485 unreviewed of 613; 128/613 (20.88%) have a
disposition. Body tally: 112 complete-local, 1 gap, 3 excluded, 1 unresolved,
1 excluded dependency, and 437 unreviewed of 555. The earlier unsupported
batch-9 fact remains quarantined. Whole-corpus denominator unverified; no TRAIN
admission or promotion.

Artifacts: `reports/question-pool-source-coverage-risk-closure-v1/semantic-remaining-v16-codex/`.
Run `py -3 reports/question-pool-source-coverage-risk-closure-v1/semantic-remaining-v16-codex/verify_v16.py`;
gate passed with zero provider calls.

Next locked action: continue at v10 batch 15 in a new hash-pinned revision;
preserve the batch-9 gap and do not call 9router.


## Checkpoint: Codex-only source coverage batches 0-10 (2026-11-01)

Continued without 9router. Manually checked v10 batches 9-10 against the
source: 16 atomic facts across 12 bodies. Fifteen facts match the pinned text.
One fact (`d9a271385a81d893ab285c605ac9951cc5026f44`) was marked `unsupported`
as phrased: it attaches “theo quy định của pháp luật” to the beneficiary's
entitlement, while the source attaches that qualifier to the unit's duty to
resolve compensation. Its body is `gap` until a fact-revision is authored and
rejudged. This is a wording/scope disposition, not an OCR finding or legal
interpretation.

The independent v14 hash/ID/source/progress verifier passed. Cumulative bounded
tally: 97 supported, 2 unsupported, 2 excluded nonnormative, and 512
unreviewed of 613; 101/613 (16.48%) have a disposition. Body tally: 88
complete-local, 1 gap, 3 excluded, 1 unresolved, 1 excluded dependency, and
461 unreviewed of 555. Whole-corpus denominator is still unverified. No TRAIN
admission or dataset promotion.

Artifacts: `reports/question-pool-source-coverage-risk-closure-v1/semantic-remaining-v14-codex/`.
Run `py -3 reports/question-pool-source-coverage-risk-closure-v1/semantic-remaining-v14-codex/verify_v14.py`;
gate passed with zero provider calls.

Next locked action: continue Codex-only source review at v10 batch 11 in a new
hash-pinned revision. Keep unsupported facts and their bodies out of any
promotion; resolve the noted wording issue by a distinct fact revision with
fresh review, not by editing this historical artifact. Do not run 9router.

## Checkpoint: Codex-only source coverage batches 0-22 (2026-11-01)

V20 corrects the evidence representation exposed by audit: a packet body can
join source fragments while omitting intervening clauses. Such text must not be
stored as one continuous quotation. The new revision stores each exact source
fragment separately and verifies every fragment against the pinned source. V19
and earlier artifacts remain immutable.

Manually reviewed v10 batches 21-22: 13 atomic facts across 12 bodies, all
source-supported at the wording/scope level. Resolved Article 26 vehicle-class
references to exact Law 35/2024 Article 34(2) chunks; linked Article 13 and
Article 11 dependencies to source passages. The ND-151 Article 10 source is a
pinned unapproved overlay draft, so this is source-relative review only and is
not a legal-currentness or TRAIN decision.

V20 verifier passed hashes, packet/fact/body IDs, exact source-fragment matches,
dependencies, and progress. Cumulative bounded tally: 169 supported, 4
unsupported, 2 excluded non-normative, and 438 unreviewed of 613. Disposition
coverage is 175/613 (28.55%). Body tally: 156 complete-local, 4 gaps, 3
excluded, 1 unresolved, 2 excluded dependencies, and 389 unreviewed of 555.
Whole-corpus denominator remains unverified. No TRAIN admission or promotion;
provider calls: 0.

Artifacts: `reports/question-pool-source-coverage-risk-closure-v1/semantic-remaining-v20-codex/`.
Run `py -3 reports/question-pool-source-coverage-risk-closure-v1/semantic-remaining-v20-codex/verify_v20.py`;
gate `PASS_HASH_IDS_FRAGMENT_SOURCE_QUOTES_PROGRESS_DEPENDENCIES`.

Next locked action: continue at v10 batch 23 in a new hash-pinned revision.
Keep the four unsupported facts and four body gaps quarantined; do not call
9router or promote source-review decisions into TRAIN.

## Checkpoint: Codex-only source coverage batches 0-24 (2026-11-01)

Reviewed v10 batches 23-24: 11 atomic facts across 12 bodies. The six facts
from ND-151 and five from ND-156 are supported by the specific cited clauses.
An article-title-only ND-156 body is explicitly excluded as a locator. Kept
source-relative scope; no effective-law certification and no TRAIN admission.

Visual comparison against hash-pinned source PDFs resolved the OCR spellings
in two ND-151 facts: page 23 reads "tấm phản quang" (the overlay says "tắm phản quang"),
and page 33 reads "Kể từ" (the overlay says "Kế từ"). The four ND-156 facts
covering scope, contract, fees, and auction planning were checked on source PDF
pages 1, 4, and 5. Only those selected propositions are page-verified; the
unapproved OCR overlay and the rest of that document remain outside TRAIN.
Article 26 vehicle-type references point to exact Law 35/2024 Article 34(2)
points d and đ; the 8% calculation points to ND-156 Article 6 clauses 1 and 2.

Audit correction: v20's summary field counted all 143 rows as supported although
three row verdicts are unsupported. The immutable v20 data remains unchanged;
v21 derives unit totals from row verdicts and verifies them explicitly. This
was a reporting-count bug, not a source-text or label change.

The v21 verifier passed hashes, 154 fact IDs, 150 body IDs, exact direct-text
fragments, dependency evidence, PDF hashes/page references, and progress.
Cumulative bounded tally: 180 supported, 4 unsupported, 2 excluded
non-normative, 427 unreviewed of 613; 186/613 (30.34%) have a disposition.
Body tally: 167 complete-local, 4 gaps, 4 excluded, 1 unresolved, 2 excluded
dependencies, and 377 unreviewed of 555. Whole-corpus denominator remains
unverified; provider calls: 0.

Artifacts: `reports/question-pool-source-coverage-risk-closure-v1/semantic-remaining-v21-codex/`.
Run `py -3 reports/question-pool-source-coverage-risk-closure-v1/semantic-remaining-v21-codex/verify_v21.py`;
gate `PASS_HASH_IDS_FRAGMENT_QUOTES_PDF_HASH_DEPENDENCIES_PROGRESS`.

Next locked action: review v10 batch 25 onward in a new hash-pinned revision.
Preserve all unsupported facts and body gaps; no source-coverage verdict grants
TRAIN admission. Do not call 9router.



## Checkpoint: Codex-only source coverage batches 0-26 (2026-11-01)

Reviewed v10 batches 25-26: 13 atomic facts across 12 bodies covering auction
plan contents, public notices, registration, and account instructions. Checked
all cited propositions against the pinned ND-156 source PDF pages 5-6; the OCR
overlay's wording and the facts match in these excerpts. This is limited to
those pages and source propositions; no current-law conclusion or TRAIN
admission follows.

The v22 verifier passed 167 fact IDs, 162 body IDs, direct source fragments,
PDF hashes/page references, and dependencies. Cumulative bounded tally: 193
supported, 4 unsupported, 2 excluded non-normative, 414 unreviewed of 613;
199/613 (32.46%) have a disposition. Body tally: 179 complete-local, 4 gaps,
4 excluded, 1 unresolved, 2 excluded dependencies, and 365 unreviewed of 555.
Whole-corpus denominator remains unverified; no provider calls and no TRAIN
admission.

Artifacts: `reports/question-pool-source-coverage-risk-closure-v1/semantic-remaining-v22-codex/`.
Run `py -3 reports/question-pool-source-coverage-risk-closure-v1/semantic-remaining-v22-codex/verify_v22.py`;
gate `PASS_HASH_IDS_FRAGMENT_QUOTES_PDF_HASH_DEPENDENCIES_PROGRESS`.

Next locked action: continue source-grounded Codex review at v10 batch 27 in a
new hash-pinned revision. Preserve the existing unsupported/gap dispositions;
no source review automatically admits a fact to TRAIN. Do not call 9router.

## Checkpoint: Codex-only source coverage batches 0-28 (2026-11-01)

Reviewed v10 batches 27-28: 12 atomic facts across 12 bodies in ND-156-2024,
Articles 14-15. The source PDF pages 6-7 were visually checked for these
propositions. Cross-reference evidence for the auction fee/deposit and repeat
auction procedure was linked to the exact Article 7(1), Article 8(1), and
Article 9(2) chunks.

One fact (`f39e982d5d36e4d3e274a57f5d3f5c7a4aceeb37`) adds a simultaneity claim
between identifying the sole registrant as winner and sending the notice. The
source only states that the person is identified as winner and receives the
notice/record before the auction time; it does not say those actions occur at
the same time. Marked the fact unsupported and its body as a gap. This is a
fact-wording disposition, not an OCR or legal-currentness conclusion.

The v23 verifier passed hashes, packet/fact/body IDs, exact direct-source
fragments, PDF hashes and page references, dependency evidence, and cumulative
progress. Current revision: 179 facts (175 supported, 4 unsupported) across
174 bodies (165 complete-local, 5 gaps, 2 excluded locators, 2 excluded
dependencies). Cumulative bounded tally: 204 supported, 5 unsupported, and 402
unreviewed of 613; 211/613 (34.42%) have a disposition. Body tally: 190
complete-local, 5 gaps, 4 excluded, 1 unresolved, 2 excluded dependencies, and
353 unreviewed of 555. Whole-corpus denominator remains unverified. No provider
calls, TRAIN admission, or dataset promotion.

Artifacts: `reports/question-pool-source-coverage-risk-closure-v1/semantic-remaining-v23-codex/`.
Run `py -3 reports/question-pool-source-coverage-risk-closure-v1/semantic-remaining-v23-codex/verify_v23.py`;
gate `PASS_HASH_IDS_FRAGMENT_QUOTES_PDF_HASH_DEPENDENCIES_PROGRESS`.

Next locked action: continue source-grounded review at v10 batch 29 in a new
hash-pinned revision. Preserve unsupported facts and body gaps; do not promote
source-review decisions into TRAIN.

## Checkpoint: Codex-only source coverage batches 0-30 (2026-11-01)

Reviewed v10 batches 29-30: 13 facts across 12 bodies in ND-156-2024,
Articles 2 and 15-19. Checked the relevant signed-PDF pages visually: page 2
for the Article 2 scope item, page 7 for Article 15 and Article 16(1), and page
8 for Article 16(2) and Articles 17-19. The listed prohibited auction conduct,
result publication, transfer/approval deadlines, required notice contents,
payment period, and excluded registration fee match the source as phrased.
The existing Article 14 simultaneity fact remains unsupported and its body
remains a gap; this checkpoint does not rewrite that earlier disposition.

The v24 verifier passed source/input/output hashes, packet/fact/body IDs, exact
source fragments, PDF hashes and pages, dependency evidence, and aggregate
counts. Current revision: 192 facts (188 supported, 4 unsupported) across 186
bodies (177 complete-local, 5 gaps, 2 excluded locators, 2 excluded
dependencies). Cumulative bounded tally: 217 supported, 5 unsupported, and 389
unreviewed of 613; 224/613 (36.54%) have a disposition. Body tally: 202
complete-local, 5 gaps, 4 excluded, 1 unresolved, 2 excluded dependencies,
and 341 unreviewed of 555. The whole-corpus denominator remains unverified.
No provider calls, TRAIN admission, or dataset promotion.

Artifacts: `reports/question-pool-source-coverage-risk-closure-v1/semantic-remaining-v24-codex/`.
Run `py -3 reports/question-pool-source-coverage-risk-closure-v1/semantic-remaining-v24-codex/verify_v24.py`;
gate `PASS_HASH_IDS_FRAGMENT_QUOTES_PDF_HASH_DEPENDENCIES_PROGRESS`.

Next locked action: continue source-grounded review at v10 batch 31 in a new
hash-pinned revision. Preserve unsupported facts and body gaps; do not promote
source-review decisions into TRAIN.

## Checkpoint: Codex-only source coverage batches 0-32 (2026-11-01)

Reviewed v10 batches 31-32: 13 facts across 12 bodies in ND-156-2024,
Articles 2 and 20-21. Visually checked the signed PDF pages 2, 8, and 9.
Article 2's four-item scope list supports the individually extracted entries;
the review does not treat any one entry as an exhaustive list. Article 20's
electronic invoice/confirmation decision and the checked Article 21 cancellation
conditions match their cited source text. The 12-month auction exclusion fact
is linked to the exact Law 36/2024 Article 38(2)(a) chunk.

The batch also exposed a fact-to-body mapping error: unit
`7ce98ab9aeeb1f634b664783e2199e901db964b8` is attached to Article 21(1)(e),
which concerns failure to register under Law 36/2024 Article 38(2)(b), but the
fact describes disqualification under Article 15(3), matching Article 21(1)(g).
It is unsupported for the attached body, which remains a gap. The separate
Article 21(1)(g) unit is reviewed against its own source body. This disposition
does not claim the repeated proposition is false in the law.

The v25 verifier passed hashes, packet/fact/body IDs, exact source fragments,
PDF hashes/pages, the cross-reference dependency, and cumulative counts.
Current revision: 205 facts (200 supported, 5 unsupported) across 198 bodies
(188 complete-local, 6 gaps, 2 excluded locators, 2 excluded dependencies).
Cumulative bounded tally: 229 supported, 6 unsupported, and 376 unreviewed of
613; 237/613 (38.66%) have a disposition. Body tally: 213 complete-local, 6
gaps, 4 excluded, 1 unresolved, 2 excluded dependencies, and 329 unreviewed of
555. Whole-corpus denominator remains unverified. No provider calls, TRAIN
admission, or dataset promotion.

Artifacts: `reports/question-pool-source-coverage-risk-closure-v1/semantic-remaining-v25-codex/`.
Run `py -3 reports/question-pool-source-coverage-risk-closure-v1/semantic-remaining-v25-codex/verify_v25.py`;
gate `PASS_HASH_IDS_FRAGMENT_QUOTES_PDF_HASH_DEPENDENCIES_PROGRESS`.

Next locked action: continue source-grounded review at v10 batch 33 in a new
hash-pinned revision. Preserve unsupported facts and body gaps; do not promote
source-review decisions into TRAIN.

## Checkpoint: Codex-only source coverage batches 0-34 (2026-11-01)

Reviewed v10 batches 33-34: 14 facts across 12 bodies in ND-156-2024,
Articles 21-24. Visually checked the signed PDF pages 9-11. The cancellation
effects, issuance exception, force-majeure extension procedure, dedicated
collection account, permitted operating expenses, and tax reporting facts
match their source passages. Cross-references for the plate-issuance exception
and the six-month extension limit point to exact Law 36/2024 Article 38(1)(c)
and Article 38(2)(b) chunks.

Article 22(2) has no atomic fact in this packet and only says registration
procedure follows vehicle-registration law. Because this packet contains no
resolved target chunks describing those procedures, the body is recorded as a
coverage gap with its page-10 source PDF evidence; it is not counted complete
or converted into an unsupported invented procedure.

The v26 verifier passed hashes, packet/fact/body IDs, exact source fragments,
PDF hashes/pages, dependency evidence, and cumulative counts. Current revision:
219 facts (214 supported, 5 unsupported) across 210 bodies (199 complete-local,
7 gaps, 2 excluded locators, 2 excluded dependencies). Cumulative bounded
tally: 243 supported, 6 unsupported, and 362 unreviewed of 613; 251/613
(40.95%) have a disposition. Body tally: 224 complete-local, 7 gaps, 4
excluded, 1 unresolved, 2 excluded dependencies, and 317 unreviewed of 555.
Whole-corpus denominator remains unverified. No provider calls, TRAIN
admission, or dataset promotion.

Artifacts: `reports/question-pool-source-coverage-risk-closure-v1/semantic-remaining-v26-codex/`.
Run `py -3 reports/question-pool-source-coverage-risk-closure-v1/semantic-remaining-v26-codex/verify_v26.py`;
gate `PASS_HASH_IDS_FRAGMENT_QUOTES_PDF_HASH_DEPENDENCIES_PROGRESS`.

Next locked action: continue source-grounded review at v10 batch 35 in a new
hash-pinned revision. Preserve unsupported facts and body gaps; do not promote
source-review decisions into TRAIN.

## Checkpoint: Codex-only source coverage batches 0-36 (2026-11-01)

Reviewed v10 batches 35-36: 12 facts across 12 bodies in ND-156-2024,
Articles 24-27. Visually checked signed-PDF printed pages 11-12. The monthly
remittance of account interest, the three deposit/payment refund cases and
their deadlines, deposit-forfeiture cases and exception, refund of auction
price in cancellation cases, eligible refund applicants and the three refund
processing branches, and the source-stated effective-date/transition clauses
match the scanned source. These date/transition statements are source-relative
and do not independently establish present legal validity.

The V27 verifier passed packet/body/fact hashes, direct source fragments,
12 PDF-page evidence anchors against the pinned ND-156 PDF hash, prior
dependency checks, and cumulative counters. Current revision: 231 facts
(226 supported, 5 unsupported) across 222 bodies (211 complete-local, 7 gaps,
2 excluded locators, 2 excluded dependencies). Cumulative bounded tally: 255
supported, 6 unsupported, and 350 unreviewed of 613; 263/613 (42.90%) have a
disposition. Body tally: 236 complete-local, 7 gaps, 4 excluded, 1 unresolved,
2 excluded dependencies, and 305 unreviewed of 555. Whole-corpus denominator
remains unverified. No provider calls, TRAIN admission, or dataset promotion.

Artifacts: `reports/question-pool-source-coverage-risk-closure-v1/semantic-remaining-v27-codex/`.
Run `py -3 reports/question-pool-source-coverage-risk-closure-v1/semantic-remaining-v27-codex/verify_v27.py`;
gate `PASS_HASH_IDS_FRAGMENT_QUOTES_PDF_HASH_DEPENDENCIES_PROGRESS`.

Next locked action: continue source-grounded review at v10 batch 37 in a new
hash-pinned revision. Preserve unsupported facts and body gaps; do not promote
source-review decisions into TRAIN.

## V27 artifact correction and V28 checkpoint (2026-11-01)

Post-commit audit found that Windows PowerShell's text pipeline had replaced
Vietnamese characters with `?` in the 12 newly added PDF evidence quotes in
V27. Its verifier repeated those damaged phrases and therefore passed without
detecting the corruption. V27 remains immutable history, but its 12 PDF quote
fields must not be used as evidence. The underlying packet facts and visual PDF
inspection were not altered. V28 regenerates the cumulative artifact and uses
the complete exact packet body as each visually checked PDF quote; its verifier
requires exact quote/body equality and rejects replacement question marks.

Reviewed v10 batches 37-38: 12 facts across 12 bodies in ND-156-2024,
Articles 3-4 and 28-29. Visually checked signed-PDF printed pages 2, 12, and
13. Article 28's second transition fact carries the exact Law 36/2024
Article 38(1)(d) chunk as dependency evidence. Article 29's binding uses a
hash-pinned verified source span rather than a chunk ID; V28 now verifies the
source-file hash and exact character-span hash instead of rejecting or
misbinding it.

The V28 verifier passed packet/body/fact hashes, direct text evidence, all 24
repaired/new full-body PDF quote anchors, PDF hash/page pins, the Law 36
dependency, the verified Article 29 source span, and cumulative counters.
Current revision: 243 facts (238 supported, 5 unsupported) across 234 bodies
(223 complete-local, 7 gaps, 2 excluded locators, 2 excluded dependencies).
Cumulative bounded tally: 267 supported, 6 unsupported, and 338 unreviewed of
613; 275/613 (44.86%) have a disposition. Body tally: 248 complete-local, 7
gaps, 4 excluded, 1 unresolved, 2 excluded dependencies, and 293 unreviewed of
555. Whole-corpus denominator remains unverified. No provider calls, TRAIN
admission, or dataset promotion.

Artifacts: `reports/question-pool-source-coverage-risk-closure-v1/semantic-remaining-v28-codex/`.
Run `py -3 reports/question-pool-source-coverage-risk-closure-v1/semantic-remaining-v28-codex/verify_v28.py`;
gate `PASS_HASH_IDS_FRAGMENT_QUOTES_PDF_HASH_DEPENDENCIES_PROGRESS`.

Next locked action: continue source-grounded review at v10 batch 39 in a new
hash-pinned revision. Preserve unsupported facts and body gaps; do not promote
source-review decisions into TRAIN.

## V29 checkpoint: Codex-only source coverage batches 0-40 (2026-11-01)

Reviewed v10 batches 39-40: 15 facts across 12 bodies in ND-156-2024,
Articles 5-9. Visually checked signed-PDF printed pages 3-4 against the
hash-pinned source. Article 5(1)'s plate categories are supported by the exact
Law 36/2024 Article 36(2)(c)-(d) dependency chunks. Article 8(2) remains a
coverage gap because the bounded source packet contains no resolved target
chunks for the external Property Auction Law provisions. Article 9(3) is
dispositioned as an appendix locator, not an independent procedure fact.
All 15 fact units are source-supported; no claim is made that the bounded
scope establishes current legal validity.

The V29 verifier passed packet/body/fact hashes, exact direct-source fragments,
all 15 complete PDF quote/body matches, printed-page and PDF-hash pins, the two
Article 36 dependency chunks, retained Article 8(2) gap, Article 9(3) locator
disposition, and cumulative counters. Current revision: 258 facts (253
supported, 5 unsupported) across 246 bodies (233 complete-local, 8 gaps, 3
excluded locators, 2 excluded dependencies). Cumulative bounded tally: 282
supported, 6 unsupported, and 323 unreviewed of 613; 290/613 (47.31%) have a
disposition, including two non-normative exclusions. Body tally: 258
complete-local, 8 gaps, 5 excluded, 1 unresolved, 2 excluded dependencies,
and 281 unreviewed of 555. Whole-corpus denominator remains unverified. No
provider calls, TRAIN admission, or dataset promotion.

Artifacts: `reports/question-pool-source-coverage-risk-closure-v1/semantic-remaining-v29-codex/`.
Run `py -3 reports/question-pool-source-coverage-risk-closure-v1/semantic-remaining-v29-codex/verify_v29.py`;
gate `PASS_HASH_IDS_FRAGMENT_QUOTES_PDF_HASH_DEPENDENCIES_PROGRESS`.

Next locked action: continue source-grounded review at v10 batch 41 in a new
hash-pinned revision. Preserve unsupported facts and body gaps; do not promote
source-review decisions into TRAIN.

## V30 checkpoint: Codex-only source coverage batches 0-42 (2026-11-01)

Reviewed v10 batches 41-42: 12 facts across 12 bodies, covering ND-156-2024
Article 9(4)-(5) and ND-158-2024 Article 29. Visually inspected the signed
ND-156 PDF printed page 3 and the ND-158 PDF printed pages 40-41. The ND-158
Markdown is an unapproved OCR overlay; these reviewed passages were checked
against the pinned PDF itself. The Article 29 heading-only body is explicitly
excluded as a locator, while its substantive clauses remain separate fact
units. The source-relative facts do not establish current legal validity.

The V30 verifier passed packet/body/fact hashes, exact direct-source fragments,
all 12 complete PDF quote/body matches, both source PDF hashes and page pins,
the Article 29 locator disposition, and cumulative counters. Current revision:
270 facts (265 supported, 5 unsupported) across 258 bodies (244 complete-local,
8 gaps, 4 excluded locators, 2 excluded dependencies). Cumulative bounded
tally: 294 supported, 6 unsupported, and 311 unreviewed of 613; 302/613
(49.27%) have a disposition, including two non-normative exclusions. Body
tally: 269 complete-local, 8 gaps, 6 excluded, 1 unresolved, 2 excluded
dependencies, and 269 unreviewed of 555. Whole-corpus denominator remains
unverified. No provider calls, TRAIN admission, or dataset promotion.

Artifacts: `reports/question-pool-source-coverage-risk-closure-v1/semantic-remaining-v30-codex/`.
Run `py -3 reports/question-pool-source-coverage-risk-closure-v1/semantic-remaining-v30-codex/verify_v30.py`;
gate `PASS_HASH_IDS_FRAGMENT_QUOTES_PDF_HASH_DEPENDENCIES_PROGRESS`.

Next locked action: continue source-grounded review at v10 batch 43 in a new
hash-pinned revision. Preserve unsupported facts and body gaps; do not promote
source-review decisions into TRAIN.

## V31 checkpoint: Codex-only source coverage batches 0-44 (2026-11-01)

Reviewed v10 batches 43-44: 11 facts across 12 bodies in ND-158-2024,
Articles 29, 44, and 56. Visually inspected the signed PDF printed pages 41,
59, 73, and 74. The seven permit categories in Article 44 and the selected
Vietnam-Laos route-registration clauses match the pinned pages. Article 44's
introductory protocol/definition text has no atomic fact in the packet, so its
body remains a coverage gap rather than being counted as covered by the
category facts. No present-validity conclusion is inferred.

The V31 verifier passed packet/body/fact hashes, exact direct-source fragments,
all 11 full PDF quote/body matches, PDF/page pins, and the explicit Article 44
introductory gap disposition. Current revision: 281 facts (276 supported, 5
unsupported) across 270 bodies (255 complete-local, 9 gaps, 4 excluded
locators, 2 excluded dependencies). Cumulative bounded tally: 305 supported,
6 unsupported, and 300 unreviewed of 613; 313/613 (51.06%) have a disposition,
including two non-normative exclusions. Body tally: 280 complete-local, 9
gaps, 6 excluded, 1 unresolved, 2 excluded dependencies, and 257 unreviewed
of 555. Whole-corpus denominator remains unverified. No provider calls, TRAIN
admission, or dataset promotion.

Artifacts: `reports/question-pool-source-coverage-risk-closure-v1/semantic-remaining-v31-codex/`.
Run `py -3 reports/question-pool-source-coverage-risk-closure-v1/semantic-remaining-v31-codex/verify_v31.py`;
gate `PASS_HASH_IDS_FRAGMENT_QUOTES_PDF_HASH_DEPENDENCIES_PROGRESS`.

Next locked action: continue source-grounded review at v10 batch 45 in a new
hash-pinned revision. Preserve unsupported facts and body gaps; do not promote
source-review decisions into TRAIN.

## V32 checkpoint: Codex-only source coverage batches 0-46 (2026-11-01)

Reviewed v10 batches 45-46: 16 facts across 12 bodies in ND-158-2024,
Article 56. Visually inspected the pinned PDF printed pages 74-75. This slice
covers the vehicle registration and ownership documents, route plan, route
authority and filing channels, correction notices and deadlines, result
delivery, the 60-day inactivity rule, route endpoints, trip-order issuance,
and adding/replacing vehicles. The selected facts match the scanned source;
this is source-relative review only.

The V32 verifier passed packet/body/fact hashes, exact direct-source fragments,
all 16 full PDF quote/body matches, PDF/page pins, and cumulative counters.
Current revision: 297 facts (292 supported, 5 unsupported) across 282 bodies
(267 complete-local, 9 gaps, 4 excluded locators, 2 excluded dependencies).
Cumulative bounded tally: 321 supported, 6 unsupported, and 284 unreviewed of
613; 329/613 (53.67%) have a disposition, including two non-normative
exclusions. Body tally: 292 complete-local, 9 gaps, 6 excluded, 1 unresolved,
2 excluded dependencies, and 245 unreviewed of 555. Whole-corpus denominator
remains unverified. No provider calls, TRAIN admission, or dataset promotion.

Artifacts: `reports/question-pool-source-coverage-risk-closure-v1/semantic-remaining-v32-codex/`.
Run `py -3 reports/question-pool-source-coverage-risk-closure-v1/semantic-remaining-v32-codex/verify_v32.py`;
gate `PASS_HASH_IDS_FRAGMENT_QUOTES_PDF_HASH_DEPENDENCIES_PROGRESS`.

Next locked action: continue source-grounded review at v10 batch 47 in a new
hash-pinned revision. Preserve unsupported facts and body gaps; do not promote
source-review decisions into TRAIN.

## V33 checkpoint: Codex-only source coverage batches 0-48 (2026-11-01)

Reviewed v10 batches 47-48: 12 facts across 12 bodies in ND-158-2024,
Articles 56 and 76. Visually inspected pinned PDF printed pages 75, 91, and
92. Article 56 facts cover stopping a route, notice timing and public notice
of frequency changes. Article 76 facts preserve the source's transition
conditions and dates as written; they are not conclusions about current legal
validity.

The V33 verifier passed packet/body/fact hashes, exact direct-source fragments,
all 12 full PDF quote/body matches, PDF/page pins, and cumulative counters.
Current revision: 309 facts (304 supported, 5 unsupported) across 294 bodies
(279 complete-local, 9 gaps, 4 excluded locators, 2 excluded dependencies).
Cumulative bounded tally: 333 supported, 6 unsupported, and 272 unreviewed of
613; 341/613 (55.63%) have a disposition, including two non-normative
exclusions. Body tally: 304 complete-local, 9 gaps, 6 excluded, 1 unresolved,
2 excluded dependencies, and 233 unreviewed of 555. Whole-corpus denominator
remains unverified. No provider calls, TRAIN admission, or dataset promotion.

Artifacts: `reports/question-pool-source-coverage-risk-closure-v1/semantic-remaining-v33-codex/`.
Run `py -3 reports/question-pool-source-coverage-risk-closure-v1/semantic-remaining-v33-codex/verify_v33.py`;
gate `PASS_HASH_IDS_FRAGMENT_QUOTES_PDF_HASH_DEPENDENCIES_PROGRESS`.

Next locked action: continue source-grounded review at v10 batch 49 in a new
hash-pinned revision. Preserve unsupported facts and body gaps; do not promote
source-review decisions into TRAIN.


Current locked action: continue source-grounded review at v10 batch 53 in a new hash-pinned revision.


## V34 checkpoint: Codex-only source coverage batches 0-50 (2026-11-01)

Reviewed v10 batches 49-50: 16 source-relative facts across 12 bodies in
ND-158-2024 Article 76, ND-166-2024 Article 7, and ND-176-2024 Articles 1-4.
Visually checked the pinned PDFs: ND-158 printed page 92; ND-166 printed page
5; ND-176 printed pages 1-2. Exact body quotes are hash-pinned to the PDF
page evidence. Resolved two internal Article 2 cross-references for the ND-176
facts that depend on the excluded Ministry of Public Security category or the
local-agency category. ND-166 and ND-176 Markdown editions remain unapproved;
only the cited clauses/pages received visual checking. No current-validity
claim is made.

The V34 verifier passed packet/body/fact hashes, exact direct-source fragments,
all 16 full PDF quote/body matches, PDF hashes/pages, dependency targets and
cumulative counters. Current revision: 325 facts (320 supported, 5
unsupported) across 306 bodies (291 complete-local, 9 gaps, 4 excluded
locators, 2 excluded dependencies). Cumulative bounded tally: 349 supported,
6 unsupported, and 256 unreviewed of 613; 357/613 (58.24%) have a disposition,
including two non-normative exclusions. Body tally: 316 complete-local, 9 gaps,
6 excluded, 1 unresolved, 2 excluded dependencies, and 221 unreviewed of 555.
Whole-corpus denominator remains unverified. No provider calls, TRAIN
admission, or dataset promotion.

Artifacts: `reports/question-pool-source-coverage-risk-closure-v1/semantic-remaining-v34-codex/`.
Run `py -3 reports/question-pool-source-coverage-risk-closure-v1/semantic-remaining-v34-codex/verify_v34.py`;
gate `PASS_HASH_IDS_FRAGMENT_QUOTES_PDF_HASH_DEPENDENCIES_PROGRESS`.

Next locked action: continue source-grounded review at v10 batch 53 in a new
hash-pinned revision. Preserve unsupported facts and body gaps; do not promote
source-review decisions into TRAIN.


## V35 checkpoint: Codex-only source coverage batches 0-52 (2026-11-01)

Reviewed v10 batches 51-52: 12 source-relative facts across 12 bodies in
ND-176-2024 Articles 4-5. Visually checked the pinned PDF printed pages 2-4.
Article 4(3) crosses printed pages 2-3; its evidence stores both page numbers
rather than attributing the full paragraph to one page. Article 5 expenditure
items 1-10 are on page 3 and item 11 begins on page 4. The Markdown source
edition remains unapproved globally; only selected clauses/pages were checked.
No current-validity conclusion is made.

The V35 verifier passed packet/body/fact hashes, exact direct-source fragments,
all 12 full PDF quote/body matches, PDF hash/page pins including the two-page
span, and cumulative counters. Current revision: 337 facts (332 supported, 5
unsupported) across 318 bodies (303 complete-local, 9 gaps, 4 excluded
locators, 2 excluded dependencies). Cumulative bounded tally: 361 supported,
6 unsupported, and 244 unreviewed of 613; 369/613 (60.20%) have a disposition,
including two non-normative exclusions. Body tally: 328 complete-local, 9 gaps,
6 excluded, 1 unresolved, 2 excluded dependencies, and 209 unreviewed of 555.
Whole-corpus denominator remains unverified. No provider calls, TRAIN
admission, or dataset promotion.

Artifacts: `reports/question-pool-source-coverage-risk-closure-v1/semantic-remaining-v35-codex/`.
Run `py -3 reports/question-pool-source-coverage-risk-closure-v1/semantic-remaining-v35-codex/verify_v35.py`;
gate `PASS_HASH_IDS_FRAGMENT_QUOTES_PDF_HASH_DEPENDENCIES_PROGRESS`.

Next locked action: continue source-grounded review at v10 batch 53 in a new
hash-pinned revision. Preserve unsupported facts and body gaps; do not promote
source-review decisions into TRAIN.

## V36 checkpoint: Codex-only source coverage batches 0-54 (2026-11-01)

Reviewed v10 batches 53-54: 12 source-relative facts across 12 bodies in
ND-176-2024 Articles 5-6. Visually checked the pinned signed PDF, printed page
4, including Article 5 items 12-18 and the beginning of Article 6 items 1-5.
The repeated phrase in Article 5 item 13 is retained because it appears in the
source. The Markdown edition remains unapproved globally; only selected
clauses/pages were checked. No current-validity conclusion is made.

The V36 verifier passed packet/body/fact hashes, exact direct-source fragments,
all 12 full PDF quote/body matches, PDF hash/page pins, dependency targets and
cumulative counters. Current revision: 349 facts (344 supported, 5
unsupported) across 330 bodies (315 complete-local, 9 gaps, 4 excluded
locators, 2 excluded dependencies). Cumulative bounded tally: 373 supported,
6 unsupported, and 232 unreviewed of 613; 381/613 (62.15%) have a disposition,
including two non-normative exclusions. Body tally: 340 complete-local, 9 gaps,
6 excluded, 1 unresolved, 2 excluded dependencies, and 197 unreviewed of 555.
Whole-corpus denominator remains unverified. No provider calls, TRAIN
admission, or dataset promotion.

Artifacts: `reports/question-pool-source-coverage-risk-closure-v1/semantic-remaining-v36-codex/`.
Run `py -3 reports/question-pool-source-coverage-risk-closure-v1/semantic-remaining-v36-codex/verify_v36.py`;
gate `PASS_HASH_IDS_FRAGMENT_QUOTES_PDF_HASH_DEPENDENCIES_PROGRESS`.

Next locked action: continue source-grounded Codex review at v10 batch 55 in a
new hash-pinned revision. Preserve unsupported facts and body gaps; do not
promote source-review decisions into TRAIN.

## V37 checkpoint: Codex-only source coverage batches 0-56 (2026-11-01)

Reviewed v10 batches 55-56: 11 source-relative facts across 11 normative
bodies in ND-176-2024 Articles 6-7. Visually checked the pinned signed PDF,
printed pages 4-5. Article 6(7) crosses pages 4-5 and both are recorded. The
zero-unit Article 7 heading/intro is explicitly classified as an excluded
locator, with its page 5 PDF evidence retained; it is not counted as a fact or
covered body. The Markdown edition remains unapproved globally. No
current-validity conclusion is made.

The V37 verifier passed packet/body/fact hashes, exact direct-source fragments,
all 11 full PDF quote/body matches, PDF hash/page pins including the cross-page
span and locator, dependency targets and cumulative counters. Current revision:
360 facts (355 supported, 5 unsupported) across 342 bodies (326
complete-local, 9 gaps, 5 excluded locators, 2 excluded dependencies).
Cumulative bounded tally: 384 supported, 6 unsupported, and 221 unreviewed of
613; 392/613 (63.95%) have a disposition, including two non-normative
exclusions. Body tally: 351 complete-local, 9 gaps, 7 excluded, 1 unresolved,
2 excluded dependencies, and 185 unreviewed of 555. Whole-corpus denominator
remains unverified. No provider calls, TRAIN admission, or dataset promotion.

Artifacts: `reports/question-pool-source-coverage-risk-closure-v1/semantic-remaining-v37-codex/`.
Run `py -3 reports/question-pool-source-coverage-risk-closure-v1/semantic-remaining-v37-codex/verify_v37.py`;
gate `PASS_HASH_IDS_FRAGMENT_QUOTES_PDF_HASH_DEPENDENCIES_PROGRESS`.

Next locked action: continue source-grounded Codex review at v10 batch 57 in a
new hash-pinned revision. Preserve unsupported facts and body gaps; do not
promote source-review decisions into TRAIN.

## V38 checkpoint: Codex-only source coverage batches 0-58 (2026-11-01)

Reviewed v10 batches 57-58: 11 source-relative facts across 10 normative
bodies in ND-176-2024 Articles 7-9 and ND-184-2025-PART1 Article 27. Visually
checked the pinned signed PDFs: ND-176 printed pages 5-6 and ND-184 printed
page 45. ND-184 page 46 was inspected only to confirm that points b and c
continue beyond the selected point-a source body; those points were not
adjudicated by these batches. The ND-176 Article 7 clause 4 generic rate
reference remains a separately evidenced dependency because this packet does
not identify a specific target provision/rate. The ND-184 Article 27 heading
is an excluded locator, not a rule. Both Markdown editions remain unapproved
globally; no current-validity conclusion is made.

The V38 verifier passed packet/body/fact hashes, exact direct-source fragments,
all 11 full PDF quote/body matches, two signed-PDF hashes/page pins, dependency
and locator dispositions, and cumulative counters. Current revision: 371 facts
(366 supported, 5 unsupported) across 354 bodies (336 complete-local, 9 gaps,
6 excluded locators, 3 excluded dependencies). Cumulative bounded tally: 395
supported, 6 unsupported, and 210 unreviewed of 613; 403/613 (65.74%) have a
disposition, including two non-normative exclusions. Body tally: 361
complete-local, 9 gaps, 8 excluded, 1 unresolved, 3 excluded dependencies,
and 173 unreviewed of 555. Whole-corpus denominator remains unverified. No
provider calls, TRAIN admission, or dataset promotion.

Artifacts: `reports/question-pool-source-coverage-risk-closure-v1/semantic-remaining-v38-codex/`.
Run `py -3 reports/question-pool-source-coverage-risk-closure-v1/semantic-remaining-v38-codex/verify_v38.py`;
gate `PASS_HASH_IDS_FRAGMENT_QUOTES_PDF_HASH_DEPENDENCIES_PROGRESS`.

Next locked action: continue source-grounded Codex review at v10 batch 59 in a
new hash-pinned revision. Preserve unsupported facts, body gaps, and unresolved
dependencies; do not promote source-review decisions into TRAIN.

## V39 checkpoint: Codex-only source coverage batches 0-60 (2026-11-01)

Reviewed v10 batches 59-60: 16 source-relative facts across 11 normative bodies
in ND-184-2025 Articles 27-28 and ND-218-2026 Article 16. Visually checked the
pinned signed PDFs: ND-184 printed pages 46-47 and ND-218 printed pages 17-18.
The apparent ND-218 page-9 match was rejected because it is a different clause
with a repeated amendment prefix. ND-184 Article 27(4)(c) points to Nghị định
151 Article 12(1)(a),(đ); those definitions were visually checked on signed PDF
pages 12-13, but no canonical target chunks are present, so that body remains
an excluded dependency and is not counted as a fact. ND-184/ND-218 Markdown
editions remain globally unapproved; no current-validity conclusion is made.

The V39 verifier passed packet/body/fact hashes, exact direct-source fragments,
16 PDF page/phrase pins, signed-PDF hashes, dependency targets, and cumulative
counters. Current revision: 387 facts (382 supported, 5 unsupported) across
366 bodies (347 complete-local, 9 gaps, 6 excluded locators, 4 excluded
dependencies). Cumulative bounded tally: 411 supported, 6 unsupported, and 194
unreviewed of 613; 419/613 (68.35%) have a disposition, including two
non-normative exclusions. Body tally: 372 complete-local, 9 gaps, 8 excluded,
1 unresolved, 4 excluded dependencies, and 161 unreviewed of 555. Whole-corpus
denominator remains unverified. No provider calls, TRAIN admission, or dataset
promotion.

Artifacts: `reports/question-pool-source-coverage-risk-closure-v1/semantic-remaining-v39-codex/`.
Run `py -3 reports/question-pool-source-coverage-risk-closure-v1/semantic-remaining-v39-codex/verify_v39.py`;
gate `PASS_HASH_IDS_FRAGMENT_QUOTES_PDF_HASH_DEPENDENCIES_PROGRESS`.

Next locked action: continue source-grounded Codex review at v10 batch 61 in a
new hash-pinned revision. Preserve unsupported facts, body gaps, and unresolved
dependencies; do not promote source-review decisions into TRAIN.

## V40 checkpoint: Codex-only source coverage batches 61-62 (2026-11-01)

Reviewed batches 61-62 in a new immutable revision. The V40 verifier passed
packet/body/fact identity, source quotes, pinned PDF/page evidence, and cumulative
progress. The review added 13 supported facts; 2 previously supported V39 facts
were corrected to unsupported in the V40 overlay because they overclaimed the
source (a one-day refusal deadline and the actor responsible for the cited
provincial database rule). Those earlier bytes remain unchanged. The batch
review covers 12 bodies: 10 complete-local and 2 gaps. Cumulative bounded
progress is 424 supported, 10 unsupported, 436 reviewed, 177 unreviewed of 613
(71.13% reviewed). No provider calls, TRAIN admission, or dataset promotion.

Artifacts: `reports/question-pool-source-coverage-risk-closure-v1/semantic-remaining-v40-codex/`.
Run `py -3 reports/question-pool-source-coverage-risk-closure-v1/semantic-remaining-v40-codex/verify_v40.py`.

## V41 checkpoint: Codex-only source coverage batches 63-64 (2026-11-01)

Reviewed 11 facts across 12 bodies. All 11 facts are source-supported; 11 bodies
are complete-local and the Article 12 introduction of ND-67-2023 remains a gap
because no packet fact represents that introductory duty. A zero-fact body is
not treated as covered. V41 also adds an immutable evidence-path correction for
the V39 ND-158 Article 44 gap: its PDF was mistakenly bound to ND-156; the
correct ND-158 printed page 59 and PDF hash are recorded, with no verdict or
coverage-count change. The verifier passed. Cumulative progress is 435
supported, 10 unsupported, 447 reviewed, 166 unreviewed of 613 (72.92%). No
provider calls, TRAIN admission, or dataset promotion.

Artifacts: `reports/question-pool-source-coverage-risk-closure-v1/semantic-remaining-v41-codex/`.
Run `py -3 reports/question-pool-source-coverage-risk-closure-v1/semantic-remaining-v41-codex/verify_v41.py`.

## V42 checkpoint: Codex-only source coverage batches 65-66 (2026-11-01)

Reviewed ND-67-2023 Article 12 clauses 2-11: 18 facts across 12 bodies. The
signed PDF was visually checked on printed pages 5 (Chapter II scope), 8, 9,
and 10; cross-page bodies carry explicit page spans. Facts cover insurer
response deadlines, advances and percentages, notice deadline, compensation
scope, reductions, multiple contracts and notifications. All 18 match the
pinned source text and the relevant signed-PDF passages. The zero-fact
Article 12 introduction from V41 remains a gap. V42 verifier passed source
quotes, packet/fact/body IDs and hashes, PDF hash/page spans, and cumulative
progress. Progress: 453 supported, 10 unsupported, 465 reviewed and 148
unreviewed of the bounded 613 (75.86% reviewed); 403/555 bodies complete-local.
Whole-corpus denominator is still unverified. No provider calls, TRAIN
admission, or dataset promotion.

Artifacts: `reports/question-pool-source-coverage-risk-closure-v1/semantic-remaining-v42-codex/`.
Run `py -3 reports/question-pool-source-coverage-risk-closure-v1/semantic-remaining-v42-codex/verify_v42.py`.

Durable checks learned: (1) an introductory normative proposition with no
atomic unit remains a gap; (2) ledger `content_hash` may be a chunk hash, not a
whole-file hash, so do not mislabel it—pin source-file bytes independently;
(3) validate source page/document binding as well as the verdict, since wrong
PDF provenance can leave a verdict unchanged while invalidating its citation.

Next locked action: continue with batches 67-68 in a new hash-pinned Codex
revision. Keep all reviewed units outside TRAIN. After bounded packets are
reviewed, reconcile the actual corpus denominator, pending controller
dispositions, protected split, independent validation/test, and TRAIN-readiness
gate before calling this question pool train-ready.

## V43 checkpoint: Codex-only source coverage batches 67-68 (2026-11-01)

Reviewed 12 facts across 12 local bodies in ND-67-2023 and TT-12-2025-BCA.
Visually inspected the signed ND-67 PDF printed pages 5-7 and the signed
TT-12 PDF printed page 12. Eleven facts are supported; one ND-67 Article 9
fact is unsupported because it broadens the source's closed list of below-one-
year insurance-term exceptions into the open-ended phrase "under law". Its
local body remains a gap. ND-67 Article 8 clause 1 has no fact in this packet
for the referenced Appendix I premium table and also remains a gap. Ten other
local bodies are complete. TT-12 Article 17 points a-b alone were checked;
the remaining list and article are outside these batches.

The V43 verifier passed selected packet and fact/body IDs, direct source quote
checks, whole-file source hashes, signed-PDF hashes/page pins and progress
arithmetic. Ledger `content_hash` is explicitly labeled as a chunk hash and is
not used as a file hash. Cumulative bounded progress: 464 supported, 11
unsupported, 477 reviewed and 136 unreviewed of 613 (77.81% reviewed); 413/555
bodies complete-local, 16 gaps. Whole-corpus denominator remains unverified.
No provider calls, TRAIN admission or dataset promotion.

Artifacts: `reports/question-pool-source-coverage-risk-closure-v1/semantic-remaining-v43-codex/`.
Run `py -3 reports/question-pool-source-coverage-risk-closure-v1/semantic-remaining-v43-codex/verify_v43.py`.

Next locked action: continue source-grounded Codex review at v10 batch 69 in a
new revision. Keep unsupported facts and zero-fact bodies out of promotion;
after the bounded packets, reconcile corpus denominator, controller
dispositions, source-group splits and independent evaluation before any TRAIN
admission.

## V44 checkpoint: Codex-only source coverage batches 69-70 (2026-11-01)

Reviewed 12 facts across 12 local bodies in TT-12-2025-BCA Article 17, visually
checking the signed PDF printed pages 12-13. All 12 facts are source-supported
and all 12 selected bodies are complete-local. Three facts expand explicit
cross-references; V44 records five dependency links to the exact source chunks
for Article 17 clause 1 points a/e/g and clause 3 point b. The verifier checks
those chunk IDs, exact source quotes, file hashes, PDF hash/page pins, and
progress arithmetic. This does not certify the entire article: clauses 1-5
were reviewed over V43-V44, while clause 6 and the rest of the instrument remain
outside this bounded work.

Cumulative bounded progress: 476 supported, 11 unsupported, 489 reviewed and
124 unreviewed of 613 (79.77% reviewed); 425/555 bodies complete-local and 16
gaps. Whole-corpus denominator remains unverified. No provider calls, TRAIN
admission, or dataset promotion.

Artifacts: `reports/question-pool-source-coverage-risk-closure-v1/semantic-remaining-v44-codex/`.
Run `py -3 reports/question-pool-source-coverage-risk-closure-v1/semantic-remaining-v44-codex/verify_v44.py`.

Next locked action: continue source-grounded Codex review at v10 batch 71 in a
new hash-pinned revision; preserve all earlier decisions and dependency
provenance. Do not call the full Article 17 complete until remaining clauses,
including clause 6, are reviewed. Keep all data outside TRAIN until corpus
denominator, controller disposition, protected-split, and independent
validation/test gates are reconciled.

## V45 checkpoint: Codex-only source coverage batches 71-72 (2026-11-01)

Reviewed the 14 atomic facts across 12 selected local bodies in TT-12-2025-BCA
Articles 17 clause 6 and 21 clauses 1-3(a). The signed PDF was visually
checked on printed pages 1, 13, 15 and 16. All 14 facts are supported and all
12 selected local bodies are complete. The two-part procedure in Article
21(3)(a) was checked for direct and online submission. Article 21(2)(d)'s
expanded identity-field list has one explicit dependency to the exact Article
21(1)(d) source chunk.

Two limits are recorded rather than glossed over: the words "lái xe" in the
Article 17(6) fact come from the signed instrument title and Article 17 context,
not the literal clause sentence; and Article 21(1)(e)'s "và ... hoặc ..."
syntax is retained without asserting a Boolean grouping. The review does not
establish current legal validity.

The verifier passed packet/fact/body IDs, source quotes and hashes, signed-PDF
hash and page pins, the Article 21(2)(d) dependency, and progress arithmetic.
Cumulative bounded progress: 490 supported, 11 unsupported, 503 reviewed and
110 unreviewed of 613 (82.06% reviewed); 437/555 local bodies complete and 16
gaps. The 613 denominator remains bounded, not verified as the whole corpus.
No provider calls, TRAIN admission or dataset promotion.

Artifacts: `reports/question-pool-source-coverage-risk-closure-v1/semantic-remaining-v45-codex/`.
Verify with `py -3 reports/question-pool-source-coverage-risk-closure-v1/semantic-remaining-v45-codex/verify_v45.py`.

Next locked action: inspect v10 batches 73-74 and continue in a new immutable
Codex revision. Keep the unsupported facts and gaps explicit; do not infer that
the bounded review makes the pool train-ready.

## V46 checkpoint: Codex-only source coverage batches 73-74 (2026-11-01)

Reviewed 19 facts across 12 selected local bodies. Batch 73 covers the remaining
selected TT-12-2025-BCA Article 21 procedure/return and lower-class exchange
rules plus Article 38 clauses 1-3. Batch 74 covers the selected TT-12-2025-BXD
Article 14 axle-load limits. All 19 facts are supported. The signed PDFs were
visually inspected at TT-12-BCA printed pages 16-17 and 32, and TT-12-BXD
printed page 8. Source PDF hashes are separately pinned by document.

The body verdict is only local to the selected body. In particular, TT-12-BXD
Article 14 clause 3 point b (triple-axle spacing greater than 1.3 m, limit 24
tonnes) is visible on page 8 but absent from batches 73-74; it remains pending
and must be reviewed from batch 75 before the Article 14 coverage can be called
complete. The review does not certify current legal validity.

The verifier passed packet/fact/body IDs, exact source quotes and hashes,
signed-PDF hashes/page pins for both instruments and progress arithmetic.
Cumulative bounded progress: 509 supported, 11 unsupported, 522 reviewed and
91 unreviewed of 613 (85.15% reviewed); 449/555 local bodies complete and 16
gaps. The 613 denominator remains bounded, not verified as the whole corpus.
No provider calls, TRAIN admission or dataset promotion.

Artifacts: `reports/question-pool-source-coverage-risk-closure-v1/semantic-remaining-v46-codex/`.
Verify with `py -3 reports/question-pool-source-coverage-risk-closure-v1/semantic-remaining-v46-codex/verify_v46.py`.

Next locked action: inspect v10 batches 75-76 in a new immutable revision;
include the omitted TT-12-BXD Article 14(3)(b) unit and retain all remaining
unsupported facts and gaps. Do not admit TRAIN until whole-corpus denominator,
controller dispositions, protected splits, independent validation/test and
TRAIN-readiness gates are verified.

## V47 checkpoint: Codex-only source coverage batches 75-76 (2026-11-01)

Reviewed 12 facts across 12 local bodies in TT-12-2025-BXD Articles 14 and 15.
All 12 facts match the signed PDF and pinned Markdown source. The six Article 14
facts now include the previously missing clause 3 point b (triple-axle spacing
greater than 1.3 m, maximum 24 tonnes); all Article 14 clauses represented in
the source packet are now covered across V46-V47. Article 15 remains partial:
the reviewed bodies cover clause 1 points a-đ and clause 2 points a-đ, while
the source continues with clause 2 point g and clauses 3 onward.

The signed PDF was visually checked on printed pages 8-9. The verifier passed
packet/fact/body IDs, exact source quotes and hashes, signed-PDF hash/page pins,
and progress arithmetic. Cumulative bounded progress: 521 supported, 11
unsupported, 534 reviewed and 79 unreviewed of 613 (87.11% reviewed); 461/555
local bodies complete and 16 gaps. The denominator is still bounded rather
than confirmed as the entire corpus. No provider calls, TRAIN admission or
dataset promotion.

Artifacts: `reports/question-pool-source-coverage-risk-closure-v1/semantic-remaining-v47-codex/`.
Verify with `py -3 reports/question-pool-source-coverage-risk-closure-v1/semantic-remaining-v47-codex/verify_v47.py`.

Next locked action: inspect v10 batches 77-78 and continue in a new immutable
revision. Keep the rest of Article 15 explicitly partial; preserve unsupported
facts and gaps; do not promote these reviews to TRAIN.

## V48 checkpoint: Codex-only source coverage batches 77-78 (2026-11-01)

Reviewed 14 facts across 12 bodies in TT-12-2025-BXD Articles 15-16 and
TT-14-2025-BXD Article 16. All 14 packet facts match their pinned Markdown and
visually inspected PDF passages. The Article 15 formula/reduction facts carry
15 explicit links to referenced configuration passages; those links do not
create extra facts. Two TT-12 Article 16 bodies contain only references to the
Road Traffic Law and no atomic facts in this packet, so both remain gaps.

Verifier passed packet/body/unit IDs, hashes, exact quotes, PDF page pins,
dependency provenance and counters. Cumulative bounded progress: 535 supported,
11 unsupported, 548/613 reviewed (89.40%), 65 pending; 471/555 bodies complete
and 18 gaps. No provider calls; no TRAIN admission or promotion.

Artifacts: `reports/question-pool-source-coverage-risk-closure-v1/semantic-remaining-v48-codex/`.
Verify with `py -3 reports/question-pool-source-coverage-risk-closure-v1/semantic-remaining-v48-codex/verify_v48.py`.

## V49 checkpoint: Codex-only source coverage batches 79-80 (2026-11-01)

Reviewed 14 facts across 12 bodies in TT-14-2025-BXD Articles 16 and 27. All
facts match the source Markdown and visually checked printed pages 19-20 and
28. This is a local text match, not a whole-article or legal-validity review.

Verifier passed packet/source hashes, IDs, quotes, page mappings and cumulative
arithmetic. Progress: 549 supported, 11 unsupported, 562/613 reviewed
(91.68%), 51 pending; 483/555 bodies complete and 18 gaps. No provider calls,
TRAIN admission or dataset promotion.

Artifacts: `reports/question-pool-source-coverage-risk-closure-v1/semantic-remaining-v49-codex/`.
Verify with `py -3 reports/question-pool-source-coverage-risk-closure-v1/semantic-remaining-v49-codex/verify_v49.py`.

## V50 checkpoint: Codex-only source coverage batches 81-82 (2026-11-01)

Reviewed 14 facts across 12 bodies in TT-14-2025-BXD Articles 27/33,
TT-155-2025-BTC Article 7, and TT-17-2026-BXD Articles 2/8/16. The TT-17
Article 2 table was checked across printed pages 2-3, including numeric cells
and category headers. One TT-155 Article 7 body had no packet fact and remains
an explicit extraction/coverage gap; no fact was invented for it.

Source-status audit found the BXD Markdown frontmatter labels
`unapproved_overlay_draft`, `image_confirmed=false`, `train_eligible=false`,
and TT-155 labels `unapproved_normalized_pilot`, `image_confirmed=false`,
`train_eligible=false`. Earlier V48/V49 descriptions saying “signed/official”
were inaccurate. This correction is recorded in V50; historical revisions
remain immutable. Visual inspection confirms only the stated PDF page text,
not source-pipeline approval or current legal validity.

Verifier passed packet/body/unit IDs, source/PDF hashes, exact quotes, page
pins, source-status assertions and cumulative arithmetic. Progress: 563
supported, 11 unsupported, 576/613 reviewed (93.96%), 37 pending; 494/555
bodies complete and 19 gaps. No provider calls, TRAIN admission or promotion.

Artifacts: `reports/question-pool-source-coverage-risk-closure-v1/semantic-remaining-v50-codex/`.
Verify with `py -3 reports/question-pool-source-coverage-risk-closure-v1/semantic-remaining-v50-codex/verify_v50.py`.

Next locked action: inspect v10 batches 83-84. Continue Codex-only, keep
unapproved sources out of TRAIN, and retain all unsupported/gap dispositions.

## V51 checkpoint: Codex-only source coverage batches 83-84 (2026-11-01)

Reviewed 16 facts across 12 bodies in TT-17-2026-BXD Article 8 and
TT-19-2026-BXD Articles 2, 3 and 6. The 16 facts match their local source
quotes and visually inspected PDF pages 2-3 and 6. One Article 23 heading is
excluded as a locator; the foreign-vehicle dossier clause that incorporates
points a, c and d of clause 1 is excluded as a dependency and linked to those
three packet chunks. Neither is counted as an independent fact or a coverage
gap. Source frontmatter remains `unapproved_overlay_draft` with
`image_confirmed=false` and `train_eligible=false` for both instruments.

Verifier passed hashes, exact quotes, page pins, source status, IDs,
dependency linkage and counters. Progress: 579 supported, 11 unsupported,
592/613 reviewed (96.57%), 21 pending; 504/555 bodies complete, 19 gaps,
10 excluded bodies (5 dependency exclusions). No provider calls, TRAIN
admission or dataset promotion.

Artifacts: `reports/question-pool-source-coverage-risk-closure-v1/semantic-remaining-v51-codex/`.
Verify with `py -3 reports/question-pool-source-coverage-risk-closure-v1/semantic-remaining-v51-codex/verify_v51.py`.

Next locked action: inspect v10 batches 85-86. Continue Codex-only; source
approval and TRAIN eligibility remain separate gates.

## V52 checkpoint: Codex-only source coverage batches 85-86 (2026-11-01)

Reviewed 11 TT-19 Article 6 fact units across 7 bodies against the pinned
official PDF pages 3-4. Four cross-reference links preserve the dependent
facts: clause 2(d) points to clause 1(b)/(c), and the two 9-month conditions
in clause 6(a)/(b) are paired. The 5 TT-40 facts in these packets could not be
reviewed at this checkpoint: the ledger's Markdown path was absent. They stayed
pending and were not called unsupported.

The verifier passed exact packet/body/fact IDs, quote and PDF hashes, page pins,
dependency links and counters. Cumulative: 590 supported, 11 unsupported,
603/613 reviewed (98.37%), 10 pending; 511/555 local bodies complete, 19 gaps.
No provider calls, TRAIN admission or promotion.

Artifacts:
`reports/question-pool-source-coverage-risk-closure-v1/semantic-remaining-v52-codex/`.
Verifier: `py -3 reports/question-pool-source-coverage-risk-closure-v1/semantic-remaining-v52-codex/verify_v52.py`.

## V53 checkpoint: Codex-only source coverage batches 86-87 (2026-11-01)

Recovered the missing TT-40 official source from the Ministry of Construction
PDF endpoint and corroborated its number, title and dates on the Government
legal-document portal. Stored the downloaded 386,787-byte PDF in the immutable
V53 revision (SHA-256 `3eebbc4f817e66f7c0e79fa1ed3979246d90d748fb8c0cb297067ca299785588`),
rendered and visually inspected printed pages 2-3, and reviewed all 10 remaining
TT-40 Article 3 facts. Clause 8(b) is evidenced with two separate quote spans
because its opening condition and point b are separated by point a in the PDF.
The off-site cancellation fact links to clause 3 for the exact additional-cost
scope. The local Markdown source is still missing; this is explicitly an
external-primary-PDF review, not a local OCR approval or corpus promotion.

Verifier passed packet and fact IDs, exact body hashes, official PDF hash,
quote/page pins, and progress deltas. Bounded-pool status is now 600 supported,
11 unsupported, 613/613 reviewed (100%), 0 pending. This does **not** certify
that the bounded denominator represents the whole corpus. Body status remains
511/555 locally complete plus 10 externally source-verified (521/555, 93.87%);
19 gaps remain. No provider calls, TRAIN admission or promotion.

Artifacts:
`reports/question-pool-source-coverage-risk-closure-v1/semantic-remaining-v53-codex/`.
Verifier: `py -3 reports/question-pool-source-coverage-risk-closure-v1/semantic-remaining-v53-codex/verify_v53.py`.
Official source: <https://www.moc.gov.vn/Images/FileVanBan/BXD_40-2025-TT-BXD_28112025.pdf>;
Government record: <https://vanban.chinhphu.vn/?docid=216144&orggroupid=4&pageid=27160>.

Next locked action: reconcile all 613 source-review dispositions against the
question controller, actual corpus/source-group registry, Gold/heldout block
registry, and current row-level TRAIN drafts. Keep externally source-verified
TT-40 facts separate from local-source-approved facts. Then report exactly
which rows are eligible, excluded, blocked or pending; do not admit any row to
TRAIN until the independent split, token visibility, negative quality and
validation/test gates are verified.


## V54 checkpoint: controller/source/split reconciliation (2026-11-01)

A read-only reconciliation matched the 178 `supported_pending_labels_split`
question IDs against the current label ledger and source/token proof. The sets
partition exactly: 138 label-ledger rows and 40 split-quarantined rows. The 138
rows are not admissions: each still has `controller_admission=false`,
`train_admitted=false`, and final label/token/split gate false. The 40 rows
remain quarantined in the exact wave24 split decisions; an older relations-v2
candidate does not supersede them. Bounded source answer units (613) remain a
separate denominator from the 661 controller questions.

The 40 rows map to 10 canonical families and five P1 split components. Relation
evidence shows internal article references, an unresolved-reference component,
and unassigned families; no Gold member appears in those five component
records, but Gold closure and a new source-group/split revision have not been
verified. Therefore none were unquarantined. V54 verifier passed.

Artifacts: `reports/question-pool-reconciliation-audit-v54-codex/`.
Verify: `py reports/question-pool-reconciliation-audit-v54-codex/verify_v54.py`.

## V55 checkpoint: candidate admission truth audit (2026-11-01)

Auditing all 300 negative units in the 138-row label ledger exposed a source
admission gap. Historical candidates had sometimes been counted using
`split=train` while their exact `train_admitted` flag was false. The guard was
updated to require `train_admitted is true`; a regression test covers this case.
The focused suite passed 26/26.

Under the corrected gate, 183/300 negative units point to actually admitted
chunks and 117/300 do not. Only 90/138 questions retain two admitted negatives;
48 fall below the two-negative floor (45 have zero, 3 have one). This is a
source eligibility finding, not a semantic rejudge. No negative labels were
rewritten, and no new TRAIN admission was granted. The 25 previously recovered
source candidates remain blocked because their source bytes did not match the
pinned edition; do not reuse them without a new exact source binding.

Artifacts: `reports/question-pool-admission-audit-v55-codex/`.
Verify: `py reports/question-pool-admission-audit-v55-codex/verify_v55.py`.
Next action: create a hash-pinned replacement-candidate revision using only
exact currently admitted chunks, Codex-review replacement negatives, rerun
runtime384/quote visibility and protected-family checks, then continue the
40-row component/Gold split closure. No 9Router calls from this point onward;
user selected Codex-only work for the remaining pool.

## V57 checkpoint: Codex replacement-negative review (2026-11-01)

The V56 shortlist contained 48 question rows below the two-admitted-negative
floor, with 20 exact source-admitted candidates per row. Codex reviewed two
replacement candidates for each row and wrote a derived decision revision. The
original V1 decision bytes remain untouched; their `reason` strings were
irreversibly replaced with `?` characters, so V2 restores the review with
readable reasons and recomputes the exact runtime-visible passage hashes.

V57 verifier passed 96 decisions / 48 questions, exact question/fact revision,
exact current source chunk and body hash, current source admission, source
revision/path/page binding, no blocked-family overlap, query fully visible and
pair length <=384 with the pinned tokenizer. All decisions name Codex, provider
calls are zero, and `train_admitted=false`. This resolves the *candidate
review* portion of the 48-row negative shortage; it does not update the
controller or prove semantic correctness by an independent reviewer. The
existing controller remains 483/661 dispositions verified, 178 pending, with
`train_ready=false` and no TRAIN admission.

Artifacts:
`reports/question-pool-negative-remine-v56-codex/codex-decisions-v2.jsonl`,
`build_codex_decisions_v2.py`, `verify_v57.py`, `manifest-v57.json`, and
`summary-v57.json`. V56, V55, V54 and V53 verifiers pass; focused admission guard
tests pass 26/26.

Next locked action: derive a row-level negative ledger from V57 and the current
label ledger without mutating pinned revisions; reconcile counts, source group,
fact revision, content-distinctness and exact candidate admission. Then inspect
the 40 split-quarantined question rows against the full Gold/heldout blocked
registry, exact source components and current training manifests. Only a new
hash-pinned split decision may clear quarantine. Do not mark the 48 questions
controller-ready or promote any row before those checks pass.


## V58 checkpoint: derived negative ledger (2026-11-01)

The V58 verifier passed for the 138 label-ledger rows. Combining the 183
historical negatives that point to currently source-admitted chunks with 96
Codex-reviewed replacements gives a proposed floor of two negatives for all
138 rows (distribution: 135 rows with two, 3 rows with three). This is a
revision-bound proposal only: controller admission and TRAIN admission remain
false, and the split/label/final gates remain open.

Artifacts: `reports/question-pool-negative-remine-v56-codex/negative-ledger-v58-codex.jsonl`,
`summary-v58.json`, `manifest-v58.json`, `verify_v58_ledger.py`.
Verify: `py -X utf8 reports/question-pool-negative-remine-v56-codex/verify_v58_ledger.py`.

## V59 checkpoint: split review of the 40 quarantined questions (2026-11-01)

V59 rechecked the 70 pinned Gold inputs and 151 Gold article families against
five source relation components. Three components (84 exact source chunks)
previously had only `unassigned_family` as their quarantine reason and no
Gold-family, corrected-origin or unresolved-reference witness. They receive a
new source-group/split assignment to `train` **for split review only**. Fifteen
question rows are now split-reconciled, still pending labels and source
admission. No row or chunk was admitted to TRAIN. Two components remain
quarantined; their 111 source chunks and 25 question rows are unchanged.

A separate exact-symbol scan of the same 70 hash-verified Gold inputs found
`16/2021/TT-BGTVT` in 7 Gold files (42 occurrences). That is not an exact
family collision or proof of leakage, but it intersects an unresolved external
reference from ND-166 ?i?u 27. Keep that component blocked until the linked
source scope is closed. Other searched external symbols had no exact occurrence
in these Gold inputs; absence alone does not close their source dependency.

Artifacts: `reports/question-pool-split-resolution-v7-codex/` (`build_v59.py`,
`verify_v59.py`, `component-decisions-v7.json`, `source-split-decisions-v7.jsonl`,
`question-dispositions-v7.jsonl`, `summary-v7.json`, `manifest-v7.json`).
Verify: `py -X utf8 reports/question-pool-split-resolution-v7-codex/verify_v59.py`.
The pinned wave24 split decisions and `train.jsonl` remain unchanged.

## V60 checkpoint: remove duplicate question variants (2026-11-01)

For the 15 newly split-reconciled rows, exact positive chunk/fact/quote scope
review found four redundant paraphrase rows. They are dispositioned as
`exclude_duplicate_from_train_pool`; they are not counted as new coverage.
Eleven distinct rows remain for candidate negative review. A diagnostic unigram
BM25 shortlist produced 12 candidates per row from a 275-chunk subset of the
543 admitted source chunks. This shortlist is not full-pool recall evidence and
BM25 ranking did not assign labels.

Artifacts: `negative-shortlist-v60.jsonl`, `duplicate-dispositions-v60.jsonl`,
`summary-v60.json`, `manifest-v60.json`, `build_v60_negative_shortlist.py`.
Manifest pins are rechecked by `verify_v61.py`.

## V61 checkpoint: Codex negative review for 11 distinct rows (2026-11-01)

Codex reviewed two candidate negatives for each of the 11 retained rows: 22
negative decisions. The verifier confirms exact question/fact/candidate
bindings, current source admission of each negative candidate, source-group
separation from the positive, query visibility, and pair length at most 384
with the pinned tokenizer. These are Codex decisions, not an independent
second-review receipt; the new positive source groups remain outside the
current 138-row source-admission registry. No controller or TRAIN admission
was made.

Artifacts: `codex-negative-decisions-v61.jsonl`, `summary-v61.json`,
`manifest-v61.json`, `build_v61_negative_decisions.py`, `verify_v61.py`.
Verify: `py -X utf8 reports/question-pool-split-resolution-v7-codex/verify_v61.py`.

## V61 chain verification and current gate (2026-11-01)

Passed verifiers: V53, V54, V55, V56, V57, V58, V59 and V61. Focused tests
`tests/test_question_pool_admission_guard.py` and
`tests/test_question_pool_split_resolution.py` passed 31/31. A combined run
also attempted `tests/test_question_pool_current_admission.py`, but collection
is blocked because it imports missing module
`tools.data.question_pool_current_admission`; this is an orphaned untracked test artifact: the test itself is untracked and `git log --all` has no history for the imported module. It is not counted as a passing or tracked suite; no helper was invented to satisfy its toy fixtures.

The controller remains 483/661 dispositions verified, 178 pending, 132
retained current TRAIN, and `train_ready=false`. Proposed split/negative
revisions do not change these counts. No provider calls were made and no new
TRAIN rows were admitted.

### Next locked actions

1. Build a new, hash-pinned source-proof revision for the 15 split-reconciled
   questions (retaining only the 11 nonduplicate rows for question training).
   Bind each positive to the exact source-corpus candidate row/body hash, source
   edition, page, canonical family, new source group and runtime384 quote proof.
   Do not alter the pinned 138-row source gate or wave24 package. If the source
   edition/body cannot be reverified from pinned bytes, retain the row as
   pending; a new split assignment alone is not source admission.
2. Join V61 negative decisions to that exact question/fact revision in a
   separate proposal ledger; rerun protected-family, candidate admission,
   content-distinctness and pair384 checks. Keep controller/TRAIN flags false
   until the independently required admission contract is implemented and
   passed.
3. Keep the 25 rows in the two unresolved-reference components quarantined.
   Close their external document scope with exact source documents and a fresh
   Gold/component scan. In particular, resolve the ND-166 reference to
   TT-16/2021/TT-BGTVT against the Gold references; a symbol mention is risk
   evidence, not a family collision or legal conclusion.
4. Resolve the missing `tools.data.question_pool_current_admission` test import
   from repository history/ownership before treating that test file as usable;
   do not silently exclude it from the final whole-pool harness.
5. Only after these source gates pass, update the controller in a new revision,
   rerun all label/token/split/train gates, then run the locked validation/test
   protocol. Do not promote 500 or any other count by volume alone.


## V62 correction notice and V63 fact-revision rebind (2026-11-01)

V62's source and tokenizer checks passed mechanically, but its output copied
Q40's `fact_revision_sha256` without recomputing it from the exact selected raw
facts. It is **not valid admission evidence**; keep its bytes for traceability
and do not use it downstream as a label binding.

The audit found that all 15 split-reconciled question IDs map exactly to the
selected raw-row receipt and the matching source-rebind query/facts (15/15),
but the Q40 fact hash differs from the canonical hash of those exact facts in
15/15 cases. Four raw rows also carry a nonmatching legacy fact hash; the other
eleven have no raw-row fact hash. The canonical digest uses the project
`fact_revision` function. No old semantic receipt was reused for that digest.

V63 created a fresh fact revision for each of the 15 rows and re-reviewed every
positive fact against the exact source candidate, visible required quote, and
runtime pair. All 15 pass pair384 and quote visibility (maximum 203 tokens).
The 22 V61 negative decisions for the 11 nonduplicate questions bind byte for
byte to the new query/facts digest. A second Codex agent pass also found all
22 to be `negative / none`; it is recorded as a same-model-family second pass,
not independent model-family confirmation. Four duplicate variants remain
excluded from question training while their fact units remain represented by
the retained query.

Artifacts: `reports/question-pool-split-resolution-v7-codex/` ?
`build_v63_revision_rebind.py`, `verify_v63.py`, `positive-reviews-v63.jsonl`,
`negative-rebindings-v63.jsonl`, `negative-second-pass-v63.jsonl`,
`summary-v63.json`, `manifest-v63.json`. V62 is superseded for admission.

Verification: V53?V63 relevant verifiers all passed (10 scripts: V53, V54,
V55, V56, V57, V58, V59, V61, V62 mechanical audit, V63 corrected revision).
Focused tests `test_question_pool_admission_guard.py` and
`test_question_pool_split_resolution.py`: 31/31 passed. The orphan untracked
`tests/test_question_pool_current_admission.py` still cannot collect because
its target module is absent and has no Git history; it remains an unresolved
repository artifact, not a passing gate.

No question was admitted to controller or TRAIN. Current controller remains
483/661 verified dispositions, 178 pending, 132 retained current TRAIN, and
`train_ready=false`. The 25 external-reference rows remain quarantined; the
11 newly reviewed rows still need the versioned source-admission/controller
contract and any independent-review gate required by that contract.

### Next locked actions

1. Design a versioned source-admission/controller adapter that consumes V63
   only after recomputing its selected raw row, exact fact revision, source
   edition, V59 split group, positive proof and negative decisions. Keep the
   original 138-row source gate and wave24 package immutable. Preserve the 4
   duplicate dispositions and keep the 25 external-reference questions out.
2. Resolve the two external-reference components from pinned source material
   and a fresh full Gold/component scan; preserve quarantine if scope remains
   unresolved. The TT-16/2021/TT-BGTVT citation also appears in 7 pinned Gold
   files, so do not treat ?no direct family overlap? as closure.
3. Resolve the orphan test artifact from a deliberate repository decision,
   then run the tracked whole-pool suite. Never implement a permissive helper
   solely to make its current toy fixtures pass.
4. Continue the 138-row label/split integration from V58 under the same exact
   hash, negative diversity, candidate visibility, Gold/split and independent
   review requirements. Only the final controller receipt may change the
   483/661 and 178 pending counts.


## V64 checkpoint: strict candidate-admission preflight (2026-11-01)

The earlier V63 receipts now have a separate preflight artifact. V64 reruns the
V59, V61 and V63 verifiers, then binds each nonduplicate question to its exact
V63 raw-row/fact revision, positive candidate and V59 source-group proposal.
It confirms 11 retained rows across 3 groups, 22 distinct negative candidates,
empty Gold/protected overlap and no unresolved-reference witness in those
three groups. Four duplicate variants remain excluded; the 25 questions from
the two unresolved-reference groups stay quarantined.

V64 is **only a preflight proposal**. It does not alter the existing 138-row
source gate, the controller, any split package or TRAIN. The 11 positive source
chunks still have `train_admitted=false` in the split ledger. The second pass is
the same model family; no independent model-family review is claimed.

Artifacts: `reports/question-pool-split-resolution-v7-codex/` contains
`build_v64_candidate_admission_preflight.py`, `verify_v64.py`,
`candidate-admission-preflight-v64.jsonl`, `summary-v64.json` and
`manifest-v64.json`. The previously orphaned helper/test pair now exists as a
strict structural preflight only; SHA-256 fields, literal booleans, 384-token
limits and negative source-group/family separation are enforced. It cannot set
controller or TRAIN admission.

Verification: V59, V61, V63 and V64 verifiers pass. The focused admission,
split-resolution and current-admission tests pass 37/37. One initial V64 run
rejected a guessed second-pass enum; the builder was corrected to require the
actual `negative_none_confirmed` receipt value and then passed. No provider
calls were made.

The controller remains at the prior verified checkpoint (483/661 dispositions,
178 pending, 132 retained current TRAIN, `train_ready=false`); V64 does not
change these counts.

### Next locked actions

1. Create a new, separately versioned controller/source-group adapter for the
   11 V64 proposal rows. It must reverify exact source bytes, split witnesses,
   Gold protection, facts, positives, negatives and tokenizer evidence; keep
   the original 138-row gate and wave24 package immutable. If an independent
   review or another required gate is missing, preserve a pending status.
2. Continue current-label reconciliation for the existing eligible 138 rows;
   do not report preflight rows as controller progress. Preserve split/Gold
   quarantine for the other 25 questions until their external source scopes
   are closed from pinned documents.
3. Reconcile the 178 pending dispositions with the complete whole-pool
   controller, then rerun all stage verifiers and the frozen validation/test
   protocol. No training run or model promotion before those gates pass.


## V65 checkpoint: import verified dispositions into the current controller (2026-11-01)

An audit found two status artifacts with different lifecycle states. The
create-only `question-pool-reconciliation-v2/status.json` was initialized with
no decision receipts (0/661); the verified source/semantic stage was recorded
separately in `question-pool-semantic-stage-v1`. This was not evidence that the
483 decisions were invalid, but the v2 controller had not imported them.

V65 checked all 483 decision IDs and row hashes against the v2 661-row registry,
rehash-checked every per-row proof and every referenced evidence file, then ran
the actual `question_pool_campaign.validate_receipts` and `campaign_status`
functions with the pinned old decisions/stage receipts. All 483 validate with
zero issues and reproduce the stage status: 404 `gold_reserved`, 57
`quarantined_scope`, 22 `quarantined_source`; 132 retained historical TRAIN;
178 pending at `LABEL_TOKEN_SPLIT`; `train_ready=false`. These 483 are not 483
new TRAIN questions. Campaign v2 remains unchanged.

Artifacts: `reports/question-pool-controller-import-v1/` contains the
byte-preserved imported decision/stage receipts, the recomputed status,
`build_v1.py`, `verify_v1.py`, summary and hash manifest.

Verification: `py -X utf8 reports/question-pool-controller-import-v1/build_v1.py`
then `py -X utf8 reports/question-pool-controller-import-v1/verify_v1.py` both
pass. The V58 negative-ledger verifier also passes: 138 rows have a proposed
two-negative floor, but no controller/TRAIN admission. The 138-row source gate
recheck finds only 66/138 exact positive chunks currently `train_admitted`; 71
lack an exact current admission decision and one has no matching decision for
its positive witness. Thus V58's negative floor alone cannot make those 138
rows train-ready; exact positive-source admission is the next technical gate.

No provider calls or data admissions occurred.

### Next locked actions

1. Build a new source-admission edition for exact positive chunks whose split
   group and protected-scope witnesses pass. Do not alter the pinned 138-row
   source gate or wave24 package. For the existing 138, first resolve the 72
   exact-positive admission gaps; join V58 negatives only by current fact hash,
   candidate/body/source hashes and the two-negative floor. For the 11 V64
   unique questions, include the positive second-pass review and preserve the
   same-model-family limitation.
2. Keep the 25 external-reference questions quarantined. Do not use the
   `16/2021/TT-BGTVT` symbol scan as a family collision; close scope only with
   exact source and component/Gold evidence.
3. Emit current row receipts and rerun `campaign_status` only after source,
   positive/negative labels, pair384 visibility and split gates are all pinned.
   Then refresh dependent stage receipts against the new decision hash and
   resume from the first invalidated stage. Do not train or promote before the
   complete 661-row reconciliation and frozen validation/test gates pass.


## V68 checkpoint: local PDF page audit for negative-package V67 (2026-11-01)

Continued Codex-only as requested; no 9Router or other provider calls. V67's
two-negative structural gate remains passed for 66/66 exact-positive rows, but
its source approval/controller/TRAIN gates remain false.

The first PDF comparison used greedy ordered-token recall across each entire
chunk passage and the OCR text of its mapped page(s). The score was a useful
triage signal but was not a valid passage-fidelity verdict: chunks may combine
multiple clauses, span page boundaries, include headings/context, or contain
tables. In particular, the 42 rows below 0.75 must not be described as 42 OCR
errors. The 42 rows resolve to 18 unique pages in 8 source PDFs. Codex visually
inspected all 18 rendered page images. Each is a nonblank legal-document page
whose page identity/context is plausible for the mapped source. This check
does not certify exact passage transcription or the full OCR edition.

Artifacts in `reports/question-pool-independent-negative-remine-v1/`:
`pdf-page-ocr-v1.jsonl`, `pdf-passage-matches-v1.jsonl`,
`build_pdf_check_v1.py`, `visual_review_pdf_v1.py`,
`verify_pdf_visual_review_v1.py`, `pdf-visual-review-v1.jsonl`,
`summary-pdf-visual-review-v1.json` and `manifest-pdf-visual-review-v1.json`.
The visual receipt pins source PDF hashes, page render pixel hashes, OCR hashes,
and the rendered image bytes. Verifier rerendered all 18 pages and reproduced
their pixel hashes exactly.

Verification commands and results:
- `py -X utf8 reports/question-pool-independent-negative-remine-v1/verify_pdf_visual_review_v1.py` — PASS, 18/18 page images hash-bound and rerender-identical.
- `py -X utf8 reports/question-pool-independent-negative-remine-v1/verify_v2.py` — PASS, 49/49 Codex negative dispositions with source/hash/token/family checks.
- `py -X utf8 reports/question-pool-independent-negative-remine-v1/verify_v67.py` — PASS, 66/66 structural two-negative rows.

No source approval, current-controller receipt, or TRAIN admission was made.
Historical 483/661 controller dispositions, 178 pending and `train_ready=false`
remain unchanged. No change to pinned historical editions or Gold/heldout
protection.

The V65 next action was rechecked read-only against the pinned 138-row source
audit: the 72 exact-positive admission gaps are 71 rows whose current exact
decision says `canonical_article_pending_split`, plus one positive chunk absent
from the selected source edition and requiring edition review. The other 66
rows have exact TRAIN decisions in the source audit but are not automatically
admitted to the new package. This confirms the blocked step is source/split
admission evidence, not the two-negative count; none of these flags was changed.

### Next locked actions

1. Continue the V65-locked source-admission work: resolve the 72 exact-positive
   source-admission gaps in the existing 138-row source gate using immutable
   source bytes and exact current split/Gold witnesses. For the 71
   `canonical_article_pending_split` rows, obtain current canonical article,
   source group, split and Gold-blocked-registry witnesses before any new
   admission; for the one absent chunk, inspect a new pinned source edition.
   Keep the 25 unresolved external-reference questions quarantined.
2. Treat V67 negative-package rows as proposals only. Join them only after the
   matching current source-admission, fact-revision, positive, negative,
   tokenizer, split and protected-scope receipts are independently verified.
3. Do not promote the 42 low token-recall rows as OCR failures or as clean
   passages on that score alone. If exact text fidelity is needed, add a
   passage-local comparison revision and manually inspect only conflicts that
   remain after page/chunk alignment.
4. Recompute the complete controller only after gates are pinned; no training
   or model promotion before all 661 dispositions and the locked independent
   validation/test protocol pass.


## V69 checkpoint: required-fact quote support for the 66 V67 positives (2026-11-01)

Codex-only continuation; no 9Router/provider calls. The 66 positive questions in
V67 each map to pending `current_train132` rows in the 661-row controller, and
their chunk IDs match exactly. Their 96 required-fact quotes were compared
against OCR text from the hash-pinned source PDF pages. 93/96 reached ordered
token recall >=0.90. The remaining three were checked against the rendered
PDF page images and the quote text is visible there; local OCR had missed or
misread words. No required fact remains unresolved at this passage-level
support check.

This is not full passage transcription approval: the three low-scoring cases
are manually confirmed at the required-fact quote only, and strong token recall
for the other quotes is not verbatim certification. The source markdown still
has `unapproved_overlay_draft` / `train_eligible: false` metadata. Therefore no
source approval, controller receipt or TRAIN admission is granted by V69.

Artifacts: `reports/question-pool-independent-negative-remine-v1/` contains
`build_positive_quote_audit_v1.py`,
`verify_positive_quote_audit_v1.py`,
`positive-required-facts-pdf-audit-v1.jsonl`,
`summary-positive-required-facts-pdf-audit-v1.json` and its manifest.

Verification: `py -X utf8 reports/question-pool-independent-negative-remine-v1/verify_positive_quote_audit_v1.py` — PASS, 96/96 required-fact quotes have strong local OCR support or direct Codex page-image confirmation; full passage/source approval and controller/TRAIN remain blocked. The PDF visual, V2 negative review, V67 negative package and positive-source audit verifiers also pass. The controller remains 483/661 final dispositions, 178 pending, `train_ready=false`.

### Next locked actions

1. Reconcile all 178 pending rows at `LABEL_TOKEN_SPLIT`, starting with the 115
   rows whose current admission membership is verified. Rejudge exact query,
   facts, source excerpt, candidate negatives, pair384 visibility and current
   split/protected scope. Do not infer a train disposition from inherited
   `train_admitted` alone.
2. Keep the other 63 rows without current admitted membership unpromoted until
   an exact current source/split admission witness is available. In particular,
   resolve the 72 exact-positive gaps in the 138-row source gate as specified
   above; no stale component or inherited split flag can replace that witness.
3. Do not write row receipts or pass the label/token/split stage until every
   row has a verified evidence artifact. Then recompute controller state and
   continue to coverage, gap-fill and frozen evaluation.


## V70 checkpoint: conservative dispositions for rows without current source admission (2026-11-01)

Continued with Codex only, with zero 9Router/provider calls. Reconciled the 178
pending controller rows against the exact current admission registry and
positive-source audit. For 112 rows, the current exact evidence does not support
TRAIN membership: 48 have an exact source candidate but no exact current TRAIN
admission, 1 candidate is absent from the selected source edition, and 63 have
no current exact admitted membership. Created hash-bound `quarantined_source`
receipts in a new immutable V70 derivative; no source gate, pinned revision,
Gold/heldout split, or TRAIN dataset was modified.

The remaining 66 are exactly the V67 question rows with current exact positive
membership and two structurally valid independent negatives each. Structural
readiness is not semantic/source approval: all 66 remain pending because their
selected source documents are still marked `unapproved_overlay_draft`, and the
exact source excerpt plus label/token/split receipts are not yet certified.

Artifacts: `reports/question-pool-label-token-split-v70/` (`build_v70.py`,
`verify_v70.py`, 112 row proofs, combined/new decisions, rebased source and
semantic stage proofs, status, summary, manifest).

Verification commands all passed:
- `py -X utf8 reports/question-pool-label-token-split-v70/verify_v70.py` —
  112/112 quarantine proofs bind to current exact evidence; controller is
  595/661, with 66 pending at `LABEL_TOKEN_SPLIT`.
- `py -X utf8 reports/question-pool-independent-negative-remine-v1/verify_pdf_visual_review_v1.py`
  — 18/18 low-match page images rerender identically; scope is page presence and
  mapping plausibility only.
- `py -X utf8 reports/question-pool-independent-negative-remine-v1/verify_v2.py`
  — 49/49 Codex-reviewed negative decisions pass hash/token/source/group checks.
- `py -X utf8 reports/question-pool-independent-negative-remine-v1/verify_v67.py`
  — 66/66 rows pass the two-negative structural gate.
- Positive source and required-fact quote audit verifiers — 138/138 source rows
  and 96/96 fact quotes accounted for; neither audit grants full passage
  approval or TRAIN admission.

### V71 checkpoint: Codex-only negative rejudgment and exact pair-token audit (2026-11-01)

No 9Router/provider calls. Rejudged the 75 negative pairs in the V67 package
whose historical reviewer was a provider. Each was checked against its own
query and required facts; no verdict change was warranted, and no negative
contains an exact normalized quote for its own required fact. A candidate that
is positive for a different question was not treated as a false negative by
that fact alone. The rejudgment is Codex provenance, not a new provider result.

Recomputed all 198 query/passage token counts with the pinned reranker tokenizer
(SHA-256 `344e3feb078b84a4c30158f5b85f3dbaeee7a1d2689e0a0a9ebb8a0d63a8faf7`):
198/198 match recorded counts, none exceed 384, maximum 331. This confirms only
pair-length reproducibility under that tokenizer; it does not certify full
passage fidelity or source approval. The required-fact quote check remains the
earlier V69 result: 93/96 have strong OCR support and 3/96 were visually
confirmed on the pinned PDF page. No source gate, controller disposition, split
or TRAIN row changed; the controller remains 595/661 with 66 pending.

Artifacts: `reports/question-pool-label-token-split-v71/`
(`build_v71.py`, `verify_v71.py`, 75 Codex rejudgments, 198 pair-token audit
rows, summary and hash manifest).

Verification:
- `py -X utf8 reports/question-pool-label-token-split-v71/verify_v71.py` — PASS.
- `py -X utf8 reports/question-pool-label-token-split-v70/verify_v70.py` — PASS.
- `py -X utf8 reports/question-pool-independent-negative-remine-v1/verify_v67.py` — PASS.
- `py -X utf8 reports/question-pool-positive-source-audit-v1/verify_v1.py` — PASS.
- `py -X utf8 reports/question-pool-independent-negative-remine-v1/verify_positive_quote_audit_v1.py` — PASS.

### Next locked action

Audit full positive passage fidelity for the 66 remaining question rows against
their exact pinned PDF pages, rather than relying only on required-fact quote
support. Keep source approval, current controller admission, and TRAIN blocked
unless the whole visible passage and source edition satisfy their independent
gates. If local evidence cannot establish a passage faithfully, preserve it as
pending/quarantined and continue with independently resolvable rows. Then bind
the exact source, semantic, pair384 and protected-split receipts to each row;
recompute controller state only after all 66 have dispositions. No training or
model promotion before the complete 661-row and independent evaluation gates.

### V72 checkpoint (2026-11-01): finish 66 controller rows; proceed to coverage

Codex-only; zero provider calls. V72 reconciled all 66 remaining current-train
controller rows using the exact current selected row/hash, positive chunk, exact
manifest-pinned TRAIN split, component witness, source-group/family, and
Gold/protected-scope checks. Important correction to the previous progress
message: the V67 positive records have `exact_positive_train_decision=true`;
they do not contain a nested `train_admitted` field. Their historical source
frontmatter counts are 57 `unapproved_overlay_draft` and 9
`unapproved_normalized_pilot`. The earlier “54 nested false flags” claim was a
field-reading mistake; it is rejected and must not be reused in later metrics.
Whole-document approval and current-law certification remain false.

For positive passage evidence, 50/66 have complete normalized OCR token-order
coverage; the other 16 were checked against their pinned PDF pages, including
all 8 low ordered-recall pages and the numeric/reference cases. This is selected
passage/page binding, not blanket OCR or edition approval. Of 132 negative
pairs, 75 provider-authored historical labels were manually rejudged as Codex
in V71; 57 prior Codex reviews were only rebound after exact query/fact/passage
identity checks, with no new semantic review claimed. All 198 pair lengths
reproduce under the pinned tokenizer and are <=384 tokens (max 331).

V72 records 66 new controller dispositions, bringing the controller to 661/661
with zero pending and passing `SOURCE_REBIND`, `SEMANTIC_REVIEW`, and
`LABEL_TOKEN_SPLIT`. It adds zero rows to any model training file and does not
set `train_ready`. Artifacts and verifier: `reports/question-pool-label-token-
split-v72/`; run `py -X utf8 reports/question-pool-label-token-split-v72/
verify_v72.py`. The V70, V71, V67, positive-source, required-fact quote, and
PDF-visual verifiers also passed. V72 is committed as its own checkpoint.

#### Current next locked action: Task 5 `COVERAGE`

1. Reconcile a single, hash-pinned denominator of normative answer units across
   current core and expansion source editions. Keep source/chunk counts,
   proposition counts, distinct units, and query variants as separate metrics.
2. Use the current semantic taxonomy and source/Gold/protected registries to
   disposition units as in-domain, form/admin, protected, uncertain, or
   excluded; do not infer topic from document IDs or chapter names.
3. Map each retained controller question to all exact, visible required-fact
   units, reporting covered, uncovered, ambiguous, and protected units. A
   question/query paraphrase is not an additional coverage unit.
4. Build `coverage-by-unit.jsonl`, a subject/vehicle/action/condition/threshold/
   exception matrix, and a denominator report with hashes and a verifier. Create
   a `COVERAGE` stage receipt only if every denominator and question-to-unit
   mapping has evidence. Otherwise record exact unresolved unit IDs and keep
   `COVERAGE` pending; still continue any independently verifiable units.
5. After a coverage PASS, run `GAP_FILL` only for confirmed missing units; then
   freeze independent validation/test, run evaluation and learning-curve gates.
   Never train or promote a model before those gates pass.

#### COVERAGE checkpoint V1 (2026-11-01) — bounded artifacts PASS; stage remains pending

- Built `reports/question-pool-coverage-stage-v1/` with a deterministic builder,
  hash-pinned manifest, per-unit coverage, taxonomy matrix, current-V72
  question/fact mapping, explicit Codex overlay for missing reviews, revision
  proposals, and a verifier. Run:
  `py -X utf8 reports/question-pool-coverage-stage-v1/build_coverage.py`
  then `py -X utf8 reports/question-pool-coverage-stage-v1/verify_coverage.py`.
- Verifier result: `PASS_BOUNDED_ARTIFACT_INTEGRITY_ONLY`; 613 bounded Silver
  units, 581 unit IDs in explicit V39–V53 reviews plus 32 manually reviewed
  against exact hash-verified Silver quotes. Reconciled disposition: 605
  source-supported bounded unit facts; 8 unsupported facts retained as
  revision-required. Existing Silver ledger remains unchanged.
- V72 remains authoritative for active membership: 66 `train` decisions from
  661 dispositions, not the older registry's 132
  `retained_current_train_not_recertified` state. Those 66 rows contain 96 required facts; all 96 exact
  quotes are visible in their selected positive passages. Mapping: 92 to
  supported bounded units, 2 to units whose wider fact needs a revision, and 2
  confirmed gaps in the bounded ledger. The last two are `authoring-v3-12`,
  ND-156-2024 Điều 8 khoản 2; the source Markdown hash equals the pinned source
  revision and both exact quotes are present. Gap rows remain proposals only.
- Historical V53 aggregate counters were not used as the explicit review
  denominator: deduplicated V39–V53 per-unit review artifacts contain 581 IDs,
  while V53 summary text claims all 613 reviewed. The 32-unit Codex overlay
  closes the per-ID gap without rewriting historical receipts.
- `verify_v72.py` also passes: 66/66 current positive bindings, protected-split
  checks, 198/198 tokenizer pairs <=384 and zero pending V72 dispositions.
  Provider calls: 0; training rows added: 0; `controller_train_ready=false`.
- This does **not** pass the whole-corpus coverage gate: the pinned Silver
  ledger has `denominator=null` and `semantic_denominator_verified=false`.
  Continue Task 5 with a complete hash-pinned core+expansion source inventory;
  keep `coverage-final-unit-ledger.jsonl` and the historical CoverageGate pin
  immutable. Then create new fact/unit revisions for the 8 unsupported rows,
  rebind the two affected active question facts, and stage the two confirmed
  gaps separately. Only proceed to GAP_FILL after all denominator and mapping
  gates pass.

#### COVERAGE checkpoint V2 (2026-11-01) — structural reconciliation corrected; semantic work pending

- Re-ran the deterministic source-universe builder and verifier after auditing
  the earlier wording. The inventory is **reconciled against** Silver, not fully
  linked: **531/10,403** inventory bodies exactly match by family/body hash
  (5.10% structural identity); **607/613** Silver units link to inventory and
  the other 6 have separately verified source file/span hashes. The 5.10% is
  explicitly not legal-content coverage.
- Reconciled the 278 source bodies marked `train_source_review_candidate`:
  130 exact bodies already occur in bounded Silver; 148 do not (28 article
  heading/context bodies and 120 substantive bodies pending proposition
  review). They span 31 families; 18 have some Silver match and 13 have none.
  Exact absence is not itself a confirmed gap. A 278-row, source/hash-pinned
  review queue now exists at
  `reports/question-pool-source-universe-reconciliation-v1/train-candidate-review-queue-v1.jsonl`;
  every row remains `not_reviewed` and `not_admitted_by_this_artifact`.
- The complete packet queue remains 586 article-scope jobs / 5,412 bodies;
  semantic answer-unit denominator is still unverified. Keep COVERAGE pending,
  preserve pinned inputs and do not proceed to GAP_FILL or TRAIN.
- Provider calls: 0. The user selected Codex-only work; future review must record
  Codex provenance and retain source/hash evidence.
- Verifiers passed after regeneration:
  `py -X utf8 reports/question-pool-source-universe-reconciliation-v1/build_universe.py`,
  `py -X utf8 reports/question-pool-source-universe-reconciliation-v1/verify_universe.py`,
  `py -X utf8 reports/question-pool-coverage-stage-v1/build_coverage.py`, and
  `py -X utf8 reports/question-pool-coverage-stage-v1/verify_coverage.py`.
- Next locked action: review the 120 substantive unmatched candidate bodies in
  source-family batches, beginning with the body excerpts and source records in
  the queue. Extract zero or more atomic answer units with exact quotes; label
  headings as inherited context only; check scope, split/protected lineage, and
  overlap against bounded Silver. Do not count any candidate until reviewed.
