# TRAIN431 evaluation-v2 candidate PDF binding audit

This deterministic audit corrects an earlier workspace scan that missed ignored PDF files. It binds candidate rows through `data/laws/unified37/v1/sources.jsonl`, verifies the referenced PDF hash, checks physical-page bounds, and searches the PDF text layer for the exact normalized quote.

- Candidate units: **44**
- Hash and page-bound checks: **44/44**
- Exact quote found in target-page text layer: **16**
- Scanned page(s), visual check still required: **26**
- Text layer present but exact quote not found: **2**

This report does not certify source suitability, OCR correctness for scanned pages, amendment/current-law closure, semantic novelty, split eligibility, question authoring, or candidate-pool readiness. Visual status remains `NOT_REVIEWED_BY_THIS_AUDIT`; only a separate review receipt may change that status in a derivative.

No locked test content was read. No provider calls, optimizer steps, question/pool authoring, or source/train/evaluation mutations occurred.
