# RF13.2 Rollout Execution Plan

1. Verify owner approval and rollout window.
2. Apply the frozen flag matrix to limited-scope eligible traffic.
3. Verify the config fingerprint before enabling candidate traffic.
4. Start the observation window and record candidate/control split.
5. Scan redaction on every batch and monitor hard safety metrics.
6. Roll back immediately if a hard safety threshold is exceeded.
