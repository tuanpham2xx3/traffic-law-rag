# Split resolution for 235 uniquely source-bound questions

Command: `py -m tools.data.question_pool_split_resolution --output reports/question-pool-split-resolution-v2`.
Verification: 4 focused tests PASS, including Gold inherited through another
family in the same relation component and missing-component fail-closed behavior.
No API calls, source mutations, admission or registry rewrites occurred.

Inputs are the source-rebind-v4 pinned source/split/Gold inputs plus the core P1
and expansion component registries. Every source-rebind input/output hash is
verified. Explicit Gold families are rebuilt from all pinned Gold input bytes;
any component containing Gold/heldout/validation/test takes protection priority.

Of 235 questions, 132 are retained package members and 103 are newly source-
eligible only. Existing relation-component evidence supports TRAIN split for
86 rows directly. Four further rows have a family-as-group claim that differs
from their unique authoritative TRAIN relation component; the ledger proposes
the actual component ID without mutating source-rebind-v4. All remaining 145
rows stay pending: 94 have existing quarantine components, 51 have group/component
mismatches requiring resolution. No protected-component conflicts were found
within these 235 rows. That does not certify labels, scope or runtime visibility.

Among the 103 NEW rows: 30 directly match existing TRAIN components, 2 can use
the unique existing TRAIN relation component after recording the proposed group
revision, 21 have quarantine components, and 50 have unresolved group/component
mismatches. Thus only 32 have an existing TRAIN-component path; none can be
admitted without current semantic, labels, runtime and revision-bound split
proof. The other 71 cannot currently freeze as TRAIN. `relation-resolution-jobs`
contains 87 distinct family jobs across retained and new pending rows.

The apparent absence from frozen P1 is not generally absence of a family:
all 55 mismatches in v1 already had matching registry components. Core source
rebinding retained some old family-as-group IDs instead of the component root.
For example LAW-TTATGTDB-2024::dieu_49 belongs to the existing TRAIN component
LAW-TTATGTDB-2024::dieu_47. ND-166-2024::dieu_13 belongs to quarantine component
ND-166-2024::dieu_11, so replacing its group cannot authorize TRAIN. The admitted
boundary supplement ND156 Điều29 has a local TRAIN claim but its existing
`new::ND-156-2024::dieu_29` component remains quarantine; preserve the distinction
between historical package membership and renewed split certification.

For the broader source-body inventory, 4,769 of 4,770 split-pending bodies
explicitly have quarantine split; only one lacks a split claim. These are not
eligible simply because P1 lacks a TRAIN assignment. The expansion registry
assigns `new::family` components with `new_source_requires_labeling`; this is a
pending source-family relation/label decision, not a TRAIN component. The 364
group-pending bodies likewise require authoritative group linkage, not a new
group invented from document or article ID.

V1 is preserved as superseded: v2 adds a deterministic proposed group correction
only when the family occurs in exactly one existing unprotected TRAIN component.
No new TRAIN component or split is assigned from absence. Downstream decisions
must pin this ledger and record group revisions before reuse; source-rebind-v4
remains immutable. Semantic denominator review can continue independently.
