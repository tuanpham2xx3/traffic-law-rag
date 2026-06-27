# Traffic RAG campaign completion status

Date: 2026-06-27

## H1 — Fresh locked holdout

Status: `complete / frozen`

- Gold Owner approval: `30/30`
- Final replacement: `H1-B033v4`
- Rejected/superseded:
  - `H1-B033v2`: novelty collision with historical expressway transition intent
  - `H1-B033v3`: out-of-scope after railway / NĐ81 context
- Canonical holdout: `evals/gold/h1/holdout-frozen.yaml`
- H1 QA: `pass`

## H2 — Final Retrieval Gate

Status: `complete / keep_frozen_control`

- Valid official run: `data/laws/eval/research/h2_final_retrieval_gate/official_after_h1_freeze/`
- Candidate: `calibrated_doc_guard`
- Control: `bm25_safe_router`
- Decision: `keep_frozen_control`
- Passed:
  - SLA
  - determinism
  - no missing case
  - no empty result
  - doc recall not lower
  - MRR not lower
- Failed:
  - zero regression vs control
  - chunk recall >= control
- Regression/recall-loss cases:
  - `H1-B008`
  - `H1-B036`

Conclusion: C1 is not promoted beyond research candidate.

## A1 — Answer Gate for C1

Status: `blocked_by_H2`

Reason: A1 only opens if C1 passes H2. Because H2 official decision is
`keep_frozen_control`, C1 must not be connected to answer generation as a
promotion/default candidate in this campaign.

Permitted future work: open a separate generation or retrieval-fix campaign
with a fresh protocol. Do not tune against the frozen H1 holdout.

## R1 — Runtime Integration

Status: `blocked_by_H2`

Reason: runtime default switch or API/app integration for C1 requires passing
both retrieval and answer gates. H2 did not pass, so rollback/default remains
the frozen control path.

Permitted future work: keep BM25 rollback path; only add C1 runtime flag in a
separate experimental/shadow-only campaign if explicitly scoped.

## P5 — Typed Legal-Edge Benchmark

Status: `complete / not_promoted`

- Output: `data/laws/eval/research/typed_legal_edge_benchmark_after_h2/`
- Edge gold seed: `evals/gold/p5/typed-legal-edge-gold.yaml`
- Typed-edge seed relation count: `36`
- Seed edge support check: `0` missing citations
- Best candidate variant: `routed_article_budget2`
- Phase 5 candidate subset: `9`
- Decision: `phase5_not_promoted`
- Gate failures:
  - candidate subset chunk recall gain was negative
  - zero new regressions failed
  - no newly fixed cases
  - overall recall/MRR did not stay non-lower

Conclusion: graph/typed-edge retrieval stays research evidence only. Do not
open graph-runtime integration from this result.

## Final campaign posture

- Production/default retrieval remains `bm25_safe_router` / frozen control.
- `calibrated_doc_guard` remains a research candidate, not default runtime.
- C2 remains closed and unused.
- P5 graph retrieval remains research-only and not promoted.
