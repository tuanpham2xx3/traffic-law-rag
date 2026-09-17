# Task 4 report

- Implemented two isolated audit prompts and fixture-injectable 9Router requester. Each pass writes a separate JSONL file with model, prompt hash, usage, reasons, and verdict. Merge preserves both verdicts and flags all non-pass or missing outcomes.
- Implemented deterministic flagged-plus-20%-sample review queue and standalone HTML with evidence, PDF page links, audit results, decision controls, and JSON export.
- Decision validation requires an actual verdict and note. Edits require corrected fields and explicit contamination plus structural revalidation markers. The HTML exports these markers as false, so a human edit cannot be presented as revalidated by default. Task 5 must perform the validations and set/verify those markers itself; ID presence alone is not a review decision.
- RED: new test modules failed collection because both scripts did not exist.
- GREEN: focused and adjacent regression suite: 27 passed.
- No real 9Router calls were made. `graphify update .` and `git diff --check` ran.

Remaining integration concern: Task 5 must consume content-valid decisions and independently re-run contamination and structural validation on edited cases before freeze; self-reported markers alone are not proof.
