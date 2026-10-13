# Checkpoint ledger — current-law coverage plan 2026-10-13

Plan: `docs/plans/current-law-coverage-and-promotion-2026-10-13.md`.

## Latest verification checkpoint

### Resumed TT30 bounded-coverage checkpoint

- Independent main visual adjudication `nd89-page7-main-visual-adjudication.json`
  now binds original PDF hash, physical page7 and deterministic render hash.
  Article13(4) introduction is explicitly an excerpt; Article13(5) contains all
  five substantive exclusions. Original 'tại 1 Điều43' reference anomaly is
  preserved, not silently rewritten as legal text.
- Guarded scan binding requires an explicit externally trusted adjudication hash;
  malformed source/page/render/quote/pin is rejected. Visual fallback cannot
  bypass a wrong quote when native text is available. Independent review:
  `tt30-predicate-independent-assessment.json`; historical failed native run kept.
- Latest main focused rerun: **88 passed in 3.08s**, comprising 53 experiment
  tests plus 35 existing temporal/closure tests. Actual TT30+ND89 bound experiment:
  **21/21 source-relative predicate cases**, not chatbot-answer accuracy or Gold.
- The 12 later scanned decree files have OCR navigation, not automatic semantic
  acceptance. Higher-level operative exclusions are still independently checked.
  Full system-Python regression after OCR workers finished: **4129 passed,
  5 subtests passed in 297.62s**, `full-regression-tt30-bound-nd89.log`.
- Main reran the real bound experiment with frozen higher-level input
  SHA-256 `b6755d08a15e0755c1114e2d2af65c31f5a046fb1b7f90e25c02ecdb7a5758de`:
  21/21 predicate cases PASS; no legal-history closure or individual assurance.
- Independent reviewer proposed replacing LAW146 Article1(37)(h)'s target
  clause8 with clause6. Main re-rendered the original paragraph at5x and rejected
  that misread: original is **8**. `law146-page14-main-adjudication.json` retains
  the false repair proposal and exact image/source hashes. Correct source JSON
  was not changed. Routine review failures are repaired in the audit, not by
  automatically changing legal text.

- Resumed the interrupted worker tasks; the previous worker usage-limit message
  is historical, not a blocker for this execution.
- `tt30-dated-catalogue-enumeration.json`: 18 Gazette catalogue pages,
  180 returned rows / 143 unique dated-window rows; 61 Gazette PDF files plus
  9 issuer PDF files. These are file counts, not 70 distinct legal instruments.
- `tt30-catalogue-independent-assessment.json`: bounded enumeration PASS,
  95 archived SHA-256 checks match; Article31 current-law closure NOT_MET.
  No impossible universal publication-completeness attestation is required.
- `tt30-catalogue-gap-resolution.json`: TT53 and TT65 are positively identified
  in Gazette and already downloaded. Unlocated TT74 is not proof of an issued
  missing document and is not by itself a reason to halt all work.
- `tt30-generic-scope-review.json`: four related documents / 23 physical-page
  extracts; construction equipment and planning are distinct scopes, and centre
  operating certificates must not be confused with individual vehicle papers.
  TT45 and ND89 dependencies are being reviewed against originals.
- `tt73-independent-visual-review.json`: all five supplied PDF pages visually
  reviewed; Article10 commencement 2026-12-01 is after cutoff. The referenced
  forms are not in this attachment; no review of absent forms is claimed.
- Offline Article31 predicate experiment implemented with strict calendar-date
  boundaries and no individual-validity/current-law assurance. Focused combined
  command `.venv/Scripts/python.exe -m pytest tests/test_tt30_transition_predicate.py
  tests/test_current_law_closure_ledger.py tests/test_temporal_validity.py -q`
  passed 56 tests in 0.89s, including 21 new predicate tests.
- Full-suite attempt in `.venv` failed collection because that interpreter lacks
  pypdf and daytona (`full-regression-tt30-predicate.log`). The previously used
  system Python has both dependencies; full rerun completed **4097 passed,
  5 subtests passed in 295.07s** (`full-regression-tt30-system.log`). This run
  includes the 21 new predicate tests, not later ND89 exclusion additions.
  Do not count the collection failure as PASS.
- Original TT45 operative pages 1-19 reviewed; Article52 quality/manufacture
  certificate transition is a different document kind from TT30 Article31.
  No review of every form on pages20-271 is claimed.
- Higher-level review identified a substantive condition: ND89 Article13(4)-(5)
  can invalidate inspection certificates before their printed expiry. The
  experimental date predicate is not sufficient to verify individual validity;
  explicit adverse-condition tests and a source-bound runner are being added.
- `tt30-higher-level-finite-exclusions.json` (SHA-256
  `968d3b760455ceca5057599f79e9e587b28965b18ae2ffb88b88ce927be71a68`) and
  `tt30-higher-level-independent-verdict.json` record the finite 12-document
  exclusion review. Its PASS is limited to the reviewed critical scope; TT74
  and whole-corpus closure remain unresolved. No current-law certificate is
  authorized.
- Independent G3 assessment `tt30-g3-scoped-certificate-assessment.json` is
  explicitly **NOT_MET_G3_SCOPED_CERTIFICATE**. It permits only a conditional,
  source-relative explanation and lists five locked proof items: TT74 identity,
  generic/omnibus clauses, higher-level incoming chain, TT73 visual boundary,
  and production-adapter boundary tests. It forbids runtime admission and
  current-law certification; this is the correct controlled branch, not a test
  failure.
- Mapping audit `tt30-g3-mapping-readiness.json` is **NOT_READY**: the pinned
  corpus has 4,076 chunks across 7 source documents and **zero TT30 chunks**;
  the event graph has five TT30 source observations but no retrievable corpus
  witness/citation IDs. Before G4, bind a supplemental TT30 source package
  (PDF/hash/page35/chunk IDs), complete the five proof gaps above, and run the
  eight production-adapter boundary tests. No corpus pin or runtime was changed
  by this checkpoint.
- Created a deterministic supplemental witness builder and package for TT30
  physical page35. It produced **2 source-relative chunks** (Article31/32),
  each bound to PDF SHA-256 `e27ee19d...9027a`, page35 and content hashes.
  Focused tests: **55 passed in 2.50s**. The package explicitly has zero pinned
  corpus IDs, `admitted=false`, and `gold_ready=false`; it is preparation only,
  not a corpus/runtime mutation.
- Added an independent package validator. Actual committed package validation
  is `valid=true`, 2 chunks, source hash matching, `admitted=false`; focused
  validator tests are **2/2 PASS**. This closes packaging integrity only; the
  separate G3 mapping audit still requires reviewer acceptance before any pin.
- Independent supplemental review is now `PASS_WITH_SCOPE_NOTE`: both chunks
  match page35/PDF hash and remain non-admitted. Article31 is complete for its
  witness; Article32 is intentionally only a prefix ending at the Điều47
  reference. Candidate mapping was generated with 2 mappings and
  `pinned_corpus_integration=false`; focused mapping/validator tests are **3/3
  PASS**. Mojibake in package title metadata remains a pre-integration cleanup,
  not a legal-text acceptance.
- Mapping readiness v2 records the result: **2 witnesses mapped with independent
  PASS_WITH_SCOPE_NOTE**, but still `NOT_READY_FOR_PINNED_CORPUS`. Article31 is
  exact; Article32 remains a prefix witness and cannot be used as a complete
  clause. Temporal adapter boundary/integration tests: **22 passed**. Production
  corpus pin and runtime remain unchanged.
- Event validator rerun: 222 observations, valid=true, errors=[], admission=0.
  Runtime and pinned corpus are unchanged. Continue source reviews and bound
  experiment verification, then reassess scoped G3; G4-G7 remain NOT_RUN.

-Full postTT65overlay regression4076passed/5subtests in280.10s (`full-regression-span-overlay.log`); sourcefocused72pass. No current-lawruntimepromotion.
-TT30datedGazettecatalogue18pages/143in-rangerecords navigationcompletefortimewindow; fulltextandissuercoverage stillinprogress. Cataloguecountnotcertificate. Readonlysourcecheckscontinue, no executionSTOP.

-TT30minimaltransitionreview source/date/predicatebound;9queries not claimedcompletehistory. Nextlockedaction datedissuer/GazetteenumerationJun15–cutoff, recordallpagination/candidates/accessalternatives. Continueexecution; no fabricatedSTOP orcertificatefromsilence.

-Full postnormalization suite4074passed/5subtests in292.55s (`full-regression-scope-normalized.log`). LaterTT65overlay separatelyTDDverified2/2; fullcountnotinflated.
-TT65 mixedchunk sourcephysical3/4 main independentlyviewed; exactspanoverlaycandidate2spans/bodychanges0/sourceheadingretainedasprovenance. Initial realfixturefailedbecause reviewedchildincludedrestoredheadingnotoriginalbytes; addedREDregression, correctedoverlayconservesoriginalbytes. No basecorpus/index/runtimepromotion.

-G3 `coverage-checkpoint-matrix.json`18identityrows evidencepinned,0certificates; scopedsourceissues separatedfromfeasibleunfinished. Three proposedminimalallowlistcases stillclosedfalse with exactmissingproof. PrioritizingTT30issuedcertificateexpiry limitedclosure evidence next, notclaimingdemoPASS prematurely.

-Fresh temporalruntime regression151passed in12.54s; oldruntime/corpuspins unchanged. Full post-normalization suite running durablelog.
-Expanded54misses triage:26external targets,25newinsertions,3metadata gaps. ND165two fixedonlyincandidate; TT65Article6(4) mergedinto3(e) needs span-awarerepair, not relabelwholemixedchunk. Source/repairdesign nextlockedaction.

-84scope normalization reviewed82unchanged+2repaired, hashboundoverlayapplied; preservesconditionalgroups andold→replacementforms. Graph222eventsvalid/errors0/admission0. TestsREDmissingmodule→GREEN; focused70passin3.85s.
-Afterrefexpansionlookup212matched/54absent/32unstructuredlabels. Countscompareexpandedtargetrows,notfixedquestiondenominator; cannotinterpretgrowthasnewcorpuserrors. Previous23missestriage remainshistoricalcheckpoint; expandedmissesretriage required.

- Full binding suite completed `full-regression-final-bindings.log`:4072passed/5subtests in323.27s; newest metadata migration separatelyfocused69passed. No productionlatencythreshold widened.
- Normalization independentreview84rows:82accept/2reject. Exactdefects old/replacementformidentity and conditionaltransitionflattening; repairtargeted, rawrejectretained, no premature integration.

-23absenttargets triaged:21newinsertions,2ND165metadataerrors. SourcePDFphysical18-20 independentlyviewed main; wrappedcrossreference resetArticle20to5 incorrectly. Separate exact-preimage metadata candidate generated2changes/bodychanges0; oldcorpuspin/IDs preserved, no promotion. Manifest records lineagepolicy; migrationtestRED→GREEN.
-Focused69passed in3.85s. Candidate migration is notcurrent-law certification; amended text and dates remain eventgraphsourceevidence.
-Unstructurednormalizationreview corrects denominator:58 lookupunstructuredrows excludesformswith emptytarget_provisions;84graph events lack structurednormative targetlists. Normalizationdraft handlesall84, independentreviewpending.

- ND241112 pertargetoperations independentlyaccepted/hashpinned then bound:graph222 source-relativeobservations,validatorvalid/errors0/admission0. Literalfragment guard testedRED→GREEN.
- Exacttargetmapping178matches/23absent/58unstructured; addedprovisions missing oldcorpus and externaltargetscopes stay unresolved, nofuzzyfallback. Quoteaudit27exact/195bodytextunavailable/0mismatch; G3closed0, no certificate orallowlist.

-14registrationevents bound after hash-pinned mainreview:graph110observations,validatorvalid/errors0,noadmission. Exacttargetmapping103matches/5newabsent/58unstructured.
- Quoteaudit three apparentmismatches traced to signature-only textlayer148characters on TT51scanp1. Regression RED→GREEN distinguishes signatureannotation from legalbody; audit27exact/83bodytextunavailable/0mismatch, not automaticlegalpass.

- Full suite without concurrent graphify: **4069 passed,5 subtests passed in269.70s** (`full-regression-isolated.log`). Original one latencyfailure retained; isolatedrerun proves green execution, not productionloadcapacity.
- Main independently checked14 registration structuredquotes/targets against TT51physical1-3 andTT37physical1/3; exactsourceanomalies preserved, noadmission. ND241112-operation independentaudit running.

- Latest full run had **1 failure/4067 pass/5 subtests**: `test_phase9_limited_user_gate_mock_writes_safe_artifacts`; sole failed gate was wall-clockP95=5561.2645ms versus5000ms, all safety/qualitychecks true. Preserve `full-regression-latest.log`; do not advertise this run as green.
- Systematic debugging: isolated same test passed1/1 in28.37s; no runtime/performance code changed. Resource contention from concurrent graphify is a hypothesis, not yet a proven sole cause. Started full suite without concurrent graphify, durable `full-regression-isolated.log`; keep productionlatencythreshold unchanged.
- GitNexus query tools unavailable in this session; used graphify query and actual source/caller inspection as fallback. No index rebuild or unrelated modifications.

- TT13 clauses10/12 structured overlay main visually checkedphysical28:14 normative targets +9 separate form pairs, no unmentionedArticle16/23/24/39 guesses. Tests RED missinghelper → GREEN2/2. Rebuild preserved96events; exactmapping94matched/5newabsent/58unstructured. Sourcequote and current-law admission unchanged.
- Law112 source evidence now recorded as annex-mediated planning dependency, not manufactured directRoadLawreplacement or sourceconflict. ExactArticle84(2)/oldPlanningAnnexIIrow23 transition crosscheck in progress.

- Exact corpus target lookup added and tested RED missing module → GREEN2/2:80 target metadata matches,5 new provisions absent from pinned corpus,59 unstructured targets. No fuzzy neighbor/form fallback or admission. Matching existing target does not supply amended content.
- Five absent targets:ND16551(3b);Law36Article9(18a),60(9),61(8),88(2a). These are new inserted provisions, not inferred OCR failures.
- ND184 all66 scan pages navigated and28 top-level targets reviewed by worker; no directND168 section identified,Article27 targetsND151. Original commencement2025 overrides erroneous Gazette2015 metadata; authority effects remain separate unresolved dependency.

- Inspection chain independent source report `inspection-chain-source-review.json`:17 full amendment observations (TT71Articles40-54,TT24Articles8-9); main visually inspected TT71physical15-20/23 and TT24physical6/7/15. Relevant June1 procedural deadlines differ from previous edition; later TT30July1 repeal remains separate.
- Full scan/operative review source work continues forND184 andLaw112; no provider capacity failure treated as completion. Current-law certification remains gated by incoming chain completeness and corpus target mapping, not by code test counts.

- Latest entire suite after hash-bound ND241 review importer: **4066 passed,5 subtests passed in298.11s**; focused62 passed in3.40s. Runtime still unchanged.
- Incoming history checks uncovered prior Law112 amendment, ND140/144 related changes and demonstrably incomplete ND165 history table (omits already knownND243/ND241). No false certificate issued from history silence.
- Registration readiness has11 full scope quotes for TT51/TT37; eight TT51 groups and TT37 secondroadchange still need binding. `registration-chain-readiness.json` records exact unresolved targets rather than claiming graph completeness.
- Inspection TT24 original downloaded21pages/hash1b1e8a...89a7, main visually reviewed6/7/15, sourceArticle8/9 targetsTT47Article11(6)(b)/24(4), June1 start; deferredJuly1 chaptersVII/VIII do not include chapterIII. Independent full quotes/TT71 historical chain in progress.

- ND241 full quote review all25 operative articles completed in three batches. Independent8/8 part1,8/8 part2 after two punctuation repairs,9/9 main part3; original part2 rejects retained. Actual form payload32-77 not claimed reviewed.
- Added hash-bound review importer; rejected/missing verdict and changed reviewed artifact cannot bind. Tests RED missing module then GREEN; source-relative observations remain non-executable until structured event/coverage closure.
- Latest full regression before this importer:4063 passed,5 subtests passed in290.06s. This count does not claim verification of subsequently added importer.

- Law118 Article7 imported as24 source-relative events:23 groups with group20 split into20(a)/20(b). Early amendment date2026-01-01 is kept separate from embedded Article10(3)2026-07-01; camera roadmap remains conditional2028/2029.
- TDD importer RED missing module → GREEN1/1; source-focused59 passed in2.97s. Graph96 events, validator valid=true/errors=[], admission0; quote audit27 exact/69 unavailable/0 mismatch. G3 closure still0/18, no allowlist issued.

- Durable full regression log completed: `py -m pytest -q > reports/current-law-v1/full-regression-latest.log 2>&1` → **4059 passed,5 subtests passed in298.11s**. Later added ND243 scope test separately verified; full-suite count is tied to that run, not inflated.
- ND243 Article79 full quote visually checked physical80; bound only new ND165 Article51(3b), not whole-document replacement. Graph72 source-relative events; validator valid=true/errors=[], admission0.
- Law118 Article7 source review artifact has23 groups; main inspected physical16-22/28. Mixed nested date group20 requires split event representation before import; no blanket early child-restraint date inferred.
- ND24125/25 scopes /112 structured targets mapped. Full OCR bodies remain unverified and excluded from graph; delegated three independent visual quote batches1-8/9-16/17-25 to finish mandatory source review.

- Bound10 main/independently image-reviewed Law118 Article8 full amendment groups. Graph now71 source-relative events, validator valid=true/errors=[], no current-law admission.
- New importer tests executed RED (missing module) then GREEN2/2; focused full source suite57 passed in6.11s. Quote audit27 exact/44 unavailable/0 mismatch; unknown scan status remains non-admitting.
- `nd238-reference-conflict-review.json` compares signed original and official Gazette: both print d at sourceArticle19(6), đ at Article7(2). No official correction identified; only exact disputed insertion is unknown, unrelated work continues.
- Worker capacity failures interrupted Law118 Article7 and ND241 full mapping; resumed narrow tasks without repeating completed Art8/ND238 work. Latest full regression is running with durable log `full-regression-latest.log`; no result claimed until process completes.

- G3 readiness ledger `closure-readiness.json`:18/18 identities have snapshots, **0 closed**, no admission/allowlist. This is a readiness artifact, not an execution STOP or coverage certificate.
- Latest focused checks:55 passed in2.33s. `current_law_closure_ledger` rejects snapshot presence/model flags as legal closure.
- Independent Law118 full-source review rejected four targets in prior Article8(8) navigation ledger; exact corrected scopes retained in `road-law-additional-incoming-independent-review.json`. Original rejected ledger remains for audit.
- ND238 full mapping records51 source clauses/96 target references; detected signed-source d/đ reference inconsistency at Article19(6), currently checking Gazette/correction sources. No silent legal correction/admission.

- Subsequent ND238/ND241 independent operative review: 12 additional events, total **61**, admission remains 0. Main inspected physical pages12-14 and29-31.
- Delayed ND168 device sanction target corrected from Article20(5)(đ) to Article20(5)(l), verified against ND238 physical12; added regression test.
- Latest focused suite after operative binding: **54 passed in 2.26s**. Quote audit:27 exact /34 text unavailable /0 mismatch. Multi-page quotes now require contiguous ordered physical pages.
- Completed earlier source-binding checkpoint committed as `01406f13`; remaining independent amendment mappings continue, not execution completion.
- Graphify AST update completed:17423 nodes/55874 edges/565 communities; SQL AST dependency unavailable (9 SQL files excluded), semantic document graph not refreshed by AST-only command.

- Full suite command: `py -m pytest -q`; result: **4052 passed, 5 subtests passed in 320.67s**.
- Latest generator/quote/source focused suite: **52 passed in 2.64s**, including stable TT30 event IDs, byte-level TT105 equivalence, empty-quote rejection and Road Law early commencement/conditional repeal.
- Regenerated TT30 and TT105 observations: 49 total source-relative events; 0 current-law admissions.
- `py -m tools.eval.audit_current_law_quote_integrity`: 27 exact text-layer matches, 22 text-layer unavailable, 0 mismatches. Unavailable text is not a pass.
- `py tools/eval/validate_current_law_event_graph.py reports/current-law-v1/event-graph-partial-v1.json`: valid=true, errors=[], source coverage gate still not met.
- G2 continues: independent full-clause verification of Law118/ND243 and ND238/ND241 delegated; no Gold or runtime promotion before closure.
- Fee-price catalogue search has not established an access blocker or non-existence. An unlocated decision is recorded as unresolved, not used to invent execution completion.
Baseline commit: `cb8fc6c` (plan), implementation baseline `662041f`.

## G0 — PASS

- Command: `py -m tools.eval.current_law_coverage init` with pinned corpus, reviewed candidate, rebuilt candidate and `baseline-pins.json`.
- Artifact: `g0/baseline-manifest.json`, `g0/document-inventory.jsonl`.
- Counts: 5,612 chunks; 20 physical IDs; 18 canonical identities. Reviewed/rebuilt byte hash identical `9fa3d2bd35cbbda75d71ebc8924a4666d044469b4d54eeeb822d0ac3a88663d3`.
- Focused temporal regression: 151 passed in 13.49 seconds in this execution.
- First collector run failed because table/form chunks omit symbol metadata. Fix does not rewrite corpus or infer legal validity: inherit identity only from a unique nonempty symbol within the exact approved canonical family. Conflicting nonempty symbols and unanchored identities remain rejected.
- Ruling: correct plan typo 20/20 identities to18/18 identities +20/20 physical IDs; cost if wrong: canonical split mapping must be re-reviewed, no legal status is admitted.

## G1 — IN_PROGRESS / promotion blocked

- Primary research: `research-fees.md`, `research-registration.md`; main core sources in `core-source-entries.json`.
- Input schema failure (`sources` vs `entries`, free-form role and symbol IDs) isolated at research→snapshot boundary. Added explicit transport-role mapping and candidate target mapping; original research retained.
- Normalizer RED: missing module; GREEN:4 normalization tests, collector/pdf/normalizer focused suite **33 passed in 1.20 seconds**.
- Snapshot evidence: HTTP200 does not prove document-specific content. Legacy VBPL URLs return the same80001-byte Next.js landing/loading shell. Raw snapshots retained; collector assesses placeholder content and requires independent review.
- Newly discovered missing instruments: Law118/2025/QH15; ND89/2026/ND-CP; TT37/2026/TT-BCA; TT76/2025/TT-BCA partial repeal. These are research candidates, not admitted runtime events.
- Source PDF review: ND89 physicalp14 includes Article26(1)/(2) start/ND166 expiry and Article25(4) preserved pre-start dossier application; Law118 physicalp28 includes Article11 general start and exception targeting pointa clause20 Article7.
- Independent9router PDF reviewer queued, raw results retained. No current-applicability Gold authored before chain closure.
- Full regression after this checkpoint: **4,030 passed, 5 subtests passed in 345.43 seconds** (`tmp/current-law-full-pytest.log`).
- Ruling: remain in existing approved WIP branch with scoped paths; unrelated dirty work is preserved. Moving partly completed artifacts to a new worktree would lose local pinned corpus/PDF inputs; cost if wrong: broader dirty baseline is not a clean release.
- Workers encountered provider usage limit during follow-up investigations. Main continues local integration; no claim that interrupted source investigations completed.

## Locked next actions

1. Finish snapshot normalization/merge and generate coverage matrix for18 identities.
2. Independently verify original new instruments and exact target scope; do not admit a whole-document active status from a portal label.
3. Resolve new VBPL public navigation/history or use issuer + Công báo as approved alternatives. Resolve TT40 maximum-price dependency and upstream price-law scope.
4. Only after reviewed G2/G3 closure create current-law Gold60; retain fail-closed source-relative adapter meanwhile.

## G1 checkpoint update — 2026-10-13

- Merged `snapshots-core/source-snapshots-manifest.json` and
  `snapshots-research/source-snapshots-manifest.json` with raw-byte/hash
  verification. Artifact: `snapshots-merged-20261013-025525/source-snapshots-manifest.json`.
- Rendered merged review matrix:
  `snapshots-merged-20261013-025525/coverage-matrix.html`.
- Merge result: 61 sources, 18 canonical identities, 0 transport errors.
- Content assessment: 11 PDF byte payloads unreviewed; 50 HTML payloads
  unverified; 21 are the known SPA/loading placeholder. The merged artifact
  therefore remains `STOP_NOT_MET_SOURCE_COVERAGE`.
- CLI merge output was fixed to emit an ASCII-safe summary on Windows instead
  of serializing the full Vietnamese manifest to CP1252. The rerun exited 0.
- Summary artifact: `snapshots-merged-20261013-025525/g1-merge-summary.json`.

### G1 mapping correction

- The first merge exposed an identity-boundary error: Law 118/2025/QH15 and
  NĐ 89/2026/NĐ-CP had been labeled as the older corpus identities Law
  36/2024/QH15 and NĐ 166/2024/NĐ-CP. This was corrected at the source-entry
  boundary. They are now independent candidate identities with explicit
  targets to the older instruments.
- Re-collected corrected core sources (15 entries) and merged them with the
  research snapshot. Corrected artifacts:
  `snapshots-merged-corrected-20261013-025811/source-snapshots-manifest.json`,
  `snapshots-merged-corrected-20261013-025811/coverage-matrix.html`, and
  `snapshots-merged-corrected-20261013-025811/g1-corrected-merge-summary.json`.
- Corrected merge: 61 sources, 0 transport errors, 18 inventory identities
  plus 10 explicit candidate identities. Gate remains
  `STOP_NOT_MET_SOURCE_COVERAGE` because source content and provision-level
  relation review are still incomplete.

### G1 PDF review checkpoint — 2026-10-13

- Generated a hash-bound review page plan for 9 remaining PDF sources: 58
  rendered pages under `pdf-review-next/`. OCR is navigation-only and cannot
  admit a legal event.
- Review ledger now records 9 source-relative reviewed documents (Law118, NĐ89,
  TT79, TT51, TT37, TT238, TT11, TT40 and TT59), plus 2 non-operative
  materials excluded from event admission (the VBHN container and a 2026
  consultation response).
- Four fee source observations were visually adjudicated with exact physical
  pages, quotes and source hashes. Artifact:
  `pdf-review-next/fee-pdf-adjudication.json`.
- Artifact: `pdf-review-next/source-review-ledger.json`; page selection:
  `pdf-review-next/review-page-plan.json`; navigation extraction:
  `pdf-review-next/navigation-text.json`.
- Gate remains `G1_PARTIAL_SOURCE_REVIEW_ONLY`; no current-law event has been
  admitted from OCR-only text.

## G2 checkpoint — partial event graph

- Built `event-graph-partial-v1.json` from 10 source-bound observations with
  official URL, SHA-256, physical page and quote: Law118 (2), NĐ89 (4), TT238
  (1), TT11 (1), TT40 (1), TT59 (1).
- Added deterministic validator
  `tools/eval/validate_current_law_event_graph.py` and regression tests;
  combined focused suite is **36 passed**.
- Validator rejects missing quote/page/hash, duplicate event IDs, invalid
  review status, and any attempt to assert `coverage_complete` or
  `current_law_certified` during G2.
- Four unresolved relation groups remain in the graph: TT238–TT55–VBHN chain,
  TT40 maximum-price/upstream dependency, incoming/outgoing history for all
  18 identities, and TT79/TT51/TT37 provision-level closure.
- Gate: `G2_PARTIAL_EVENT_GRAPH`; promotion remains
  `STOP_NOT_MET_SOURCE_COVERAGE`.

## G2 relation update - TT55 chain

- Followed the official Gazette download stream to the operative TT55 PDF.
- Hash-bound PDF: `relation-sources/tt55-operative.pdf`, SHA-256
  `53e2fcf5c466ab98d4507ef4d3e5f300516d61a0ecddc5726cf98a74ab9ed11c`.
- Visual review of physical page 2 confirms Article 1 modifies TT238 Article 3,
  Article 2 replaces the TT238 fee table, and Article 3(1) starts TT55 on
  2022-10-08.
- The event graph now contains this reviewed TT55 -> TT238 relation; later
  post-2022 relations remain unresolved.

G1 is not promoted by this checkpoint. Next work is source-content and
relation review for the newly discovered instruments and the TT238–TT55–TT40
fee chain; no runtime current-law event is admitted from this merge alone.

## G2 relation update - TT79 registration chain

### Autonomous continuation checkpoint

### Source-fidelity and missing-identity checkpoint

- Collected 21 new official URLs: 0 transport errors. Merged only original
  snapshot manifests (nested merged archives intentionally fail containment
  validation). `snapshots-all-identities-manifest.json`: 82 sources with source
  presence for 18/18 inventory identities, not 18/18 closed coverage dossiers.
- Review UI: `coverage-all-identities.html`. All current-law admission remains
  disabled; no live BE/FE or pinned corpus changes.
- TT30 operative page 35 independently reviewed: TT47 repeal plus conditional
  survival of already issued certificates/stamps. Five source-relative events.
- TT105 remote signed bytes and TT13 Gazette bytes match the local originals.
  Rejected worker quotes retained in `tt65-incoming-review-fail.json`; corrected
  quotes preserve the automobile-only subject and deferred 2027 edition.
- Registration quote audit repaired omitted text and removed omnibus TT51
  false form-replacement wording. The retained TT51 event now covers Appendix02
  only; other changes are explicitly still unresolved, not silently admitted.
- ND89 shortened quotes restored to exact wording. TT238 start observation
  narrowed to commencement; predecessor replacement needs its own event.
- `quote-integrity-audit.json`: 49 events, 27 exact text-layer matches,
  22 scan/text-unavailable cases, 0 text-layer mismatches. A scan unknown is not
  an automatic pass; these source-relative events still have 0 admission.
- Law35 physical69 reviewed by main and independent reviewer: separate early
  start, conditional old-law repeal, two highway transitions.
- Latest focused regression: 48 passed in 2.23 seconds; temporal regression
  remains 151 passed in 11.64 seconds for this execution.
- Additional source-scope artifacts: `tt13-outgoing-inventory.json`,
  `nd238-nd241-scope-review.json`, `road-law-additional-incoming-review.json`.
  Navigation headings are not claimed as fully reviewed provision closure.
- Fee maximum-price dependency: 12 official discovery queries did not locate
  an enacted decision; direct catalogue navigation is being checked before any
  execution STOP. Search silence is not proof of non-enactment.

- TT13 Article 12: extracted all 12 clauses from physical pages 26-28 and
  checked effective date on page 29. Independent visual review accepted 12/12.
- Removed Gazette header contamination; added regression rejection of page
  furniture. TT76 partial repeal also independently accepted.
- Added explicit canonical joins without changing original source labels.
  Event graph now contains 34 source-relative observations; admission stays 0.
- Focused source/identity regression: 43 passed in 1.64 seconds. Temporal
  regression: 151 passed in 11.64 seconds. No live/runtime/corpus pin changes.
- Audit found eight identities previously absent from snapshot sources;
  `research-missing-core.md`, `research-missing-secondary.md` and
  `missing-identity-source-entries.json` now record 21 official source URLs.
- New TT24/TT30 incoming candidates for TT47 and ND243 for ND165 require
  review. A promotion STOP label is not an execution STOP: source alternatives
  remain available and the plan continues.

### Follow-up source audit

- Corrected the two TT79 transition quotes to exact wording after visual
  reinspection of physical page 35; the original paraphrases remain in Git history.
- Downloaded TT76 operative Gazette PDF (44 physical pages), SHA-256
  `c11309ed281098f64c1d7a4a685fa20e8bc7131aaec82f4131fd06753e0c1835`.
- Physical page 34 (printed Gazette page 35) names only TT13 Article 3 in
  Article 28(2)(b). Added a pending-independent-review event; no whole-TT13
  repeal and no effect on Article 12 is inferred. VBPL web access returned 403;
  Gazette download succeeded through local curl despite web-fetch 502.
- Independent review and TT13 Article 12 source binding remain required.

- Added two source-relative transition events from physical page 35 of the
  signed TT79 PDF: Article 39(6) keeps old series/forms through 2025-12-31;
  Article 39(7) keeps transport-sector specialized certificates/plates through
  2026-12-31.
- The event graph now has **21 events**. Validator result: `valid=true`,
  `errors=[]`, `admitted_event_count=0`, gate
  `STOP_NOT_MET_SOURCE_COVERAGE`.
- Focused regression after this update: **39 passed in 1.26 seconds**.
- These are source-relative observations only; they do not close TT79 incoming
  history, TT13/TT76 repeal scope, or the fee-law dependency chain.

Live BE/FE, corpus pins and temporal runtime are unchanged. G4–G7 are NOT_RUN, not passed.

### Checkpoint 2026-10-13 — supplemental package encoding and mapping revalidation

- Verified `tt30-supplemental-witness-package.json` with Python UTF-8 decoding and
  Unicode-escape comparison. Both title fields are correctly encoded; the earlier
  mojibake note was a display/decoding false positive. Article text, source PDF SHA
  and package bytes remain unchanged.
- Added `tt30-supplemental-encoding-adjudication.json` as the correction record.
- Rebuilt the non-admitted candidate mapping so its independent-review SHA is current.
- Package validator: **valid=true**, 2 chunks, source SHA
  `e27ee19d327979354ece0e8d4205f0149bc5118d034038894fd1527b9dc9027a`.
- Focused package/mapping/runtime regression: **27 passed in 2.94 seconds**.
- G3 remains `NOT_READY_FOR_PINNED_CORPUS`; no runtime or pinned-corpus change.
- Next checkpoint: bounded release review and explicit boundary evidence. If source
  closure remains incomplete, retain `STOP_NOT_MET_SOURCE_COVERAGE` and do not run G4.

### Checkpoint C2.1 — TT30 mapping integrity

- Strengthened candidate mapping with package `content_hash` and the independent
  review's normalized hash; mapping still carries `admitted=false`.
- Added `tools/eval/verify_tt30_mapping_integrity.py` and ran it against the real
  package, review and mapping. Result: **valid=true, 2 mappings, 0 errors**.
- Stored the evidence in `tt30-mapping-integrity-review.json`.
- Focused regression after the mapping change: **27 passed in 3.00 seconds**.
- C2.1 PASS. G3 remains `NOT_READY_FOR_PINNED_CORPUS` because source closure and
  production boundary evidence are still separate gates.

### Checkpoint C2 — proof reconciliation

- Created `tt30-g3-proof-reconciliation.json` from the five G3 proof items and
  their actual reports.
- TT73 is satisfied source-relatively; generic/omnibus and higher-level evidence
  are finite partial reviews; TT74 remains a bounded search gap; production
  boundary mapping remains open for C4.
- Decision: **C2_PARTIAL_BOUNDED_SCOPE**. No universal current-law conclusion,
  corpus admission or Gold run is authorized by this checkpoint.
- Next locked action: one finite official alternative lookup for TT74, then the
  eight-requirement production boundary matrix.

### Checkpoint C3 — finite TT74 identity lookup

- Official search identified `74/2026/VBHN-TT-BXD` (a consolidated instrument on
  speed and safe distance), while no exact `74/2026/TT-BXD` instrument was
  confirmed in the bounded lookup. This corrects the identity gap without using
  numeric-continuity inference.
- Evidence and URLs are recorded in `tt30-scoped-coverage-dossier.json`.
- C3 result: **SOURCE_OPEN_BOUNDED_IDENTITY_GAP**; no Article31 relation was
  admitted and `current_law_admitted=false` remains unchanged.
- Next checkpoint: C4 production boundary matrix.

### Checkpoint C4 — production boundary matrix

- Executed the existing adapter/integration suite: **27 passed in 3.00 seconds**.
- Mapped all eight requirements in `tt30-production-boundary-matrix.json`.
- Every focused safety property passes in synthetic/source-relative fixtures;
  however, the suite does not provide live TT30 production-composition evidence.
- Added `tests/test_tt30_production_boundary.py`, composing the real TT30 witness
  package with `ProductionRuntime`, `RuntimeRetriever` and `TemporalRuntimeAdapter`.
- Eight boundary cases executed: **8/8 passed, wrong_accept=0, provider_calls=7**.
- Evidence: `tt30-production-boundary-execution.json`.
- C4 is now **C4_PASS_LOCAL_PRODUCTION_COMPOSITION**; live deployment and
  whole-document current-law closure remain separate gates.

### Checkpoint C5 — G3 reassessment

- Created `tt30-g3-scoped-certificate-assessment-v2.json`.
- Source-relative witness, mapping integrity and local production composition all
  pass; exact TT74 identity remains an explicitly bounded unknown and whole-TT30
  current-law closure is not proven.
- Decision: **SOURCE_RELATIVE_SCOPED_PASS_NO_CURRENT_LAW_CERTIFICATE**.
- G4 current-law Gold remains blocked. The next permitted work is a candidate
  scoped release manifest with UI/runtime scope labeling, without changing the
  pinned production corpus.

### Checkpoint C4-RUNTIME-ARTICLE31-OPTIN — 2026-10-14

- Audited the first boundary artifact: three cases had been counted as safety
  fallbacks rather than real Article31 implementation.
- Added the opt-in Article31 source-relative path and reran the natural-language
  missing-expiry, adverse-condition and follow-up cases.
- Final focused regression: **52 passed in 2.93 seconds**; truthful requirements
  **8/8**, wrong_accept **0**.
- Candidate manifest is review-only; pinned corpus and current-law admission stay
  unchanged because whole-document history closure is still unproven.

### Checkpoint C6 — candidate local acceptance

- Full repository regression: **4135 passed + 5 subtests in 365.26 seconds**.
- Focused temporal/Article31 regression: **52 passed in 3.78 seconds**.
- Package validator and mapping-integrity verifier both remain valid; boundary
  execution is 8/8 with wrong_accept=0.
- Candidate acceptance artifact: `tt30-candidate-release-acceptance.json`.
- C6: **CANDIDATE_LOCAL_PASS_REVIEW_ONLY**. No production corpus mutation,
  live deployment or whole-current-law claim is made.

### Checkpoint C7 — source-relative smoke

- Ran `run_tt30_transition_experiment.py` against the reviewed TT30 source
  witness: **21/21 predicate cases passed**, gate `SOURCE_RELATIVE_PREDICATE_PASS`.
- Frontend scope label, candidate release manifest and smoke artifact now agree:
  this is a limited source-relative demo candidate, not a current-law release.
