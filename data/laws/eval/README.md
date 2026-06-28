# Evaluation Artifacts

This folder stores historical and generated evaluation outputs. Some nested
paths include names such as `research/` because they were produced before the
package cleanup. Treat those names as artifact paths, not Python import paths.

Use canonical Python packages for new runs:

- `traffic_eval.*` for evaluation, gates, campaigns, and gold tooling.
- `traffic_corpus.*` for ingestion, chunking, and corpus metadata.
- `traffic_rag.runtime.*` for production runtime helpers.

