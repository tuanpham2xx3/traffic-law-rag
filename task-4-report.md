# Task 4 report

- Implemented two isolated audit prompts and fixture-injectable 9Router requester. Each pass writes a separate JSONL file with model, prompt hash, usage, reasons, and verdict. Merge preserves both verdicts and flags all non-pass or missing outcomes.
- Implemented deterministic flagged-plus-20%-sample review queue and standalone HTML with evidence, PDF page links, audit results, decision controls, and JSON export.
- Decision validation requires an actual verdict and note. Edits require corrected fields and explicit contamination plus structural revalidation markers. The HTML exports these markers as false, so a human edit cannot be presented as revalidated by default. Task 5 must perform the validations and set/verify those markers itself; ID presence alone is not a review decision.
- RED: new test modules failed collection because both scripts did not exist.
- GREEN: focused and adjacent regression suite: 27 passed.
- No real 9Router calls were made. `graphify update .` and `git diff --check` ran.

Remaining integration concern: Task 5 must consume content-valid decisions and independently re-run contamination and structural validation on edited cases before freeze; self-reported markers alone are not proof.

## Fix round 1

- PDF hrefs now preserve valid local `file:///` URI syntax. Corpus split IDs such as `LAW-TTATGTDB-2024-P1` resolve to verified `__phan1.pdf` files; unmapped PDFs fail before HTML is written.
- Audit and review now include deduplicated citations from expected, relevant, required-fact, and answer-unit fields.
- Review CLI accepts the exact Task 8 `--audit-1`, `--audit-2`, `--out`, and `--seed` invocation. It checks candidate IDs, exact audit pass coverage, duplicate/stale rows, verdict/reason schema, and citation/PDF existence.
- Decision validation checks form content only. Export marks edits as requiring revalidation; Task 5 must apply corrections, exclude rejects, and independently rerun contamination plus structural validation. No self-attested flags are accepted as proof.
- RED: new tests initially failed collection on missing PDF resolver/row loader. GREEN: 32 focused and adjacent tests passed, including an end-to-end offline CLI fixture using a realistic split PDF. No real API calls.

## Fix round 2

- Reused the generator's tested `parse_router_wire` path so the audit client accepts both OpenAI JSON and 9Router SSE responses, including streamed usage.
- Added bounded retries (`--retries`, default 2) for empty/invalid wire data, HTTP/URL errors, and transient I/O failures. A retry never carries either audit pass's verdict into the next request.
- Each validated row is atomically checkpointed to its pass-specific JSONL. Resume accepts a row only when `case_sha256`, `prompt_sha256`, `model_id`, and `audit_pass` all match; malformed, duplicate, or stale rows are discarded and the normalized file contains exactly one current row per completed case.
- RED: SSE raised `JSONDecodeError`; retry and checkpoint arguments were absent. GREEN: 8 audit tests and 55 focused/adjacent tests passed. Fixtures cover SSE, empty-then-success retry, exact resume, stale duplicate replacement, and exact-one-row output. No live API calls.

## Fix round 3

- A checkpoint case with multiple current, individually valid rows is now untrusted and re-requested; no first-row verdict is silently selected. Successfully decoded non-object JSON rows are discarded without aborting recovery.
- The Task 8 CLI fails before any request unless the candidate contains exactly 60 unique IDs, and checks again before merge that each pass has exactly 60 distinct rows covering those IDs.
- Retries are bounded to 0–5 in both the Python API and CLI. Only transient HTTP statuses (408, 409, 425, 429, and 5xx), URL/I/O/timeouts, and empty or invalid response wire are retried; permanent 4xx errors propagate immediately.
- Checkpoint writes use a unique same-directory temporary file, flush and `fsync` it before `os.replace`, then best-effort `fsync` the containing directory where supported.
- RED: tests reproduced trusted conflicting duplicates, non-object checkpoint crashes, zero-attempt negative retries, permanent 401 retries, 59-case CLI acceptance, and missing `fsync`. GREEN coverage includes all of those boundaries plus transient 429 and final per-pass cardinality. No live API calls.

## Fix round 4

- Human sampling is now sized from the complete candidate (`ceil(total * 20%)`), then drawn deterministically from the both-pass pool. For 60 total cases and 41 both-pass cases, this produces 12 sampled both-pass IDs plus every flagged/disagreement ID.
- The builder fails closed when the both-pass pool is smaller than the total-based sample requirement. Queue output remains sorted, deterministic for a seed, and duplicate-free.
- RED: the live-shaped 60/41 fixture sampled only 9 cases and the undersized-pool fixture did not fail. GREEN: both boundaries and the offline review CLI fixture pass. No API calls or candidate edits.
