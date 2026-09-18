# Task 3: candidate generation CLI

Implemented an isolated provisional candidate builder. It compiles observed-case contamination and runtime evidence-profile targets, excludes citation IDs and source groups before generation calls, invokes the existing pilot generator in holdout mode with doubled quotas, retries incomplete batches before freeze, and requires the exact 60-case distribution. The output includes `provisional.yaml`, `contamination-registry.json`, and `generation-run.json` with model, seed, attempts, usage, and rejected records.

The pilot generator now has a tested case-record helper that preserves `clarification_fields` and `covered_scenarios` along with existing provenance. Its holdout evidence packages filter excluded IDs/groups before any model request. Existing dev mode remains the default.

Verification: 26 focused/regression tests passed; `git diff --check` passed; `graphify update .` completed. Tests used a fake runner and made no 9Router API calls. No real candidate generation or official run was attempted.

Remaining consideration: live generation still depends on available unseen corpus sources and human/audit review; this task does not certify candidate quality or freeze a holdout.

## Round 1 review fixes

Added fail-closed observed-input checks: the CLI requires nonempty, uniquely identified Gold 150 (at least 150 cases) and sealed holdout v1 (at least 26 cases) artifacts before invoking the generator. Rejected primary IDs and resolved source groups are added to subsequent retry exclusions and the written contamination registry. The dev generator again treats an omitted `answerable` field as false. Before writing a success run record, the builder now checks provisional IDs, duplicate questions, split/status, question/answer, facts, corpus citations, provenance, and insufficient-context review fields; this is a pre-audit gate, not an audit or human-review substitute.

RED: four targeted tests failed for the four review findings; additional tests exposed incomplete Gold 150 and duplicate-question gaps. GREEN: 32 focused/regression tests passed offline; `git diff --check` passed. No 9Router API calls or live candidate generation occurred.

`graphify update .` completed after the code changes.

## Round 2 Windows argv fix

Live integration exposed `WinError 206` before the Router boundary because the builder expanded every contamination ID and source group into repeatable subprocess arguments. A RED regression with 4,000 observed exclusions reproduced the unbounded command contract. The builder now passes the existing `contamination-registry.json` through one `--exclusions-json` path; the generator merges that file with the existing `--exclude-primary-id` and `--exclude-source-group` flags, preserving backward compatibility and filtering semantics. The registry is rewritten after each attempt that adds rejected primary IDs and resolved source groups, so retry exclusions remain effective. Tests use a fake runner and make no Router calls.

## Round 3 exclusions schema hardening

The contamination registry now declares `schema_version: holdout-v2-contamination-registry-v1`. Its shared reader fails closed unless the version matches and all five registry collection fields are present as lists. RED tests showed that empty, partial, wrong-type, and unknown-version payloads previously passed the file boundary; GREEN tests prove each is rejected before Router key lookup, a complete schema with intentionally empty lists remains valid, and a registry emitted by `write_registry` loads with its citation/profile/source-group exclusions intact.
