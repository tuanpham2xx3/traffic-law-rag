# Kh?m ph? quan h? cho h?p nh?t37 t?p

?? ki?m k? 37 t?p ? 33 v?n b?n chu?n. Codex duy?t c?u tr?c artifact; provider calls =0. Kh?ng s?a ngu?n, kh?ng ch?ng nh?n hi?u l?c hi?n h?nh.

Registry integrated-v10: 533 quan h? ph?p l?; amends=188, replaces=237, repeals=73, adds=35.
Ph? 14/33 v?n b?n trong37 ? ?t nh?t m?t ??u c?nh; kh?ng ph?i ?? ph? ph?p l? to?n corpus.

## Import ?? ngh?

D?ng normalized-registry l?m l?p quan h? ph?p l? l?ch s?, join final-v13 theo edge_id, timeline theo edge_id. Gi? nguy?n quote/hash/trang/PDF/?nh, source/target editions, dates/exception, verdict v? closure. Kh?ng promote v? verified_scope: c?533 final-v13 v?n blocked_no_source_promotion. Eligibility-v2 m? so?n c?u theo nguy?n v?n ? ph?m vi ?? x?t, kh?ng m? closure/hi?u l?c; wave24 ch? admission c?a ch?nh derivative ??. Gi? component/split l?m l?p b?o v? ri?ng, kh?ng g?i c?nh lexical/duplicate l? s?a lu?t.

Thi?u target trong37: ND-135-2021, ND-144-2025.
Thi?u source trong37: ND-105-2025, ND-220-2026, ND-319-2026, TT-108-2026-BCA, TT-117-2026-BTC.

## V? d? c? th?

- ND-184-2025 ?i?u27/kho?n1 ? ND-151-2024 ?i?u7/title: amends; PDF trang45?46; effective_from2025-07-01 theo ?i?u28(1). Ngo?i l? h?t hi?u l?c ?i?u28(2) gi?i h?n ?i?u2, kh?ng t? ?p cho ?i?u27. B?ng ch?ng/hashes ??y ?? trong JSON.
- Legacy validity_overrides: ND-241-2026 ? ND-165-2024; TT-105-2026-BCA ? TT-65-2024-BCA; TT-51-2025-BCA ? TT-79-2024-BCA. L? metadata l?ch s?; ph?i rebind quote/locator/edition tr??c import th?nh verified atomic edges.
- Legacy source review c? transition ND-166-2024 ?i?u27(1) ? ?i?u5(1), m?c2028-12-31; transition ph?i gi? ?i?u ki?n, kh?ng nh?p v?o b? ??m s?a ??i/b?i b?.
- N?236 gi? nguy?n d?n chi?u ?i?u12 c?a PDF+TVPL theo quy?t ??nh user; kh?ng t?i d?ng l?i ngu?n/OCR t? nghi v?n n?i t?i c?.

## Ph?n ch?a x?c minh

- Incoming/outgoing closure for all33 instruments and all external targets
- Fresh PDF image or online authority verification in this task
- Exact rebinding of every historical evidence/target edition to the37 selected file hashes
- Current legal validity as of2026-11-01
- Current TRAIN membership: historical wave24 counts are not current; V72 controller must be checked separately
- Exhaustive provision-level extraction for base19; metadata claims are document-level where no provision witness exists

## B?n ??33 v?n b?n

|Canonical ID|T?p|C?nh ?i|C?nh ??n|
|---|---:|---:|---:|
|08-VBHN-BTC-2023|1|0|0|
|LAW-DUONGBO-2024|1|0|0|
|LAW-TTATGTDB-2024|2|0|0|
|ND-151-2024|1|0|82|
|ND-156-2024|1|0|0|
|ND-158-2024|1|0|275|
|ND-165-2024|1|0|0|
|ND-166-2024|1|0|0|
|ND-168-2024|1|0|0|
|ND-176-2024|1|0|0|
|ND-184-2025|1|44|2|
|ND-218-2026|2|278|0|
|ND-236-2026|1|58|0|
|ND-238-2026|1|0|0|
|ND-241-2026|1|0|0|
|ND-67-2023|1|0|71|
|TT-105-2026-BCA|1|0|0|
|TT-11-2024-BGTVT|1|0|0|
|TT-12-2025-BCA|1|0|1|
|TT-12-2025-BXD|1|0|15|
|TT-13-2025-BCA|1|24|0|
|TT-14-2025-BXD|2|0|32|
|TT-155-2025-BTC|1|0|2|
|TT-17-2026-BXD|2|32|0|
|TT-19-2026-BXD|1|15|0|
|TT-238-2016-TT-BTC|1|0|0|
|TT-40-2025-BXD|1|0|0|
|TT-47-2024-BGTVT|1|0|0|
|TT-51-2025-BCA|1|0|0|
|TT-55-2022-TT-BTC|1|0|0|
|TT-65-2024-BCA|1|0|0|
|TT-73-2024-BCA|1|0|24|
|TT-79-2024-BCA|1|0|0|

## Input/hash v? schema

JSON k?m to?n b? ???ng d?n/hash input,37 file hashes,533 raw historical edges v? dispositions, metadata base c?ng source-review l?ch s?. Fields/schema contract n?m t?i `schema_contract`; b?n ghi ??u l? v? d? ?? operative quote/pages/evidence/temporal/target verification.

### Checkpoint

L?nh: Python read-only JSON/YAML + SHA256; ch? ghi hai file relation-discovery. Gate discovery: PASS; legal closure/current-law/TRAIN promotion: NOT_CERTIFIED. Ti?p theo: importer t?o revision m?i, rebind editions/locators v? t?i ki?m scope ri?ng; kh?ng s?a pin c?.
