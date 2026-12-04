# Identity-corrected retrieval iteration v1 — frozen before execution

Prior E1/E2 iteration closed at495/500 attempts. This is a NEW zero-provider
retrieval/identity experiment, not a reset of that budget. Live stays unchanged.

## Inputs and candidate limit

One PDF-attested TT65 heading/split derivative of5612-row corpus; original retained.
One source-attested ND168 Gold target correction; original question/ID/facts/split
retained. Publish hashes, exact diffs and migration provenance before benchmarking.
Original fresh result files and clean immutable snapshot must not be overwritten.
No global clause alias, no invented historical TT65 serial0028.

## Retrieval experiment

Run BOTH routes langgraph_scenario_candidate and bm25_safe_router on the SAME
corrected corpus and corrected Gold edition, all90 IDs and87answerable cases.
For each route measure reranker OFF and ON; model6e40bc00744e654b3b2fb9aa83200f35c82d548bfc8ffc510d69d453482e0052,
Top50 candidates→Top20, batch4,threads4,5000ms fallback budget. Original query only;
no Gold targets in retrieval input, no per-case route selection or best-of splicing.
Source packs include all90 queries, admitted original candidate rows and body SHA.

Re-score previous frozen rankings under the corrected Gold edition separately to
show dataset-label effects without asserting retrieval improved. New corpus/body
split can change ranks; report its effect separately from Gold label correction.
This is inspected development regression, NOT unseen holdout or full production.

## Gates and accounting

Report exact/stable Recall10/20,MRR10,nDCG10,all-hit10/20, candidate50 coverage,
fallback count and latency. Existing gates remain Recall20>=99%,all-hit10>=90%,
MRR/nDCG no drop. Gate failure means no promotion, not score/label tuning.
All planned cases remain counted; incomplete run is incomplete, not filtered pass.
Provider/generation calls=0; no retries of completed jobs, no serving config edits.
Follow-up model experiments need their own bounded frozen protocol and full-flow
intake controls. Prior six support-contract failures audited read-only here.

## Limits

Source attestation confirms locations, not legal effective-date validity. No live
answer quality, conversational context or session/load certification from retrieval.
Promote neither corpus nor Gold into live until regression and independent review.
