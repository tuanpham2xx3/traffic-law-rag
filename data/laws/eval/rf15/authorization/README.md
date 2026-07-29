# RF15 canary authorization evidence

This directory is intentionally empty of approvals. RF15 canary remains
fail-closed until three independently produced, content-free JSON artifacts
are placed here:

1. `rf15-holdout-decision.json`
2. `rf15-rollback-drill.json`
3. `rf15-canary-approval.json`

Run:

```powershell
py -3 -m traffic_eval.gates.rf15_release_preflight
```

The command reports `canary_authorized=true` only when:

- the sealed holdout has at least 100 cases, exactly one official run, no
  failures, no cross-profile/cross-leaf citations and no provider call from a
  policy-terminal leaf;
- the rollback drill reaches `bm25_safe_router` within 300 seconds and verifies
  the safe route, exact route and demo history;
- all three artifacts bind the same full 40-character `candidate_git_commit`,
  while the release tuple continues to bind the reviewed baseline, corpus,
  runtime, prompt and model identities;
- distinct legal and release owners approve that exact candidate commit,
  release tuple, rollout-config fingerprint and hashes of the two evidence
  artifacts;
- the approval window is current and authorizes no more than the initial 1%
  canary.

Every artifact has an `artifact_sha256` computed from canonical JSON after
removing that field. The helper
`traffic_eval.gates.rf15_canary_authorization.canonical_artifact_sha256` computes
it.

Use the v2 schema identifiers: `rf15-holdout-decision-v2`,
`rf15-rollback-drill-v2`, and `rf15-canary-approval-v2`. Engineering must copy
the exact clean candidate commit into each artifact; a short hash, reviewed
baseline hash, or a different descendant is rejected.

Do not place raw queries, prompts, answers, IP addresses, cookies, tokens,
provider payloads or API keys in these files. Unknown fields and unsafe field
names block authorization.

Engineering must not manufacture the legal/release-owner values. This gate
checks structure, integrity and tuple binding; the deployment operator remains
responsible for obtaining the actual independent approvals.
