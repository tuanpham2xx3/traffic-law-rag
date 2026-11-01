# Current question controller receipt — pilot5 admission

## Result

Five reviewed questions are admitted to the current TRAIN dataset. The current controller has 100 lifecycle rows; the other 95 remain blocked because they were not revalidated in this revision.

- Questions: 100; source-valid: 5; gate-valid: 5; TRAIN-admitted: 5; blocked: 95.
- Training pairs: 25 (positive: 5, negative: 20); maximum encoded pair: 190/384 tokens.
- Admitted question IDs: unified37-pilot-b01-001, unified37-pilot-b01-003, unified37-pilot50-038, unified37-b02-a-030, unified37-b02-a-041.
- Provider calls: 0; Gold/test question text opened: no.

## Limits

This admits data to the reranker training dataset; it does not train or promote a model. Source review covered the cited PDF page spans only, not whole-document OCR approval or current legal validity. The other 95 questions remain blocked and are not in the training export.

See `current-controller.json`, the controller manifest, and `train-pair-provenance.jsonl` for hashes and source lineage.
