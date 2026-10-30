# Gemini repair review checkpoint

Scope:47 existing repair drafts, not new questions and not TRAIN admission.
The v4 source is preserved. V5 fixes s500_0199/s500_0448 as one explicit OR
alternative fact each, avoiding simultaneous-unconditional duty drift.

Actual Gemini model: `ag/gemini-3-flash` through local9router.
First pass24 requests:47 reviewed,41 schema-valid Silver positives;6 malformed
subject-evidence outputs. Second pass3 requests:6 rejudged,all6 valid positive.
No supplied query/facts/runtime changed during schema recovery. All47 current
reviews reconstruct exact raw/request/packet/hash and strict decisions locally.
Raw wire, finish_reason and provider usage are retained; cumulative shared
budget500requests/15mreservation counts all prior history, not reset.

Current files: `current-results.json`, `summary.json`, `manifest.json` here;
drafts are `../repair-wave-v5/drafts.json`. Original first-pass reviews and
failed schema attempts remain separately available. Provider lock released.

Reviewer provenance is Gemini Silver; Codex deterministic replay is not an
independent semantic certification. Root review of final revision and downstream
fact-dependent negative/split/token gates remain required. No TRAIN admission.
