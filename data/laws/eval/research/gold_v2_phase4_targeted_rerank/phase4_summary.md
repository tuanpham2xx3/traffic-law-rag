# Phase 4 targeted rerank summary

- Gold cases: `105`
- Phase 4 candidates: `6`
- Top-k: `10`
- Candidate-k: `50`
- Best overall variant: `bm25_top50_no_rerank`
- Best candidate variant: `phrase_overlap_rerank`
- Phase 4 gate passed: `False`

## Overall

| Variant | All R@10 | Chunk R@10 | Doc R@10 | MRR@10 | Avg ms | P95 ms |
|---|---:|---:|---:|---:|---:|---:|
| `bm25_baseline` | 0.752 | 0.808 | 0.971 | 0.673 | 74.092 | 141.230 |
| `bm25_top50_no_rerank` | 0.752 | 0.808 | 0.971 | 0.673 | 54.230 | 78.336 |
| `lexical_overlap_rerank` | 0.590 | 0.660 | 0.924 | 0.413 | 94.777 | 138.955 |
| `phrase_overlap_rerank` | 0.724 | 0.786 | 0.976 | 0.655 | 176.003 | 301.999 |
| `location_field_boost_rerank` | 0.638 | 0.717 | 0.943 | 0.501 | 113.538 | 169.837 |
| `hybrid_lexical_location_rerank` | 0.657 | 0.735 | 0.962 | 0.558 | 182.517 | 287.922 |

## Phase 4 Candidate Subset

| Variant | Cases | All R@10 | Chunk R@10 | Doc R@10 | MRR@10 |
|---|---:|---:|---:|---:|---:|
| `bm25_baseline` | 6 | 0.000 | 0.000 | 0.833 | 0.000 |
| `bm25_top50_no_rerank` | 6 | 0.000 | 0.000 | 0.833 | 0.000 |
| `lexical_overlap_rerank` | 6 | 0.333 | 0.333 | 0.833 | 0.067 |
| `phrase_overlap_rerank` | 6 | 0.667 | 0.667 | 1.000 | 0.292 |
| `location_field_boost_rerank` | 6 | 0.500 | 0.500 | 0.833 | 0.079 |
| `hybrid_lexical_location_rerank` | 6 | 0.500 | 0.500 | 0.833 | 0.264 |
