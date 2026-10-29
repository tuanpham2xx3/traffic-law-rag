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

- [ ] Reconstruct historical source mappings using current canonical core and
  expansion revisions, Gold registry and packet source bytes. Check containing
  article rather than accepting an inline reference heading.
- [ ] Emit `source-rebind.jsonl` with exact old/newids, sourcehash, mapping,
  eligibility, page/URL when verified and perrow evidence; no inventedmetadata.
- [ ] Source equal -> semanticreview; correctedsource -> newfact/verdictrevision;
  protectedfamily -> gold_reserved/validation/test; missing -> quarantined_source.
- [ ] Test erroneous heading, mixedfamily and absentGoldregistry; rerun actual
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
