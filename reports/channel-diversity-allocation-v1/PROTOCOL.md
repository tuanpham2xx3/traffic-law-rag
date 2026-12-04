# Channel diversity allocation v1 — frozen before scores

Prior dense E/F experiment is closed and not promoted. Its2:1/k60/cap50 fusion
admitted NO dense-only chunk in all90cases: lowest lexical-only score2/110 is
greater than highest dense-only1/61. This general policy problem, not Gold target
IDs, motivates a new bounded experiment. Existing E/F results remain unchanged.

Provider calls0; new E5 encoding calls0. Reuse ONLY fresh verified5613/90 dense
cache from dense-channel-allocation-v1, preencode SHA
7fdea8922c786eaecdd2183425ae7137e5898bcae64feef4a8e017451def7c25,
passage vector SHA922ec0e7f2fbe8378b9e2723d173f2456b28ab887f815ec1e3b33e668a7a2f73,
query vector SHA555b09de9f5d332c96d9208b07148a42af7fd1fa42e88ed3dcf672f2dbedc5ce.
Same corpus, pending Gold edition,90queries/87answerable/3refusals; unchanged
actual live reranker, batch4/threads4/max384,5000msfallback. No serving changes.

## Exactly two prospective policies

Matched baseline original BM25-safe Top50 → original-query ONNX Top20.
G: lexical and dense Top50, EQUAL-weight RRF1:1/k60, cap50; deterministic ties
original raw rank, ordered channel/rank, exactID. No structural expansion.
H: retain first40 lexical candidates unchanged; add first10 unique dense-only IDs
absent from the FULL lexical Top50, then fill unused slots with remaining lexical
IDs up to50. If fewer sources exist, return the smaller valid pool. No additional
dense-only fill beyond10 and no structural expansion. Preserve lexical raw order
then novel dense order; original-query same ONNX ranks all candidates → Top20.

Duplicate IDs get one score per channel; conflicting bodies/metadata are errors.
No query-specific weights, Gold target routing, best-of, extra source lookup or
admission outside the two full retrieved channels. Log actual novelty per case,
full channel lists, selected pool and exact allocation provenance. Novelty is NOT
semantic relevance, temporal validity, sufficient evidence or legal accuracy.

## Unchanged gates and reporting

Canonical Recall20>=99%, all-hit10>=90%, MRR10/nDCG10 no drop vs matched baseline,
zero rerankerfallback. Exact AND canonical metrics, pool50 coverage, all90source
packs, baseline rank parity, sources/cache/code/model hashes independently replay.
No threshold/label changes and no automatic promotion. If both fail, close this
bounded phase and diagnose representation/reranker ties or missingcandidate causes
from evidence. Do not silently run more policies or pick best results per question.
Report inspected-dev/validation and512truncation limits; timings exclude offline
E5 encode and are not live chatbot latency. CPU profile attempt1 failed and remains
separate; no actualDaytona E5 memory/concurrency claim.
