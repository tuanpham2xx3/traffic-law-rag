# NĐ135 relation-chain checkpoint

**Status:** scoped relation chain verified; global 33-instrument closure remains blocked.

## Verified chain

1. NĐ38/2024 Article 60 amends NĐ135/2021 and adds Fisheries scope, including Appendix X. Official PDF: pages 69 and 71; local PDF SHA-256 is pinned in `evidence.json`.
2. NĐ184/2025 Article 21 expressly says it amends NĐ135 as amended by NĐ38/2024, and changes provisions in Articles 9, 12, 15 and 18. The official Công báo PDF was reviewed at its printed pages 39–41. Its corpus PDF hash is recorded; local text extraction was not independently matched in this checkpoint.
3. NĐ61/2026 Article 23 repeals NĐ135/2021, Article 60 of NĐ38/2024, and Article 21 of NĐ184/2025, effective 2026-04-01. Official PDF page 21 (printed page 23); local bytes and hash verified.

This corrects the earlier narrow framing that only needed NĐ38 context: a later replacement/repeal must be part of the same edition chain. It also means historical NĐ135/NĐ38/NĐ184 text must not be presented as the current rule after 2026-04-01 without an explicitly historical scope.

## Gate result

- Scoped NĐ135 chain: **PASS** for identity and listed relation payload.
- Global incoming/outgoing closure across the 33 corpus instruments: **NOT PASS**.
- New split / new question batch / TRAIN admission: **not issued**.
- Provider calls: **0**.

Verification command:

```powershell
py -3 reports/unified37-33-relation-closure-audit-v3/ND-135-closure/verify_evidence.py
```

The older v2 audit remains immutable. This checkpoint does not promote external documents into corpus or change Gold, heldout, or TRAIN data.
