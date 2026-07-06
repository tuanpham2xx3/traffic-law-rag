# BM25 validity location-locked ablation

| Variant | R@1 | R@5 | R@10 | MRR@10 | Wrong top-1 | Pass-to-fail | Validity reg | P95 ratio | P99 ratio |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `bm25_safe_router` | 0.473 | 0.743 | 0.829 | 0.587 | 78 | 0 | 0 | 1.000 | 1.000 |
| `bm25_validity_candidate` | 0.221 | 0.338 | 0.374 | 0.272 | 135 | 107 | 0 | 2.279 | 1.923 |
| `bm25_validity_location_locked_candidate` | 0.833 | 0.928 | 0.959 | 0.874 | 0 | 0 | 0 | 0.997 | 1.376 |
