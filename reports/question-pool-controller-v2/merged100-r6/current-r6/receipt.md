# Current question controller receipt — current-merged100-r6

## Result

98 questions are admitted to the current TRAIN dataset. The current controller has 100 lifecycle rows; 2 reviewed rows are blocked by gates and 0 are not revalidated in this revision.

- Questions: 100; source-valid: 100; gate-valid: 98; TRAIN-admitted: 98; blocked: 2.
- Training pairs: 455 (positive: 98, negative: 357); maximum encoded pair: 376/384 tokens.
- Admitted question IDs: unified37-pilot-b01-001, unified37-pilot-b01-002, unified37-pilot-b01-003, unified37-pilot-b01-004, unified37-pilot-b01-005, unified37-pilot-b01-006, unified37-pilot-b01-007, unified37-pilot-b01-008, unified37-pilot-b01-009, unified37-pilot-b01-010, unified37-pilot-b01-011, unified37-pilot-b01-012, unified37-pilot-b01-013, unified37-pilot-b01-014, unified37-pilot-b01-015, unified37-pilot-b01-016, unified37-pilot-b01-017, unified37-pilot-b01-018, unified37-pilot-b01-019, unified37-pilot-b01-020, unified37-pilot-b01-021, unified37-pilot-b01-022, unified37-pilot-b01-023, unified37-pilot-b01-024, unified37-pilot-b01-025, unified37-pilot50-026, unified37-pilot50-027, unified37-pilot50-028, unified37-pilot50-029, unified37-pilot50-030, unified37-pilot50-031, unified37-pilot50-032, unified37-pilot50-033, unified37-pilot50-034, unified37-pilot50-035, unified37-pilot50-036, unified37-pilot50-037, unified37-pilot50-038, unified37-pilot50-039, unified37-pilot50-040, unified37-pilot50-041, unified37-pilot50-042, unified37-pilot50-043, unified37-pilot50-044, unified37-pilot50-045, unified37-pilot50-046, unified37-pilot50-047, unified37-pilot50-048, unified37-pilot50-049, unified37-pilot50-050, unified37-b02-a-008, unified37-b02-a-013, unified37-b02-a-016, unified37-b02-a-018, unified37-b02-a-019, unified37-b02-a-022, unified37-b02-b-001, unified37-b02-b-002, unified37-b02-b-004, unified37-b02-b-005, unified37-b02-b-007, unified37-b02-b-008, unified37-b02-b-009, unified37-b02-b-010, unified37-b02-b-011, unified37-b02-b-012, unified37-b02-b-013, unified37-b02-b-015, unified37-b02-b-016, unified37-b02-b-017, unified37-b02-a-026, unified37-b02-b-018, unified37-b02-b-019, unified37-b02-b-020, unified37-b02-b-021, unified37-b02-b-022, unified37-b02-b-023, unified37-b02-b-025, unified37-b02-a-029, unified37-b02-a-030, unified37-b02-a-032, unified37-b02-a-033, unified37-b02-a-034, unified37-b02-a-035, unified37-b02-a-036, unified37-b02-a-037, unified37-b02-a-039, unified37-b02-a-040, unified37-b02-a-041, unified37-b02-a-042, unified37-b02-b-027, unified37-b02-b-029, unified37-b02-a-050, unified37-b02-b-031, unified37-b02-b-032, unified37-b02-b-033, unified37-b02-b-034, unified37-b02-b-035.
- Provider calls: 0; Gold/test question text opened: no.

## Limits

This admits data to the reranker training dataset; it does not train or promote a model. Source review covered the cited PDF page spans only, not whole-document OCR approval or current legal validity. Blocked questions are not in the training export.

See `current-controller.json`, the controller manifest, and `train-pair-provenance.jsonl` for hashes and source lineage.
