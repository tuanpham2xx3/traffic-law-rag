# Remaining Folder Cleanup Plan

This plan cleans the folders that still look noisy after the package split.
The rule is simple: canonical code lives in `traffic_rag`, `traffic_eval`,
`traffic_corpus`, and `tools`; old top-level folders have been removed after
tests, docs, and commands migrated.

## Current Inventory

| Folder | Python | Markdown | Notebooks | Classification |
|---|---:|---:|---:|---|
| `research/` | 63 | 0 | 3 | Removed |
| `ingestion/` | 9 | 2 | 0 | Removed |
| `chunking/` | 9 | 0 | 0 | Removed |
| `embedding/` | 3 | 1 | 0 | Demo/server helpers |
| `scripts/` | 9 | 0 | 0 | Removed |
| `tools/` | 13 | 0 | 0 | Canonical tools |
| `traffic_eval/` | 61 | 0 | 0 | Canonical eval code |
| `traffic_corpus/` | 21 | 0 | 0 | Canonical corpus code |
| `traffic_rag/` | 23 | 0 | 0 | Canonical production code |
| `frontend/` | 0 | 325 | 0 | Separate frontend/docs area |
| `deploy/` | 0 | 4 | 0 | Deployment docs/scripts area |
| `evals/` | 1 | 22 | 0 | Eval data and README |
| `data/` | 0 | 188 | 0 | Runtime/eval artifacts |
| `research_thamkhao/` | 0 | 0 | 9 | Removed |

## Phase CF-1: Migrate Tests Off Compatibility Imports

Status: complete.

Goal: tests should exercise canonical packages directly.

Tasks:

- Replace `research.*` imports in tests with:
  - `traffic_rag.runtime.*` for runtime.
  - `traffic_eval.*` for eval/gates/campaigns.
  - `traffic_corpus.*` for corpus helpers.
- Replace `chunking.*` and `ingestion.*` imports in tests with
  `traffic_corpus.chunking.*` and `traffic_corpus.ingestion.*`.
- Update monkeypatch paths such as `traffic_eval.retrieval.phase5_graph_validity.run_variant`
  to `traffic_eval.retrieval.phase5_graph_validity.run_variant`.

Verification:

```powershell
rg "from research\.|import research\.|from chunking\.|from ingestion\." tests
py -3 -m pytest -q
```

## Phase CF-2: Migrate Docs And CLI Commands

Status: complete for active runbooks and READMEs.

Goal: docs show the canonical import and command paths.

Tasks:

- Update active docs/READMEs from `py -3 -m research.*` to
  `py -3 -m traffic_eval.*`.
- Update `py -3 -m traffic_corpus.ingestion` and `py -3 -m traffic_corpus.chunking` examples to
  `py -3 -m traffic_corpus.ingestion` and `py -3 -m traffic_corpus.chunking`
  where the doc is not intentionally describing compatibility.
- Keep historical artifact markdown under `data/` unchanged unless it is used
  as a live runbook.

Verification:

```powershell
rg "python -m research|py -3 -m research|py -3 -m traffic_corpus.ingestion|py -3 -m traffic_corpus.chunking" README.md AGENT.md docs evals deploy embedding
py -3 -m tools.docs.build_docs_html
```

## Phase CF-3: Remove Compatibility Code Folders

Status: complete.

Goal: make the root folder visually clean.

Tasks:

- [x] Delete `research/*.py` wrappers after CF-1 and CF-2 pass.
- [x] Move `research/*.ipynb` to `notebooks/research/`.
- [x] Delete `chunking/*.py` and `ingestion/*.py` wrappers after tests/docs migrate.
- [x] Move `ingestion/README.md` and `ingestion/plans/*` to
  `docs/03-corpus-data/` or `docs/05-phase-plans/`.
- [x] Delete direct `scripts/` wrappers; use `python -m tools...`.

Verification:

```powershell
rg --files research ingestion chunking
py -3 -m pytest -q
```

## Phase CF-4: Handle Reference And Artifact Folders

Status: complete.

Goal: avoid mixing live code with historical material.

Tasks:

- [x] Move `research_thamkhao/*.ipynb` to `notebooks/reference/` or
  `archive/research_thamkhao/`.
- [x] Keep `data/laws/eval/research/` as historical outputs unless a release
  artifact policy says to rename it.
- [x] Add a short README to `data/laws/eval/` explaining that path names may be
  historical and are not Python import paths.

## Phase CF-5: Optional Barrel Exports

Goal: reduce long imports without hiding ownership.

Recommended limited barrel exports:

- `traffic_rag.runtime`: production runtime public API only.
- `traffic_corpus.chunking`: stable chunking helpers only.
- `traffic_eval.answer`: answer generation/eval entrypoints only.

Avoid exporting every experimental symbol from `traffic_eval.__init__`; that
will make ownership blurry again.
