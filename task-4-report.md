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
