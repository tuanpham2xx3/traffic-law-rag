# Python Codebase Cleanup Plan

Date: 2026-06-29

Status: in progress. PY-1 has started with compatibility shims.

## 1. Problem Statement

The Python side of the repo has grown organically by phase and campaign. It now
mixes production runtime code, ingestion/chunking utilities, research scripts,
gold-set tooling, phase gates, campaign one-offs, deployment helpers, and tests
in a way that is difficult to navigate.

Current top-level Python areas:

| Area | Current role | Main issue |
| --- | --- | --- |
| `traffic_rag/` | Production API/runtime/config/storage/queue/auth. | Depends on `research.*`, so production logic is not isolated. |
| `ingestion/` | Offline PDF to Markdown pipeline. | Mostly coherent, but should eventually live under a clearer corpus package. |
| `chunking/` | Legal chunking, lookup, BM25, eval. | Mostly coherent, but overlaps runtime retrieval and research eval. |
| `embedding/` | E5 demo/server/index helpers. | Depends on `traffic_eval.retrieval.embedding_vector_ablation` and `traffic_eval.retrieval.ablation`. |
| `research/` | Experiments, gates, runtime adapters, provider runtime, gold tooling, campaign scripts. | Too many responsibilities in one flat folder. |
| `scripts/` | Operational helpers and one-off utilities. | Mixes test/probe/release/ops helpers. |
| `tests/` | Unit/production tests. | Mirrors old flat module names; needs compatibility during refactor. |

## 2. Non-Negotiable Rules

- Preserve current public CLI commands until explicitly deprecated.
- Preserve imports through compatibility shims for at least one cleanup cycle.
- Do not move everything at once.
- Production code must not import experiment/campaign modules.
- Every phase must end with targeted tests plus `py -3 -m pytest -q` when feasible.
- Generated docs must be rebuilt after each completed cleanup phase.

## 3. Target Architecture

Recommended long-term package layout:

```text
traffic_rag/
  api/
  auth/
  config.py
  monitoring/
  queue/
  runtime/
    __init__.py
    answer.py
    gemini.py
    retriever.py
    router.py
    source_verification.py
    cache.py
  storage/
  corpus/
    release.py

traffic_corpus/
  ingestion/
  chunking/
  embedding/

traffic_eval/
  answer/
  retrieval/
  gold_v2/
  gates/
    phase7/
    phase8/
    phase9/
    phase10/
  campaigns/
    c1/
    c2/
    c3/
    r45/
    h1/
    h2/
    h3/

tools/
  docs/
  ops/
  probes/
```

Pragmatic intermediate layout can keep existing top-level packages, but split
`research/` into subpackages first:

```text
research/
  runtime/
  retrieval/
  answer/
  gold_v2/
  gates/
  campaigns/
  notebooks/
```

## 4. Dependency Direction

Target dependency rule:

```text
traffic_rag production runtime
  -> traffic_corpus/chunking primitives
  -> provider adapters
  -> source verification

traffic_eval/research
  -> traffic_rag public runtime interfaces
  -> traffic_corpus primitives

scripts/tools
  -> public package APIs only
```

Forbidden after cleanup:

- `traffic_rag.* -> research.phase*`
- `traffic_rag.* -> research.c*`
- `traffic_rag.* -> traffic_eval.gold_v2.core*`
- `traffic_rag.* -> notebooks`
- Browser/frontend code calling provider APIs directly

Allowed temporarily:

- `traffic_rag.* -> research.runtime/*` while compatibility shims are in place.
- Existing `research.*` import paths with deprecation comments until tests and
  docs are updated.

## 5. Proposed Module Mapping

### Production-adjacent modules to promote first

Move or wrap these before touching campaign scripts:

| Current file | Target |
| --- | --- |
| `research/gemini_runtime.py` | `traffic_rag/runtime/gemini.py` |
| `research/retriever_runtime.py` | `traffic_rag/runtime/retriever.py` |
| `research/phase8_router.py` | `traffic_rag/runtime/router.py` |
| `research/source_verification.py` | `traffic_rag/runtime/source_verification.py` |
| `research/source_provenance.py` | `traffic_rag/runtime/source_provenance.py` or `traffic_corpus/provenance.py` |
| `research/rag_cache.py` | `traffic_rag/runtime/cache.py` |
| `research/validity_metadata.py` | `traffic_corpus/validity.py` |

### Corpus pipeline

| Current file/folder | Target |
| --- | --- |
| `ingestion/*` | `traffic_corpus/ingestion/*` |
| `chunking/*` | `traffic_corpus/chunking/*` |
| `embedding/*` | `traffic_corpus/embedding/*` or `traffic_eval/embedding/*` |

Keep console scripts stable:

```toml
laws-ingest = "ingestion.cli:main"
laws-chunk = "chunking.__main__:main"
```

Then later switch to:

```toml
laws-ingest = "traffic_corpus.ingestion.cli:main"
laws-chunk = "traffic_corpus.chunking.__main__:main"
```

with old package shims.

### Research and evaluation

| Current pattern | Target |
| --- | --- |
| `research/retrieval_ablation.py`, `phase4_*`, `phase5_*`, `graph_validity.py` | `traffic_eval/retrieval/` |
| `research/answer_generation.py`, `answer_eval.py`, `answer_failure_triage.py`, `a2_answer_gate.py` | `traffic_eval/answer/` |
| `research/gold_v2*.py` | `traffic_eval/gold_v2/` |
| `research/h1_*`, `h2_*`, `h3_*` | `traffic_eval/gates/holdout/` or `traffic_eval/campaigns/h*/` |
| `research/phase7_*`, `phase8_*`, `phase9_*`, `phase10_*` | `traffic_eval/gates/phase7..phase10/` |
| `research/c1_*`, `c2_*`, `r45_*` | `traffic_eval/campaigns/` |
| `notebooks/research/*.ipynb` | `notebooks/research/` or `research/notebooks/` |

### Scripts

| Current file | Target |
| --- | --- |
| `scripts/build_docs_html.py` | `tools/docs/build_docs_html.py` later, keep wrapper in `scripts/`. |
| `tools/ops/corpus_release.py` | Keep or move to `tools/ops/corpus_release.py`; wrapper stays. |
| `tools/ops/test_telegram_alert.py` | `tools/ops/test_telegram_alert.py`; wrapper stays. |
| `tools/ops/test_r2_backup.py` | `tools/ops/test_r2_backup.py`; wrapper stays. |
| `tools/probes/probe_pdfplumber.py` | `tools/probes/probe_pdfplumber.py`. |
| `tools/docs/docx_to_md.py` | `tools/docs/docx_to_md.py`. |

## 6. Phase Plan

### Phase PY-0: Inventory and Freeze

Goal: make refactor measurable and reversible.

Tasks:

- [ ] Generate module inventory: file, category, imports, entrypoint status.
- [ ] Record current commands used by docs/evals/deploy.
- [ ] Add `docs/01-architecture/python-codebase-cleanup-plan.md`.
- [ ] Add a compatibility policy: old import paths remain for one cycle.
- [ ] Run baseline tests.

Verification:

```powershell
py -3 -m pytest -q
py -3 -m tools.docs.build_docs_html
```

### Phase PY-1: Isolate Production Runtime From `research`

Goal: production package should not depend on experiment/campaign modules.

Implementation status:

- [x] Created `traffic_rag/runtime/` package.
- [x] Moved production runtime contract from `traffic_rag/runtime.py` to
      `traffic_rag/runtime/__init__.py`, preserving `from traffic_rag.runtime import ...`.
- [x] Promoted runtime-adjacent modules:
      - `research/gemini_runtime.py` -> `traffic_rag/runtime/gemini.py`
      - `research/rag_cache.py` -> `traffic_rag/runtime/cache.py`
      - `research/source_verification.py` -> `traffic_rag/runtime/source_verification.py`
      - `research/retriever_runtime.py` -> `traffic_rag/runtime/retriever.py`
      - `research/phase8_router.py` -> `traffic_rag/runtime/router.py`
- [x] Left compatibility wrappers at the old `research.*` paths.
- [x] Removed direct `research.*` imports from `traffic_rag/`.
- [x] Ran focused verification:
      - `py -3 -m pytest -q tests\test_retriever_runtime.py tests\test_traffic_rag_runtime_api.py tests\production`
        -> 55 passed.
      - `py -3 -m pytest -q tests\test_gemini_runtime.py tests\test_phase8_router.py tests\test_phase7_source_verification.py tests\test_phase7_cache.py tests\test_retriever_runtime.py`
        -> 28 passed.
- [x] Ran full suite after fixing Unicode normalization regression in runtime
      source verification:
      - `py -3 -m pytest -q` -> 341 passed.

Tasks:

- [x] Create `traffic_rag/runtime/` package.
- [x] Move or copy production-adjacent runtime modules:
      `gemini`, `retriever`, `router`, `source_verification`, `cache`.
- [x] Update `traffic_rag/runtime.py`, `traffic_rag/state.py`, and
      `traffic_rag/deploy_check.py` to import from `traffic_rag.runtime.*`.
- [x] Leave `research/gemini_runtime.py`, `research/retriever_runtime.py`,
      etc. as compatibility wrappers importing from new modules.
- [x] Update production tests first, then broader tests.

High-risk callers:

- `traffic_rag/runtime.py`
- `traffic_rag/state.py`
- `traffic_rag/deploy_check.py`
- `tests/production/*`
- `tests/test_traffic_rag_runtime_api.py`

Verification:

```powershell
py -3 -m pytest -q tests\production tests\test_traffic_rag_runtime_api.py tests\test_retriever_runtime.py
py -3 -m pytest -q
```

Exit criteria:

- `rg "from research\\." traffic_rag` returns no production runtime imports,
  except explicitly documented compatibility-only cases.

### Phase PY-2: Split `research/` Into Subpackages With Shims

Goal: reduce flat `research/` folder without breaking CLI/imports.

Tasks:

- [x] Create new evaluation packages:
      `traffic_eval/retrieval/`, `traffic_eval/answer/`,
      `traffic_eval/gold_v2/`, `traffic_eval/gates/`,
      `traffic_eval/campaigns/`.
- [x] Move a small, low-risk cluster first: `gold_v2_*`.
- [ ] Add wrapper modules at old paths:

```python
from traffic_eval.gold_v2.core import *
```

- [x] Keep old `research.*` modules as compatibility wrappers/aliases.
- [x] Repeat by cluster: answer, retrieval, gates, campaigns.
- [x] Update internal package imports to use `traffic_eval.*` and
      `traffic_rag.runtime.*`; tests and historical docs can continue to use
      compatibility imports until PY-5.
- [x] Verified:
      - Gold v2 focused tests: 23 passed.
      - Answer/gold/gate focused tests: 42 passed.
      - Retrieval/answer focused tests: 58 passed.
      - Gates/campaigns focused tests: 131 passed.

Suggested order:

1. `gold_v2_*` tooling.
2. `answer_*` and `a2_answer_gate`.
3. `retrieval_ablation`, `embedding_vector_ablation`, `phase4`, `phase5`.
4. `phase7` to `phase10` gates.
5. `c1`, `c2`, `c3`, `r45`, `h1`, `h2`, `h3` campaigns/gates.

Verification:

```powershell
py -3 -m pytest -q tests\test_gold_v2.py tests\test_answer_generation.py tests\test_phase4_targeted_rerank.py
py -3 -m pytest -q
```

### Phase PY-3: Package Corpus Pipeline

Goal: make ingestion/chunking/embedding read like one corpus subsystem.

Tasks:

- [x] Create `traffic_corpus/`.
- [x] Move `research/validity_metadata.py` and
      `research/source_provenance.py` to `traffic_corpus/validity.py` and
      `traffic_corpus/provenance.py`.
- [x] Move `ingestion/` to `traffic_corpus/ingestion/` with wrappers at old
      `ingestion.*`.
- [x] Move `chunking/` to `traffic_corpus/chunking/` with wrappers at old
      `chunking.*`.
- [x] Keep `embedding/` as a compatibility package for now; its code now imports
      retrieval and chunking helpers from `traffic_eval.*` and
      `traffic_corpus.*`.
- [x] Update `pyproject.toml` package include and script entrypoints only after
      wrappers pass.
- [x] Verified:
      - Corpus/provenance focused tests: 32 passed.
      - Ingestion/chunking/retrieval focused tests: 49 passed.
      - `py -3 -m traffic_corpus.ingestion --help`, `py -3 -m traffic_corpus.chunking --help`,
        `py -3 -m traffic_corpus.ingestion --help`, and
        `py -3 -m traffic_corpus.chunking --help` all pass.

Verification:

```powershell
py -3 -m pytest -q tests\test_ingestion_unit.py tests\test_chunking_unit.py tests\test_retrieval_eval.py
py -3 -m traffic_corpus.ingestion --help
py -3 -m traffic_corpus.chunking --help
```

### Phase PY-4: Clean `scripts/`

Goal: separate reusable tools from probes and ops checks.

Tasks:

- [x] Create `tools/docs/`, `tools/ops/`, `tools/probes/`.
- [x] Move script implementations there.
- [x] Kept thin wrappers in `scripts/` during migration, then removed them
      after docs switched to `python -m tools...`.
- [x] Updated wrappers with repo-root bootstrap during migration.
- [x] Verified:
      - `py -3 -m tools.docs.build_docs_html` passes.
      - `py -3 -m tools.ops.corpus_release --help` passes.
      - `py -3 -m tools.ops.phase10_validate_closeout --help` passes.

Verification:

```powershell
py -3 -m tools.docs.build_docs_html
py -3 -m tools.ops.corpus_release --help
```

### Phase PY-5: Remove Compatibility Shims

Goal: finish cleanup only after all docs/tests/commands use new paths.

Tasks:

- [x] Search for old imports in production/eval/corpus packages.
- [x] Update docs/tests/workflow YAML to prefer new paths.
- [x] Remove wrappers once external commands migrated.
- [x] Run full test suite after wrapper removal:
      - `py -3 -m pytest -q` -> 341 passed.

Status: wrapper removal complete. Code imports use `traffic_eval.*`,
`traffic_corpus.*`, `traffic_rag.runtime.*`, and `tools.*`.

Verification:

```powershell
rg "from research\\.|import research|python -m research|py -3 -m research" .
py -3 -m pytest -q
```

## 7. Import Compatibility Strategy

When moving a module, use this pattern for one cleanup cycle:

```python
"""Compatibility wrapper. Prefer traffic_rag.runtime.gemini."""

from traffic_rag.runtime.gemini import *  # noqa: F401,F403
```

Rules:

- Wrapper has no logic.
- Wrapper docstring names the new module.
- Tests should gradually import the new module.
- Docs can mention both old and new path during transition.

## 8. Test Plan

Minimum test groups by area:

| Area | Tests |
| --- | --- |
| Production API/runtime | `tests/production/*`, `tests/test_traffic_rag_runtime_api.py`, `tests/test_traffic_rag_config.py` |
| Corpus pipeline | `tests/test_ingestion_unit.py`, `tests/test_chunking_unit.py`, `tests/test_retrieval_eval.py` |
| Retrieval research | `tests/test_phase4_*`, `tests/test_phase5_*`, `tests/test_retriever_runtime.py` |
| Answer/gold eval | `tests/test_answer_*`, `tests/test_gold_v2*.py` |
| Phase gates | `tests/test_phase7_*`, `tests/test_phase8_*`, `tests/test_phase9_*`, `tests/test_phase10_*` |

Full gate:

```powershell
py -3 -m pytest -q
```

## 9. Risks

| Risk | Mitigation |
| --- | --- |
| Breaking many `research.*` imports | Move by cluster and keep wrappers. |
| Breaking `python -m research.*` commands in docs/workflows | Keep wrapper modules with `main()` forwarding. |
| Production imports experiment code | Start with PY-1 and enforce `rg "from research\\." traffic_rag`. |
| Pyproject package discovery misses new packages | Update `[tool.setuptools.packages.find]` only after package exists. |
| Test monkeypatch paths break | Update monkeypatch strings in same phase as target module. |
| Generated docs become stale | Rebuild `docs/generated/html` after each doc/code cleanup phase. |

## 10. Immediate Next Step

Do not move all files immediately. Start with PY-1:

1. Create `traffic_rag/runtime/`.
2. Promote `gemini_runtime`, `rag_cache`, `source_verification`, `phase8_router`,
   and `retriever_runtime` one by one.
3. Leave wrappers under `research/`.
4. Update production imports.
5. Run production/runtime tests.

This gives the biggest architectural win with the smallest blast radius:
production stops depending directly on the flat research namespace.
