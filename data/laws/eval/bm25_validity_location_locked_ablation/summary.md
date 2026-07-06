# BM25 validity location-locked ablation

| Variant | R@1 | R@5 | R@10 | MRR@10 | Wrong top-1 | Pass-to-fail | Validity reg | P95 ratio | P99 ratio | Warm P95 ratio | Warm P99 ratio |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `bm25_safe_router` | 0.473 | 0.743 | 0.829 | 0.587 | 78 | 0 | 0 | 1.000 | 1.000 | 1.000 | 1.000 |
| `bm25_validity_candidate` | 0.221 | 0.338 | 0.374 | 0.275 | 135 | 107 | 0 | 2.132 | 2.498 | 2.095 | 1.943 |
| `bm25_validity_location_locked_candidate` | 0.811 | 0.937 | 0.973 | 0.866 | 0 | 0 | 0 | 1.028 | 1.198 | 1.001 | 1.178 |
