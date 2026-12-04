# Thesis/demo handoff — 2026-10-06

The public demo is running. This handoff records its reproducible source and
verification boundary; it does not claim that all research or legal-quality
acceptance gates have passed.

## Live demo and preserved source

- Frontend: https://pl.tuanpq.com
- API: https://apipl.tuanpq.com
- PDF service: https://pdf.tuanpq.com
- Confirmed runtime: `/home/daytona/traffic-rag/app/releases/rag-v83-retention-pdf-map-v1`.
- Public readiness returned HTTP 200; two API workers were observed.
- Live runtime corpus fingerprint: `953bcb672d3c1af3773db036337477926a2562f99cd61da03eb5f8d5c631e272` (not asserted to be the chunks-file hash).
- Exact live source archive: `reports/project-closeout-2026-10-06/demo-live-v83-source.tar.gz`
  (391312 bytes).
- Source archive SHA-256: `42980c5533e4973a40b76c75af8aa85b18e2fe3d0a3d4b5891ace97b04982898`.
- Matching live corpus backup: `demo-live-corpus-full.tar.gz` (3629559 bytes).
- Corpus archive SHA-256: `6776dae3f63e072266b2fea081f61e476e8d2e000de4727bf614c95dfa67647a`.
- Archived chunks-file SHA-256: `f32e3c3adb2ae04fbc9654bfcc18ca7d952cde4a0054d99b00e4ab34aed63a9e`.
- Clean deliverable: `C:/PROJECT/GP-final-demo`; source-only export is not a
  credentialed, turnkey installation. Model/provider and deployment secrets remain external.

The archive contains `traffic_rag`, `pyproject.toml`, `README.md`, and the
runtime overlay manifest. It excludes corpus, model artifacts, credentials,
and runtime state. Replaying the application requires those external runtime
dependencies, including the matching corpus, to be supplied separately.

## Fresh verification

| Check | Result |
| --- | --- |
| Frontend unit tests | 111 passed |
| Frontend lint | Passed |
| Frontend production build | Passed |
| Live security verification | `verificationFailures=0` |
| Public API readiness | HTTP 200 |
| Gold15 on this recorded runtime | 15/15 terminal; quality gate FAIL |
| Full backend regression in original source workspace | 3786 passed in 321.65s |
| Browser chat/UI verification | 2 Playwright tests passed; reload preserves guest conversation |
| Citation viewer/PDF verification | 2 Playwright tests passed; 20/20 citations across 6 documents, phone usable |
| Light load + recovery | 1/2/5 guests then recovery: 9/9 completed, no 429 or transport failure, health 200 |

The security result covers the checks executed by that verification suite;
it is not a claim of comprehensive security or legal accuracy. Pending checks
must receive their actual outcomes before this handoff is treated as an
accepted demo package. The backend unit suite ran against the local original
workspace, not the downloaded live archive; do not conflate source versions.

Fresh Gold15: fact recall 83.33%; citation recall/precision 87.50%/87.50%;
correct expected refusal 3/3; successful-answer-or-correct-refusal 14/15;
one hard-failure case; P50 9.761s, P95 19.922s. The browser runner passing
means execution completed, not that legal-quality gates passed. No thresholds
or approved Gold labels were changed. See `gold15/gold-summary.json`.

Sandbox cgroup limits observed: 4 CPU / 8 GiB; memory.current about 3.24 GiB
at one sample, not peak load memory. Disk free 2.6 GiB. Host-wide `free` output
is not the sandbox's allocation and is not used as capacity evidence.

## Demo scope and known quality limits

The demo illustrates Vietnamese traffic-law question answering with corpus
citations, source/PDF navigation, and guest conversations. Its evidence and
evaluation support a limited thesis demonstration, not a claim of complete
coverage or reliable legal advice for every situation.

Historical v83 expanded90 evaluation failed: required-fact recall 68.30%,
citation recall 70.50%, and citation precision 68.49%. These are historical
results, not fresh scores for the retention/PDF-map runtime recorded above.
The v89 experiment also failed acceptance and was rolled back. A passing
small Gold15 run would not supersede the expanded90 limitation.

The five concurrent requests took 4.889–12.979s end to end. This is one small
warm/mixed-cache sample, not a sustained-load capacity estimate. Ten-user load,
peak CPU/RAM/token/cost, long-running stability, broader multi-turn dialogue
quality, and complete legal-effect timelines remain unmeasured.

## Research boundary

The calibrated-evidence experiments remain research evidence. Their cleanup
and archive records are under
`C:/PROJECT/GP-calibrated-evidence-v1/reports/cleanup-2026-10-06/`.
Historical campaigns and their ledgers were preserved; archive handling was
copy-only. Provider dispatch remains disabled and no new campaign is required
to complete this limited demo handoff. AI-adjudicated candidate labels do not
become independent legal gold or production acceptance evidence.

`GP-thesis-release-clean-v1` contains useful thesis documents and selected
historical reports, but its experimental v89 source is explicitly not an
accepted deployment release. The exact live archive identified above is the
source record for this handoff.

## Remaining acceptance work

Verification jobs have finished. There is no newly promoted candidate;
retain the inspected live v83 fallback. Research campaigns stop here rather
than starting another iteration. Handoff decision: limited thesis/demo with
declared quality failure, NOT full acceptance or unrestricted legal advice.
Keep the broader quality/validity work as future research, not a hidden PASS.
