# Task 1 report — contamination registry

## Status

Complete. The sealed holdout v2 contamination registry API and its required tests are implemented.

## Commit SHA

`a6909b795dbb0df958adc60ba5b750a1a982a578`

Commit message: `feat(eval): add holdout contamination registry`

## Changed files

- `traffic_eval/holdout_v2/__init__.py`
- `traffic_eval/holdout_v2/registry.py`
- `tests/test_holdout_v2_registry.py`

## RED

Command:

```text
python -m pytest -q tests/test_holdout_v2_registry.py
```

Expected failure observed: test collection failed with `ModuleNotFoundError: No module named 'traffic_eval.holdout_v2'`, because the requested production package did not yet exist.

## GREEN

Focused registry tests:

```text
python -m pytest -q tests/test_holdout_v2_registry.py
```

Result: `6 passed in 0.33s`.

Directly affected Gold-core/holdout tests:

```text
python -m pytest -q tests/test_gold_v2.py tests/test_corpus_v2_holdout.py tests/test_gold_pilot_blueprint.py
```

Result: `31 passed in 3.96s`.

Combined regression command:

```text
python -m pytest -q tests/test_holdout_v2_registry.py tests/test_gold_v2.py tests/test_corpus_v2_holdout.py tests/test_gold_pilot_blueprint.py
```

Result: `37 passed in 3.88s`.

Graph maintenance:

```text
graphify update .
```

Result: code graph updated; no code-graph topology changes detected after extraction, so existing graph outputs were left untouched.

## Self-review

- The registry is immutable and stores all required collections as `frozenset[str]`.
- Text normalization delegates to `traffic_eval.gold_v2.core.normalize_text`.
- Evidence citations are collected from expected citations, relevant chunks, required-fact support, and answer-unit support.
- Source groups are derived only for citation chunks present in the supplied corpus map.
- Overlap reasons are returned with deterministic sorted reason codes, including missing citations.
- JSON output sorts set values, uses stable key ordering, UTF-8, and a trailing newline.
- Unrelated pre-existing untracked data was not staged or modified.

## Concerns

None for Task 1. The initial RED run failed at test collection because the package was intentionally absent; the final focused and directly affected test suites pass.
