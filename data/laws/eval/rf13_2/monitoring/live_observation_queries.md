# RF13.2 Live Observation Queries

- Aggregate hard safety counters by config fingerprint and observation batch.
- Compare candidate/control counts and p95/p99 latency for eligible intents only.
- Verify RF11 audit pass rate and source verdict correctness by allowed intent.
- Stop and run rollback commands when any hard safety counter is above zero.

Only hashed identifiers and the approved metadata schema may be queried.
