# Python Import Index

Purpose: one canonical map for Python imports after the package cleanup. Use
these paths for new code. Old top-level packages such as `research`,
`ingestion`, `chunking`, and direct `scripts/*.py` wrappers have been removed.

## Canonical Packages

| Area | Canonical package | Use for |
|---|---|---|
| Production runtime | `traffic_rag.runtime.*` | Gemini runtime, retriever runtime, router, cache, source verification |
| Production API/storage/auth/queue | `traffic_rag.*` | FastAPI app, config, storage, monitoring, deployment checks |
| Corpus pipeline | `traffic_corpus.ingestion.*` | PDF extraction, OCR, cleaning, frontmatter, ingestion CLI |
| Chunking and retrieval indexes | `traffic_corpus.chunking.*` | Chunk splitter, BM25, lookup, retrieval eval |
| Corpus metadata | `traffic_corpus.validity`, `traffic_corpus.provenance` | Validity metadata and source provenance |
| Evaluation gold data | `traffic_eval.gold_v2.*` | Gold v2 schema, audit, validation, workbook, release tooling |
| Answer evaluation | `traffic_eval.answer.*` | Answer generation, answer eval, failure triage, A2 gate |
| Retrieval evaluation | `traffic_eval.retrieval.*` | Retrieval ablation, phase 4/5 rerank, graph validity, embedding ablation |
| Gates | `traffic_eval.gates.*` | H1/H2/H3 and phase 7-10 gates |
| Campaigns | `traffic_eval.campaigns.*` | C1/C2/R45 campaign helpers |
| Maintenance tools | `tools.docs.*`, `tools.ops.*`, `tools.probes.*` | Docs HTML build, ops checks, probes |

## Preferred Imports

Runtime:

```python
from traffic_rag.runtime.gemini import GeminiRuntime, MockGeminiProvider, config_from_env
from traffic_rag.runtime.cache import CacheIdentity, FileJsonRAGCache, sha256_text
from traffic_rag.runtime.retriever import RuntimeRetriever, RuntimeRetrieverConfig
from traffic_rag.runtime.router import route_query
from traffic_rag.runtime.source_verification import verify_sources
```

Corpus:

```python
from traffic_corpus.ingestion.clean import clean_text, format_headings
from traffic_corpus.ingestion.extract import pdf_to_raw_markdown
from traffic_corpus.chunking.bm25 import build_bm25_index, search
from traffic_corpus.chunking.schema import doc_role_for
from traffic_corpus.validity import apply_validity_metadata, load_validity_metadata
from traffic_corpus.provenance import SourcePaths, load_source_provenance
```

Evaluation:

```python
from traffic_eval.gold_v2.core import load_cases, validate_case
from traffic_eval.answer.generation import generate_responses
from traffic_eval.answer.eval import run as run_answer_eval
from traffic_eval.retrieval.ablation import search_variant
from traffic_eval.retrieval.phase4_targeted_rerank import run_variant
from traffic_eval.gates.phase10_production_gate import build_report
from traffic_eval.campaigns.c1_safe_router_recovery import search_recovery_variant
```

Tools:

```python
from tools.docs.build_docs_html import main as build_docs_html
from tools.ops.corpus_release import main as corpus_release
```

## Removed Compatibility Imports

These import paths were removed and should not be used:

```python
from research.gemini_runtime import GeminiRuntime
from research.answer_generation import generate_responses
from research.retrieval_ablation import search_variant
from research.gold_v2 import load_cases
from ingestion.clean import clean_text
from chunking.bm25 import build_bm25_index
```

## CLI Migration Map

| Old command | New command |
|---|---|
| `py -3 -m research.gold_v2_audit` | `py -3 -m traffic_eval.gold_v2.audit` |
| `py -3 -m research.gold_v2_validate` | `py -3 -m traffic_eval.gold_v2.validate` |
| `py -3 -m research.gold_v2_workbook` | `py -3 -m traffic_eval.gold_v2.workbook` |
| `py -3 -m research.answer_generation` | `py -3 -m traffic_eval.answer.generation` |
| `py -3 -m research.answer_eval` | `py -3 -m traffic_eval.answer.eval` |
| `py -3 -m research.answer_failure_triage` | `py -3 -m traffic_eval.answer.failure_triage` |
| `py -3 -m research.embedding_vector_ablation` | `py -3 -m traffic_eval.retrieval.embedding_vector_ablation` |
| `py -3 -m research.retrieval_ablation` | `py -3 -m traffic_eval.retrieval.ablation` |
| `py -3 -m research.phase4_retrieval` | `py -3 -m traffic_eval.retrieval.phase4_retrieval` |
| `py -3 -m research.phase4_targeted_rerank` | `py -3 -m traffic_eval.retrieval.phase4_targeted_rerank` |
| `py -3 -m research.phase5_graph_validity` | `py -3 -m traffic_eval.retrieval.phase5_graph_validity` |
| `python -m research.phase10_production_gate` | `python -m traffic_eval.gates.phase10_production_gate` |
| `py -3 -m ingestion` | `py -3 -m traffic_corpus.ingestion` |
| `py -3 -m chunking` | `py -3 -m traffic_corpus.chunking` |

## Folder Status

| Folder | Status | Next action |
|---|---|---|
| `traffic_rag/` | Canonical production code | Keep |
| `traffic_eval/` | Canonical eval/research code | Keep |
| `traffic_corpus/` | Canonical corpus code | Keep |
| `tools/` | Canonical maintenance tools | Keep |
| `research/` | Removed | Code moved to canonical packages; notebooks moved to `notebooks/research/` |
| `ingestion/` | Removed | Code moved to `traffic_corpus.ingestion.*`; docs moved under `docs/` |
| `chunking/` | Removed | Code moved to `traffic_corpus.chunking.*` |
| `scripts/` | Removed | Code moved to `tools.*`; use `python -m tools...` |
| `embedding/` | Thin app/demo helpers | Either keep as public demo package or move under `traffic_eval.retrieval` later |
| `research_thamkhao/` | Removed | Reference notebooks moved to `notebooks/reference/` |
| `data/laws/eval/research/` | Historical eval outputs | Keep as artifact path unless release process says otherwise |
