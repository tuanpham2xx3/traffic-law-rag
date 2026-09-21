# Project boundaries for GP corpus clean v2

## Authoritative workspace

`GP-corpus-clean-v2` is the only source workspace for the v2 corpus, retrieval
runtime, backend, frontend integration, evaluation, and deployment artifacts.
Runtime and deploy code must not read files from the former `C:\PROJECT\GP`
checkout.

The old GP repository is retained only as an archive and research reference.
It is not deleted, imported at runtime, mounted in production, or used as a
fallback data source.

## Runtime boundary

- Corpus inputs and build outputs live below `data/laws/workspace_v2`.
- Backend code and configuration live in this repository.
- Frontend v2 lives below `frontend-v2` and talks to the deployed backend API.
- Production assets live below `/opt/traffic-rag`; no Windows checkout path is
  valid in production.
- PDF sources served for citations are deployment assets copied from the v2
  release set, not files opened from the old repository.

## External services

Gemini/9Router-compatible endpoints are external inference services selected
through environment configuration. They are not source-code or corpus
dependencies on the old GP repository.

## Historical references

Generated evaluations, review records, OCR provenance, and adversarial security
fixtures may contain historical path strings. Those records are inert evidence:
production code never resolves or loads them as dependencies. New executable
code is protected by `tests/test_workspace_v2_isolation.py`.
