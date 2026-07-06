# Traffic-RAG hybrid retrieval design

Status: design-only, not implemented.

This document captures the post-BM25 design guardrails. It does not promote hybrid retrieval, does not change runtime defaults, and does not enable vector retrieval.

## Preconditions

Hybrid retrieval can be implemented only after these gates remain green:

- Exact citation lookup has no wrong top-1 citation on the canonical-location eval set.
- BM25 validity candidate smoke passes on the release corpus.
- RAG answer hygiene passes through `ProductionRuntime.answer()`.
- Rollback remains `bm25_safe_router`.

Current design baseline:

```text
BM25 top 50
Vector top 50
Merge candidates
Rerank by citation/location/metadata
Final top 10
```

## Invariants

- Vector results must never override an exact citation hard match.
- If an exact citation parser activates and finds a unique hard match, semantic retrieval is either skipped or constrained to candidates compatible with that location.
- Ambiguous exact citations fail closed instead of guessing.
- Future-effective and conditional-effective chunks must be ranked according to `query_date`.
- Natural-scenario recall can improve hybrid ranking, but it cannot compensate for P0 exact-citation or validity regressions.
- Runtime answer safety remains enforced by `ProductionRuntime.answer()` and source verification after retrieval.

## Candidate Merge

The hybrid retriever should produce a candidate set with stable provenance:

```json
{
  "retriever_variant": "hybrid_candidate",
  "bm25_candidate_count": 50,
  "vector_candidate_count": 50,
  "merged_candidate_count": 0,
  "query_sha256": "<sha256>",
  "filters": {
    "query_strategy": "hybrid_location_guarded",
    "query_date": "YYYY-MM-DD"
  }
}
```

Raw query text, prompt text, vector payloads, and provider payloads must not be written to artifacts.

## Rerank Order

1. Exact citation/location hard match.
2. Amendment mapping relation match.
3. Validity metadata match for query date.
4. BM25 lexical score.
5. Vector semantic score.
6. Tie-break by source verification readiness and stable chunk id.

## Negative Tests

Minimum hybrid gate cases:

- Citation does not exist.
- Citation is ambiguous across multiple candidates.
- Exact citation has a BM25 match and a semantically tempting vector distractor.
- Query before effective date.
- Query after repeal/replacement date.
- Conditional effective date.
- Future-effective amendment distractor.
- Natural scenario where vector improves recall without changing exact-citation decisions.
- Provider answer with valid citation but unsupported monetary claim.

## Gate Outputs

Planned artifacts:

```text
data/laws/eval/hybrid_retrieval_gate/report.json
data/laws/eval/hybrid_retrieval_gate/runs.jsonl
data/laws/eval/hybrid_retrieval_gate/summary.md
data/laws/eval/hybrid_retrieval_gate/decision.md
```

Planned decisions:

```text
hybrid_design_only
hybrid_candidate_pass
hybrid_candidate_blocked
```

Until a future implementation gate passes, the only valid status for this phase is `hybrid_design_only`.
