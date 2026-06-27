# R45 Round 0 Summary

- Cases: `87` (dev + validation only)
- Production control: `bm25_safe_router`
- Research reference: `bm25_baseline`
- Environment: `local-unverified`
- Production-equivalent verified: `False`
- Decision: `round_0_complete`

## Canonical Controls

| Variant | All R@10 | Chunk R@10 | Doc R@10 | MRR@10 | Avg ms | P95 ms |
|---|---:|---:|---:|---:|---:|---:|
| `bm25_safe_router` | 0.655 | 0.711 | 0.828 | 0.616 | 15.300 | 53.675 |
| `bm25_baseline` | 0.736 | 0.803 | 0.977 | 0.666 | 45.707 | 68.908 |

## Preconditions

- Legacy test was not loaded.
- Input hashes and environment fingerprint are in `run_manifest.json`.
- Promotion remains blocked until a fresh holdout is created and locked.
