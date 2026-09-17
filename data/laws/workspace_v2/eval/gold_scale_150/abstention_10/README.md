# Insufficient-context benchmark — corrected 10-case split

The current Gold set has 10 genuinely under-specified questions. Retrieval and answer behavior are evaluated separately.

## Retrieval

Best full-corpus hybrid result at top-k 10:

- exact expected-chunk hit: 10/10 = 100%
- supporting-document recall: 10/10 = 100%
- MRR: 0.7893

The retrieval gate still does not pass against full-corpus BM25 because recall is equal, not improved. The former miss `synthetic_984a4139c7e6` was a Gold scope defect: its wording omitted the vehicle type while its expected answer assumed a motorcycle/moped. The question was corrected to name that vehicle family; no retrieval rule was added.

## Answer behavior

`answer_flash_scope_corrected/` filters the previous 12-case Gemini Flash run to the corrected 10-case split, replaces only `synthetic_984a4139c7e6` with a targeted 9Router rerun, and locally recomputes the explicit-insufficiency signal.

- explicit missing fact / conditional branch acknowledgement: 10/10 = 100%
- citation faithfulness: 10/10 = 100%
- expected citation hit: 10/10 = 100%
- mean required-fact coverage: 100%
- bare refusal rate: 0% (conditional guidance is preferred)

These are only 10 reviewed dev cases, and one case was rerun after a Gold correction. The 100% result must not be presented as product accuracy or sealed-holdout performance.
