# Per-obligation evidence-bound candidate protocol

Frozen before candidate generation. Exactly90 original questions, same K Top20
sources and independently extracted ledger90; no Gold, baseline answer or model
review verdict enters generation. Candidate has one typed unit per obligation,
exact-source quotation bindings, deterministic citation array and plain paragraph
renderer. Do not merge source metadata into body quote spans or change source IDs.

Max270 new attempts:90 generation,up to90 support and90 completeness. Antigravity
gemini-3.7-flash-medium,3072 output tokens,60s timeout,0 retry/repair. This experiment
does NOT exercise the optional one-repair policy; freeze repair separately only
after measuring first-pass errors. Diagnosis179 accounted separately, not hidden.

Malformed/truncated/unknown-ID/omitted-intent outputs fail contract and remain in
denominator90. Semantic review cannot override hard verifier. Exact quote matching
is provenance only; reviewers check actors/conditions/quantities/negation/scope.

The comparison baseline is the frozen earlier K generation, not a new simultaneous
randomized sample. Same provider/model but no seed guarantee. Observed differences
cannot all be attributed causally to this policy. This is inspected pending Gold,
not holdout. Keep baseline original scores alongside candidate, no label edits.

Criteria for continuing: fact>=85%,canonical citation recall>=90%,precision>=85%,
no answerable-refusal increase; report exact IDs,90-stage errors,independent
completeness,hard verifier and advisory support separately. Guard/schema failure
or incomplete review blocks deploy even when heuristic metrics pass. No legality,
release or live latency claims from components. CPU/query encoding/load separate.
