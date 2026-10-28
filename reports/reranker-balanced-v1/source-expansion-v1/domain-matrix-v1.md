# Road-law source expansion domain matrix

Status: discovery checkpoint; no source in this matrix is automatically train-eligible.

| Domain | Current disposition | Source family / reason |
|---|---|---|
| Core road rules and road infrastructure | already covered | `35/2024/QH15` and current corpus; heldout closure remains unchanged |
| Road-traffic safety rules | already covered plus expansion candidate | `36/2024/QH15` covered; `151/2024/NĐ-CP` lineage downloaded for implementing details |
| Administrative sanctions and licence points | already covered / Gold-blocked | `168/2024/NĐ-CP`; do not reuse for TRAIN |
| Registration and plates | already covered plus fee expansion | `79/2024/TT-BCA` Gold-blocked; `155/2025/TT-BTC` is a separate fee candidate |
| Patrol, control and violation handling | Gold-linked amendment lineage, TRAIN blocked | `73/2024/TT-BCA` is explicitly amended by canonical TT13 Article11, whose14 chunks and frozen registry component are Gold-blocked; cleanup may continue, capacity may not count it |
| Driving tests, licence issuance/exchange and international licences | independent expansion candidate | `12/2025/TT-BCA` downloaded |
| Driver training and legal-knowledge certificates | independent expansion lineage | `14/2025/TT-BXD` + `17/2026/TT-BXD` downloaded |
| Vehicle load, road-size limits and permits | independent expansion lineage | `12/2025/TT-BXD` + `19/2026/TT-BXD` downloaded |
| Road transport operations | independent expansion lineage | `158/2024/NĐ-CP` + `218/2026/NĐ-CP` downloaded |
| Plate auctions | independent expansion candidate | `156/2024/NĐ-CP` |
| Compulsory motor-vehicle liability insurance | independent expansion candidate | `67/2023/NĐ-CP` |
| Inspection procedure and technical standards | already covered | `47/2024/TT-BGTVT`, `08/2023/TT-BGTVT`, and related locked corpus sources |
| Inspection service prices | already present in candidate corpus | `40/2025/TT-BXD` was detected by the identity audit and is excluded from the new-source wave; older consolidated price text is not presumed train data |
| Registration and plate fees | independent expansion candidate | `155/2025/TT-BTC`; supersedes using a consolidation as a shortcut |
| Sanction/auction fund administration | candidate but low end-user priority | `176/2024/NĐ-CP`; retain for breadth review, not automatic quota |
| Public forms and appendices | separate supporting material | never count blank forms as normative proposition coverage |

Official discovery evidence and dates are recorded in the two downloader configs and immutable source ledgers. Relation, duplicate, amendment and Gold closure still precede OCR and proposition authoring.

2026-10-28 correction: TT73's initial candidate disposition was replaced after
source/canonical-family/split/component-registry verification, recorded in
`source-relation-dispositions-v1.json`. No TRAIN item had been admitted. OCR
cleanup is a separate source-review activity; this does not release Gold bans.
