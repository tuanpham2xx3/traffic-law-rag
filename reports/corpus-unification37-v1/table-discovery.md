# Table discovery - unified37

{"documents": 37, "pipe_blocks": 307, "separator_tables": 217, "documents_with_candidates": 16}

Codex; provider calls = 0; Gold/test unopened. Pipe blocks are candidates, not certified logical tables. Source bytes and historical artifacts unchanged.

| Document | Group | Pipe blocks | Header/separator | Sidecar rows by artifact |
| --- | --- | ---: | ---: | --- |
| 08-VBHN-BTC-2023 | base19 | 0 | 0 | 64; 6 |
| LAW-DUONGBO-2024 | base19 | 0 | 0 | 2 |
| LAW-TTATGTDB-2024-P1 | base19 | 0 | 0 |  |
| LAW-TTATGTDB-2024-P2 | base19 | 0 | 0 |  |
| ND-165-2024 | base19 | 0 | 0 |  |
| ND-166-2024 | base19 | 0 | 0 |  |
| ND-168-2024 | base19 | 0 | 0 |  |
| ND-238-2026 | base19 | 0 | 0 |  |
| ND-241-2026 | base19 | 0 | 0 | 51; 6 |
| TT-105-2026-BCA | base19 | 0 | 0 | 1; 1 |
| TT-11-2024-BGTVT | base19 | 0 | 0 |  |
| TT-13-2025-BCA-P1 | base19 | 0 | 0 | 4; 4 |
| TT-238-2016-TT-BTC | base19 | 0 | 0 | 64; 5; 5 |
| TT-40-2025-BXD | base19 | 0 | 0 |  |
| TT-47-2024-BGTVT | base19 | 0 | 0 | 18; 33 |
| TT-51-2025-BCA | base19 | 0 | 0 | 35; 1 |
| TT-55-2022-TT-BTC | base19 | 0 | 0 | 59; 5 |
| TT-65-2024-BCA | base19 | 0 | 0 | 2; 2 |
| TT-79-2024-BCA | base19 | 0 | 0 | 278; 9 |
| ND-151-2024-PART1 | expansion18 | 10 | 6 |  |
| ND-156-2024 | expansion18 | 14 | 10 |  |
| ND-158-2024-PART1 | expansion18 | 49 | 40 |  |
| ND-176-2024 | expansion18 | 0 | 0 |  |
| ND-184-2025-PART1 | expansion18 | 4 | 3 |  |
| ND-218-2026-PART1 | expansion18 | 0 | 0 |  |
| ND-218-2026-PART2 | expansion18 | 21 | 19 |  |
| ND-236-2026-PART1 | expansion18 | 6 | 5 |  |
| ND-67-2023 | expansion18 | 54 | 29 |  |
| TT-12-2025-BCA-PART1 | expansion18 | 56 | 41 |  |
| TT-12-2025-BXD-PART1 | expansion18 | 13 | 11 |  |
| TT-14-2025-BXD-PART1 | expansion18 | 35 | 28 |  |
| TT-14-2025-BXD-PART2 | expansion18 | 6 | 5 |  |
| TT-155-2025-BTC | expansion18 | 1 | 1 |  |
| TT-17-2026-BXD-PART1 | expansion18 | 31 | 14 |  |
| TT-17-2026-BXD-PART2 | expansion18 | 2 | 1 |  |
| TT-19-2026-BXD-PART1 | expansion18 | 4 | 3 |  |
| TT-73-2024-BCA | expansion18 | 1 | 1 |  |

## Binding recommendations

- Bind exact Markdown hash, block hash/lines, PDF hash and verified page; doc_id or tc_page alone is insufficient.
- Carry caption, units, multi-level headers, parent category, exceptions and notes into every numeric fact; retain row-to-page mappings.
- Stitch fragments only after header/column alignment; retain repeated-header and merged-cell transformation provenance.
- Separate form schema from numeric normative facts; letterhead, signatures and blank forms are false-table candidates.
- Reconcile historical sidecars against exact current PDF/edition and normative/appendix scope before reuse; preserve historical statuses and user approval.
- No pipe block does not prove no PDF table. Numeric/form classification is lexical triage only.

## Schemas and provenance

- `C:/PROJECT/GP-corpus-clean-v2/data/laws/workspace_v2/documents/tables_semantic/approved_table_facts.jsonl`; sha256 `b2c84ba4e9ff4b9b0d984e18adeed3e838c7f576a162f4c8376a1350991ab70b`; 582 rows; fields: caption, category, confidence, doc_id, embedding_text, evidence, fact_id, fact_text, notes, operations, page_end, page_start, pages, raw_cells, review_status, row_key, schema_fields, section, source_cells, source_corrections, source_md, source_pdf, subject, synthetic_values, table_id, table_type, values, verification_evidence, warnings.
- `C:/PROJECT/GP/data/laws/curation/tables_v1/all_20260909/table_manifest.jsonl`; sha256 `6ae5aa4eb530c47604d09a5030449adad5b4a9cc17541702eedf7a42856a2d49`; 59 rows; fields: accepted_regions, caption, column_groups, doc_id, expected_row_count, extraction_table_counts, fact_count, header_inferred, mode, normalized_rows, observed_row_count, pages, preamble, raw_header, raw_page_row_counts, raw_page_rows, review_status, row_page_map, sample_row_labels, semantic_header, source_corrections, source_hash, source_md, source_pdf, stitch_operations, synthetic_rows, table_id, table_type, visual_corrections.
- `C:/PROJECT/GP-corpus-clean-v2/data/laws/workspace_v2/review/fee_six_pipeline/tables/semantic/table_manifest.jsonl`; sha256 `4259e11adaf644d17ea666689fe38b525fee7772ce6108d73b2ff7ffa72aa75d`; 16 rows; fields: columns, doc_id, fact_count, pages, review_status, row_count, source, table_id, title, warnings.
- `C:/PROJECT/GP-corpus-clean-v2/data/laws/workspace_v2/review/fee_six_pipeline/tables/semantic_second/table_manifest.jsonl`; sha256 `50f0468c041eab99433632dae2195269855e64e0edef59d5ce789ebf659de8f9`; 5 rows; fields: columns, doc_id, fact_count, pages, review_status, row_count, source, table_id, title, warnings.

## Checkpoint and limits

Small hard numeric rendering example: `TT-155-2025-BTC::L116`, source SHA256 `0108f2da9560aed87b52f2bd4b3289bbb82a87798909544a213ef3b16858f9fe`, lines 116–130; page marker 6. Row I.1 has 350.000 / 100.000 for regions I / II, unit `đồng/lần/xe` from line 113. A useful derived fact must retain the new-registration-and-plate action, car category, explicit exceptions to items I.2/I.3, both region headings and the unit. Resolve region definitions from surrounding articles before treating the row as self-contained. This is a source-relative rendering proposal, not new approval or legal validity verification. Row I.2 is an optional second example preserving the 9-seat threshold and pick-up inclusion.

Artifact totals are independent: approved semantic facts 582 rows; historical all-table manifest 59 logical tables; fee_six semantic manifest 16 rows and semantic_second 5 rows. They overlap and must not be summed. The historical 59-table bundle itself includes pending review statuses; its title is not approval evidence.

Read AGENTS.md, all-table review bundle 2026-09-09 and fee_six semantic manifests. JSON records exact source hashes/paths, line/block hash, page marker, header, columns, first rows, context, risks and sidecar pointers/statuses. Page markers are locators only. Base normative Markdown may omit appendix pages retained in semantic artifacts; do not compare these syntax counts to historical logical table totals as completeness. No PDF visual verification performed. Existing appendix approvals and legal d/d-bar decisions not reopened. Next: main worker binds numeric table to PDF edition/page and renders a derived semantic example.
