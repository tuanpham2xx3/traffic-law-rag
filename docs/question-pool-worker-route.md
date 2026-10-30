# Current question-pool worker route

Edit the three non-secret worker settings in the project `.env`:

```dotenv
QUESTION_POOL_WORKER_MODEL=ag/gemini-3.8-flash-high
QUESTION_POOL_WORKER_ACTUAL_MODELS=gemini-3.8-flash-n
QUESTION_POOL_WORKER_TIMEOUT_SECONDS=90
```

The requested model and accepted actual upstream alias form one explicit contract.
Changing only the requested model without its real alias will fail closed. For
Sonnet, use `ag/claude-sonnet-4-6` and `claude-sonnet-4-6`. No automatic model fallback.
Shell environment overrides `.env`; restart workers after editing settings.

Inspect safe configuration:

```powershell
py -m tools.data.question_pool_worker_route --check
```

Run one prompt into a new output revision (inside the shared budget root):

```powershell
py -m tools.data.question_pool_worker_route --prompt-file prompt.txt --output reports/question-pool-semantic-review-v1/my-new-route-run --budget-root reports/question-pool-semantic-review-v1
```

Python workers must use `make_client` from
`tools.data.question_pool_worker_route`, rather than importing historical
`safe_sender`. The factory binds the request reservation and HTTP payload to the
same configuration. It checks saved `wire.model`, one completed choice, parse
success, and the 90-second maximum before exposing a response for adjudication.
Missing wire, wrong alias and unfinished output return `ok=false` without a
response; raw evidence remains unchanged. This route check is not a label or
TRAIN approval.

## Archived code

The original `question_pool_proposition_pilot.safe_sender` hardcoded
`ag/gemini-3-flash` in the HTTP payload. `question_pool_historical_resume` recorded
3.8 in its client configuration while using that old sender, causing the observed
178 mislabeled-route receipts. This is a local sender mismatch; no router fallback
has been established.

These files are pinned by historical manifests and retained byte-for-byte for
verification. `tools.data` now rejects standard `python -m tools.data.<archive>`
and `python tools/data/<archive>.py` launches for the 20 provider entrypoints
listed in `_question_pool_cli_guard.ARCHIVED_PROVIDER_MODULES`, before their
project imports execute. Rejection includes `archived_question_pool_cli_disabled`.
The current launcher also rejects `--legacy`. The pre-guard source-byte hashes
are recorded in `docs/question-pool-archived-source-hashes.json` and checked by
`tests/test_question_pool_legacy_cli_guard.py`; historical files are unchanged.

Read-only imports remain available to verifiers and current transport helpers.
This guard prevents accidental CLI execution, not arbitrary Python execution:
code that first imports the package and explicitly calls archived functions or
uses `runpy.run_module` can bypass entrypoint detection. Such provider calls
remain unsupported; new workers must use `make_client`. A standalone copied
archive outside this package is likewise outside this guard. No global startup
hook, environment change or archived raw/source rewrite is installed.
Historical model strings in raw receipts, tests and source proofs must not be
globally replaced or deleted.

Guard checkpoint (2026-10-30): guard-only regression suite passed 47 tests,
including real interpreter launches for all 20 modules in both module and script
forms, mocked-network `runpy.run_path`, read-only imports, Python options and
same-basename false-positive checks. The preceding combined guard/route/receipt
run passed 70 tests before the final extra false-positive test was added.
Read-only hash comparison of all 10 Python inputs pinned in the existing receipt
ledger manifest found zero mismatches; no ledger export or manifest was rewritten.
No provider request was used for this guard repair. Integration reruns are recorded
in the current reconciliation plan.
