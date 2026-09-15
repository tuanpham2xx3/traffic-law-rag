# Corpus clean v2 workspace

This is an isolated, reviewable corpus workspace. The original PDFs are immutable copies in `sources/pdfs/`.

- `documents/normative/`: law text only, eligible for a future normative index.
- `documents/forms_raw/`: appendix/form pages, deliberately excluded from the normative index.
- `documents/forms_normalized/`: empty until form review is complete.
- `documents/tables_semantic/`: approved semantic table facts only.
- `review/pending/`: unresolved table/form review material; never build from this directory.
- `manifests/corpus_source_manifest.yaml`: the only build allowlist.

TT-51 p.4 preserves the PDF duplicate STT 16 in provenance but uses semantic STT 17 for Lai Châu.
No production runtime corpus or current/previous release was modified by this migration.
