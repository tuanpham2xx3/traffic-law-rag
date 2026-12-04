# All33 unresolved relation quarantine audit v1

## Result

- Unresolved relation rows: **340**.
- Mapped rows with all affected families quarantined: **325**.
- Mapped rows touching candidate families: **0**.
- Rows with no affected-family binding: **15**.
- Rows with mapped families not fully quarantined: **0**.

The 325 mapped rows are fail-closed in the current component proposal. The other 15 have no affected-family binding, so their effect scope is not proven quarantined. A conservative proposal quarantines candidate components in 4 target instruments; it covers 99 unique components and 657 component candidate-unit counts (some units may be counted with their component). It is not integrated into r5 or the split/allocation.

No authoring or TRAIN admission is authorized. The semantic denominator, full duplicate closure, and split freeze remain incomplete.

## Proposed target scopes

- `ND-151-2024`: 16/31 candidate components, 380 candidate-unit count; target provisions: tên Chương V.
- `ND-67-2023`: 38/84 candidate components, 433 candidate-unit count; target provisions: Mẫu số 3 Phụ lục X, Phụ lục II, Phụ lục III, Phụ lục IV, Phụ lục IX, Phụ lục VIII, Phụ lục X, tiêu đề Chương IV, tiêu đề Mục 2 Chương IV, tiêu đề Mục 4 Chương IV, tên Nghị định.
- `TT-12-2025-BCA`: 37/62 candidate components, 347 candidate-unit count; target provisions: whole instrument except expressly retained provisions.
- `TT-155-2025-BTC`: 8/10 candidate components, 29 candidate-unit count; target provisions: Số TT II Biểu mức thu, Số TT III Biểu mức thu.

## Input hashes

- `reports/all33-coverage-v2-r5/03-components/unresolved-relations.jsonl`: `1f275b724ebc2af48cd7e6750df7e2e8c9c4c64b89eef64a16ddaa6eaa9ff04b`
- `reports/all33-coverage-v2-r5/03-components/components.jsonl`: `569027cebe691d62eafef8929ba2c4f4f1e12826afcddf467f909ae1d5f6d342`
- `reports/all33-coverage-v2-r5/03-components/unit-membership.jsonl`: `a1980cc3530e2e3f6664dfd0843a95c5911d7d020be05de80654d00e129161f7`
- `reports/all33-coverage-v2-r5/03-components/manifest.json`: `98dd92a62ad721d1d4afd3346ad3e1156ae2e8bc922b80504b119868aac69cc8`

## Row-level evidence

`relation-audit.jsonl` contains all relation rows; `conservative-quarantine-proposal.json` lists component IDs for a later derivative.
