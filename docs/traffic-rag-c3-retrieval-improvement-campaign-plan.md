# C3 Retrieval Root-Cause + External Baselines Campaign

Date: 2026-06-27

## 1. Campaign objective

Improve retrieval quality after C1 failed the valid H2 official gate.

C3 is a new research campaign. It does not reopen or retune the completed H1/H2
campaign. H1 frozen holdout must not be used for candidate tuning.

## 2. Current baseline

Valid H2 official result:

- Candidate: `calibrated_doc_guard`
- Control: `bm25_safe_router`
- Decision: `keep_frozen_control`
- Failed checks:
  - `zero_regression_vs_control = false`
  - `chunk_recall_gte_control = false`
- H2 failure cases:
  - `H1-B008`
  - `H1-B036`

Default runtime stays on frozen control.

## 3. Scope

In scope:

- Root-cause analysis of H2 failures without tuning on H1.
- Dev/validation experiments for retrieval candidates.
- Internal candidates:
  - BM25 variants
  - deterministic query expansion
  - same-article/context expansion with strict budget
  - local heuristic rerank over top-50
  - graph/validity research variants
  - embedding/vector baselines already available in the repo
- External-style baselines that do not require adding unapproved runtime
  dependencies in this campaign.

Out of scope:

- Re-running official H2 on the same H1 holdout.
- Promoting C1 despite H2 failure.
- Reopening C2.
- Graph runtime integration.
- Production default switch.

## 4. Split discipline

Allowed for research/tuning:

- `evals/gold/dev.yaml`
- `evals/gold/validation.yaml`
- historical diagnostics and H2 failure output for root-cause only

Forbidden for tuning:

- `evals/gold/h1/holdout-frozen.yaml`
- any official H2 per-case labels, except the already-known failure IDs used
  only to explain the prior failure.

Future promotion requires a fresh protocol and fresh/independent holdout.

## 5. Candidate families

### C3-A — Root-cause diagnostics

Purpose: classify failure mode before changing retrieval.

Checks:

- Control vs C1 matched chunks.
- Expected chunks rank under full BM25 rank-depth 50.
- Whether missing evidence is:
  - outside rank-depth;
  - inside rank-depth but below top-k;
  - in correct document but wrong article;
  - filtered/routed out;
  - adjacent same-article chunk;
  - corpus/chunking granularity issue.

Artifact:

- `data/laws/eval/research/c3_retrieval_improvement/root_cause_report.md`

### C3-B — Internal deterministic candidates

Candidate set:

- `bm25_baseline`
- `bm25_query_expansion`
- `bm25_rrf_original_expanded`
- `bm25_filter_rrf_full`
- `bm25_safe_router`
- `phase4_targeted_rerank` variants
- `phase5_graph_validity` variants

Gate for research shortlist:

- zero pass-to-fail regression vs `bm25_safe_router` on dev/validation;
- chunk recall >= control;
- supporting doc recall >= control;
- MRR >= control;
- P95 latency <= 100 ms, or explicitly marked offline-only if slower;
- deterministic output.

### C3-C — External-style baselines

External-style means the experiment may use available local libraries or
repo-provided vector code, but must be wrapped as a benchmark candidate.

Candidate examples:

- char/word TF-IDF vector retrieval;
- BM25 + local vector RRF hybrid;
- E5/vector baseline only if model/cache is already available locally;
- Lucene/OpenSearch-style analyzer only if dependency is already installed or
  approved in a separate dependency campaign.

Gate is the same as C3-B. If dependency installation is required, stop and open
a dependency proposal instead of silently changing the environment.

## 6. Required artifacts

- `c3-campaign-plan.yaml`
- `root_cause_report.md`
- `internal_ablation/`
- `targeted_rerank/`
- `graph_validity/`
- `external_baselines/`
- `c3_summary.md`
- `c3_decision.md`

## 7. Decision states

Allowed final decisions:

- `c3_shortlist_candidate`
- `c3_no_candidate`
- `c3_dependency_proposal_required`
- `c3_invalid_run`

No C3 result may change runtime default directly.

## 8. Next campaign if C3 succeeds

If C3 finds a shortlist candidate on dev/validation:

1. Freeze candidate config.
2. Create a new final retrieval protocol.
3. Use a fresh holdout or independent locked holdout, not the already-opened H1
   official holdout.
4. Only after that, reopen an answer gate.
