# V1 Validity Metadata Campaign Report

Date: 2026-07-04

Decision: `promoted`

## Candidate

- Version: `corpus-v1-validity-candidate-20260704-v8`
- Fingerprint: `8f54b275119790807577223272239413559965b5fac2040a9785e12d748a2a44`
- Chunk rows: 4,825
- Unique chunk IDs: 4,825
- Documents: 12
- Verified effective dates: 4,824
- Explicit conditional/unverified chunks: 1
- Amendment texts ingested: ND-241-2026, TT-105-2026-BCA, TT-13-2025-BCA, TT-51-2025-BCA, ND-238-2026.
- Approved split-source handling: LAW-TTATGTDB-2024 and TT-13-2025-BCA split PDFs are disambiguated deterministically.

## Validation

- Inventory gate with expected 12 documents and 4,825 chunks: passed.
- Campaign-focused tests: 96 passed.
- Candidate release manifest validation: passed.
- Release warm-load and citation canary through `current`: passed.
- Final promoted state: `corpus-v1-validity-candidate-20260704-v8`.

## Citation canary

- `ND-241-2026::dieu_26::khoan_1::0197` resolves to effective date `2026-07-01`.
- `TT-105-2026-BCA::dieu_6::khoan_1::0024` resolves to effective date `2026-07-01`.
- The four chunks implementing clauses 1–3 of amended Article 6 in TT-105 resolve to the delayed effective date `2027-07-01`; the canary checked `TT-105-2026-BCA::dieu_1::khoan_1::0003`.
- `TT-13-2025-BCA::dieu_14::khoan_1::0180` resolves to effective date `2025-03-01`.
- `TT-51-2025-BCA::dieu_3::khoan_1::0015` resolves to effective date `2025-07-01`.
- `ND-238-2026::dieu_20::khoan_1::0127` resolves to future effective date `2026-08-15`.
- Three NĐ-238 provisions concerning driver-image recording resolve to `2028-01-01`; the canary checked `ND-238-2026::dieu_7::khoan_1::diem_c::0015`.
- Three NĐ-238 provisions concerning passenger-compartment image recording resolve to `2029-01-01`; the canary checked `ND-238-2026::dieu_7::khoan_1::diem_d::0017`.
- `ND-168-2024::dieu_32::khoan_1::diem_a::0581` remains `null` and fail-closed as conditional/unverified.

## Independently reviewed exceptions retained

- Luật Đường bộ: points a/b clause 2 Article 42, Article 43, Article 50,
  and clause 1 Article 84 resolve to 2024-10-01.
- Luật Trật tự, an toàn giao thông đường bộ: clause 3 Article 10 resolves
  to 2026-01-01.
- Nghị định 168 delayed provisions resolve to 2026-01-01.
- The OCR-combined conditional Article 32 chunk resolves to null/unverified.
- Thông tư 79 transition end dates resolve to 2025-12-31 and 2026-12-31.

## Remaining caveats

- ND-241-2026, TT-105-2026-BCA, TT-51-2025-BCA, and ND-238-2026 are official PDFs
  with OCR-derived text. The splitter now recognizes OCR/ASCII article headings,
  but accent noise remains and should be cleaned before treating amendment
  semantic retrieval as high quality.
- No live backend `/health/ready` or `/v1/citations/resolve` smoke was run because
  this pass used direct local corpus/citation resolver canary.
- Full repository test suite was not rerun after the final amendment-ingest changes;
  prior full run had unrelated existing failures outside this campaign.

## Promotion result

`corpus-v1-validity-candidate-20260704-v8` is promoted as `current`.
The previous `in_force_as_amended_corpus_incomplete` hold and the delayed-date
metadata gaps are resolved. OCR accent cleanup remains a retrieval-quality
improvement and is not a validity-metadata blocker.
