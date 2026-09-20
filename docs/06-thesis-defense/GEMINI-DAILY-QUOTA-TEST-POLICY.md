# Gemini daily quota policy for evaluation

## Constraint

- Each Google AI Studio key may make at most 500 requests per provider day.
- The project uses a 90% operational ceiling: 450 requests per key per day.
- Daily windows follow Google quota time (`America/Los_Angeles`), not local Vietnam midnight.
- Raw API keys must never be written to reports or logs; usage is keyed by a SHA-256 identifier.

## Test procedure

1. Use the persistent SQLite ledger at `state/gemini_api_usage.sqlite3`.
2. Reserve quota before every provider request and commit actual token usage afterward.
3. Rotate to the next key when a key reaches 450 requests, receives rate limiting, or exhausts quota.
4. Never run an evaluation whose worst-case calls exceed the remaining safe budget.
5. Record model, date window, request count per redacted key, latency, errors, citations, and answer scores.

With three keys, the theoretical provider allowance is 1,500 requests/day, while the safe application allowance is 1,350 requests/day.
