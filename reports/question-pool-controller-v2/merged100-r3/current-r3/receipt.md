# Current question controller receipt — current-merged100-r3

## Result

27 questions are admitted to the current TRAIN dataset. The current controller has 100 lifecycle rows; 3 reviewed rows are blocked by gates and 70 are not revalidated in this revision.

- Questions: 100; source-valid: 30; gate-valid: 27; TRAIN-admitted: 27; blocked: 73.
- Training pairs: 123 (positive: 27, negative: 96); maximum encoded pair: 351/384 tokens.
- Admitted question IDs: unified37-pilot-b01-001, unified37-pilot-b01-002, unified37-pilot-b01-003, unified37-pilot-b01-004, unified37-pilot-b01-005, unified37-pilot-b01-006, unified37-pilot-b01-007, unified37-pilot-b01-008, unified37-pilot-b01-009, unified37-pilot-b01-010, unified37-pilot-b01-011, unified37-pilot-b01-012, unified37-pilot-b01-013, unified37-pilot-b01-014, unified37-pilot-b01-015, unified37-pilot-b01-016, unified37-pilot-b01-017, unified37-pilot-b01-018, unified37-pilot-b01-019, unified37-pilot-b01-021, unified37-pilot-b01-023, unified37-pilot-b01-025, unified37-pilot50-026, unified37-pilot50-027, unified37-pilot50-038, unified37-b02-a-030, unified37-b02-a-041.
- Provider calls: 0; Gold/test question text opened: no.

## Limits

This admits data to the reranker training dataset; it does not train or promote a model. Source review covered the cited PDF page spans only, not whole-document OCR approval or current legal validity. Blocked questions are not in the training export.

See `current-controller.json`, the controller manifest, and `train-pair-provenance.jsonl` for hashes and source lineage.
