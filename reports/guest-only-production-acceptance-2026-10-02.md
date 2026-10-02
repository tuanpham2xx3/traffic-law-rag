# Guest-only production acceptance — 2026-10-02

## Release under test

- Frontend: `https://pl.tuanpq.com`
- Backend: `https://apipl.tuanpq.com`
- PDF origin: `https://pdf.tuanpq.com`
- FE deployment: `dpl_7SAvQQiNhqJGhsL1JYTQrQk8TtLR`
- Source commit at benchmark start: `c730a3a4f86435a0f75c650044d602ce4a17a798`
- Benchmark provenance: the source commit above plus the explicitly listed guest CRUD follow-up; unrelated pre-existing worktree changes were not part of this release.

## Decision

**PASS — suitable for the public guest-only demo.**

## Results

| Gate | Result | Evidence |
| --- | ---: | --- |
| Guest route smoke | 5/5 pass | `/`, `/chat`, retired `/login`, source deep link, protected ops route |
| Guest history CRUD | 1/1 pass | server-backed rename and delete both survive a full browser reload |
| Security | Pass | CSP, HSTS, no-sniff, frame blocking, secure HttpOnly cookies, origin/CSRF/body-size rejection |
| Functional | 2/2 pass | submit, answer, citation panel, feedback, XSS escaping, mobile layout, reload persistence |
| Gold | 15/15 terminal | 12 answerable + 3 refusal |
| Required fact recall | 1.000 | threshold 0.850 |
| Citation recall | 1.000 | threshold 0.800 |
| Citation precision | 1.000 | threshold 0.900 |
| Refusal correctness | 3/3 | all pinned refusal cases correct |
| Gold latency | P50 5,497 ms; P95 8,940 ms | threshold P95 30,000 ms |
| Citation viewer | 20/20 pass | resolves citation, evidence text, PDF URL and exact page |
| Citation mobile | 3/3 pass | 390×844 viewport, no horizontal overflow |
| Light load | Pass | baseline, 2 concurrent guests, 5 concurrent guests, recovery |
| Post-load health | HTTP 200 | no duplicate request IDs or transport failures |

## Load observations

- Baseline: 4,940 ms.
- Two concurrent guests: 5,313–10,448 ms.
- Five concurrent guests: 4,796–5,772 ms.
- Recovery request: 4,790 ms.

## Harness note

The first aggregate command reported `FAIL` because its default `python` executable was absent from the Windows `PATH`. Security, functional and load checks were green. Gold was rerun with the explicit Python 3.12 executable and produced the PASS metrics above. This was a local runner configuration error, not a production failure.

## Evidence snapshot

The directories below are locally generated acceptance artifacts and are not claimed to be immutable commit contents. The reproducible checks live in the frontend test and Playwright suites; the JSON files are the captured snapshot from this run.

- `data/laws/eval/live_playwright_gold/20261002-guest-only-final/`
- `data/laws/eval/live_playwright_gold/20261002-guest-only-final-gold-r2/`
- `data/laws/eval/live_playwright_gold/20261002-guest-only-final-citations/`

## Remaining scope

- Authentication and billing endpoints may remain in the backend for future product work, but the deployed frontend neither imports Supabase nor exposes login, account, logout or upgrade controls.
- Validity timelines for amended/repealed provisions remain a later research phase and are not claimed by this demo acceptance.

## Post-review follow-up

- Restored server persistence for guest conversation rename/delete; local placeholder conversations remain client-only until their first submitted question.
- Removed the obsolete Google-login Playwright script and spec.
- Fresh verification after the fix: unit `103/103`, build pass, lint pass, production routes `5/5`, production guest CRUD `1/1`.
