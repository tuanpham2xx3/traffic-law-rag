# Corrected latest-admission split lineage

Supersedes split-resolution-v1 through v5. Command:
`py -m tools.data.question_pool_split_resolution --output reports/question-pool-split-resolution-v6`.
Combined focused verification: 12 PASS. No API calls or existing artifact edits.

The latest source-relative-wave24-train-admission-v2 manifest output hashes are
verified, including actual 132 admitted rows, split decisions and document
relation registry. Actual candidate source_groups supersede stale historical
`new::family` quarantine assignments for existing admitted families. Document
relation groups expand across all current canonical families of their member
documents. Explicit Gold inputs and frozen protected component membership still
take priority; this is never permission to move Gold into TRAIN.

235 source-bound rows have explicit split dispositions. All 132 retained package
members have an existing TRAIN-component path, although current semantic/label/
runtime recertification remains required. Among 103 new rows, 30 match existing
TRAIN groups and two have a unique authoritative TRAIN group correction; 71
remain pending (50 group mismatch and 21 existing quarantine). Across all 235,
86 groups match directly and 78 require a proposed group/split lineage correction.
The pending jobs now comprise 13 distinct canonical families, not the previous
87. This correction is caused by consulting the latest admission lineage rather
than treating old train-split-v2 as final authority.

The 71 pending rows cannot acquire TRAIN by absence or by copying membership
from a different family. Existing quarantine relation components remain binding
until source/article relation closure has evidence-backed reconciliation. All
164 TRAIN-component paths still need current semantic/label/runtime proof; no
row is newly admitted here. Old source-rebind-v4 remains immutable: downstream
must record proposed group revisions against this pinned ledger.

Final usable artifact: v6. v3-v5 were intermediate investigations; v6 adds an
explicit input hash for the actual latest admitted train.jsonl. The initial v2
conclusion that some retained rows lacked a TRAIN path is superseded by actual
admission-candidate relation evidence. No production contamination is inferred.
