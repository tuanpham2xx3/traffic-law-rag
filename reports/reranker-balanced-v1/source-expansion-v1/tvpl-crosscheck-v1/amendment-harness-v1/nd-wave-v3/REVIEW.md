# ND operative relation wave — 2026-10-29

Command: `python tools/data/build_nd_amendment_wave.py`.

The create-only v3 revision supersedes v1/v2 diagnostics. Sources are the
previously captured official DOCX/text snapshots of ND218/2026 and ND220/2026;
the original files and reviews remain unchanged. Reviewer: Codex. No Gemini
call or model-usage claim is made.

## Verified textual relation scope

- 49 full article packets (ND218: 39; ND220: 10).
- 339 atomic source-operation-target records, each with one target and an
  exact operative quote, offsets, text hash and source DOCX hash.
- Operations: 103 amends, 19 adds, 191 replaces, 26 repeals.
- 289 records have source-text operation/target scope reviewed.
- 50 replacement records retain a blocked appendix/form payload obligation:
  the relation and target are expanded, but new table/form layout is unverified.
- All quotes are exact substrings of their captured text; no unresolved
  `None`, synthetic `after`, or multi-target placeholder remains in targets.

ND218 Article39(1) commences on 2026-08-10. Article39(2) also repeals ND144/2025
Article31, Article46(1)c and Form15/AppendixIV, so the relation graph must include
ND144 rather than limiting all outgoing edges to ND158. Article39(5) preserves
specified old documents, pending dossiers, eligible contract-vehicle badges,
and driver training certificates under its exact conditions.

ND220 Article10(1) commences on 2026-07-01. Article10(2) preserves existing valid
insurance contracts unless the parties agree amendments under the new decree.
Article10(3) separately preserves government-guarantee stabilization agreements.
Its Article9 terminology changes reach motor-liability provisions of ND67 as
well as construction insurance; it is not wholly outside the traffic corpus.

## Remaining gates

The source-text findings do not establish complete current-law closure. Target
provisions must still be checked against canonical target editions. Physical
PDF pages are intentionally null because these findings are DOCX-text bound.
Incoming reverse searches, competing later amendments, appendix/form payload
layout, source components and Gold/split impact remain unresolved. Every edge
has `closure_complete=false`, `target_canonical_verified=false` and
`admitted=false`.

The prior summary's suggestion that ND218 multi-target atomization was still
pending is superseded by this v3 expansion. Do not reuse v1/v2 for integration.
