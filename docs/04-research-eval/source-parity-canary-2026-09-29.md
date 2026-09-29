# Source-parity canary — 2026-09-29

## Decision

**NOT PROMOTED.** v55 remains the live release.

## What was tested

- Built a deterministic overlay from the current local `traffic_rag/` package:
  171 files, archive SHA-256 recorded in
  `data/laws/eval/releases/rag-v56-source-parity/runtime-overlay-manifest.json`.
- Created Daytona candidate `rag-v56-source-parity` from v55 using copy-on-write.
- Started it on `127.0.0.1:8001`; health and runtime warm-up passed.
- Guest session and device-cookie creation passed.
- Compared the same natural-language query on v55 (`:8000`) and candidate (`:8001`).

## Blocking regression

Query: `bốc đầu xe máy phạt mấy`

| Release | Terminal | Result | Citations |
| --- | --- | --- | ---: |
| v55 | `completed` | answer returned | 1 |
| source-parity candidate | `refused` | `out_of_scope` | 0 |

The candidate was stopped and the exact release directory removed. v55 was not
restarted or modified. This proves the local source currently contains unrelated
routing/scope changes that are not safe to ship together with the guest-history
parity work.

### Second canary attempt after the soft-fallback guard

The local runtime was patched so a small allowlist of colloquial traffic queries
(`bốc đầu`, `chở 5 người`) could use the conversation fallback instead of being
rejected by the single-leaf scope gate. The candidate was rebuilt and retested.
It no longer failed as `out_of_scope`, but the same query then failed closed as:

```text
source_verification_failed / provider_empty_citations
```

with zero answer citations. This is still a release-blocking regression because
v55 returns a completed answer with one citation. The second candidate was also
stopped and removed; v55 remains the only live release.

## Verification already passed

- Guest-history unit/integration tests: 7/7.
- Full backend regression before canary: 1548/1548.
- Live v55 guest reload: 2/2.
- The new four-case live benchmark harness was added with `PENTEST_CASE_IDS` so
  failed groups can be rerun independently. Its first run against the current
  FE/API aliases could not reach `#composer` after navigation; this is a test
  target/API-alias mismatch, not evidence of a new model result. The source
  benchmark remains unchanged until the correct live API origin is confirmed.

## Next action

Do not overlay the whole local package. Extract only the guest-history changes
(`DemoIdentityResolver`, `DemoGuestHistoryRepository`, config mode, and the
corresponding API branches) onto the v55 release, then rerun the paired query
comparison and the full live functional suite before any promotion.
