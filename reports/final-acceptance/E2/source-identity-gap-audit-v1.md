# Source identity gaps: read-only audit v1

Date: 2026-10-04. No corpus, Gold, candidate or serving configuration modified;
no model calls. Both persistent canonical misses have substantive text in the
pinned corpus. They are different problems, not evidence that two laws are absent.

## Fixed inputs

- Corpus: `reports/v83-quality-improvement/production-corpus/corpus_v1_chunks.jsonl`,
  5612 rows; SHA256 `f32e3c3adb2ae04fbc9654bfcc18ca7d952cde4a0054d99b00e4ab34aed63a9e`.
- Gold dev SHA256 `881fa38cdbb55bbd3c7a45e1d3c9ac44b1ee1bfdbc31781c10641b2f55a82cea`;
  validation SHA256 `b90b91c48b3206313dca432e8f1b9c180899632b1991696454671eff6df2f528`.
- Fresh runs remain frozen; neither canonical score nor denominator was repaired
  after seeing this audit. This report does not establish current legal validity.

## 1. TT65 Điều 6 khoản 4: missing OCR heading, body misassigned

Gold references `TT-65-2024-BCA::dieu_6::khoan_4::0028`. No canonical clause-4
chunk exists in the live 5612-row corpus. The simulation body survives inside
`TT-65-2024-BCA::dieu_6::khoan_3::diem_e::0027`, pages 3–4:

> Thời gian kiểm tra không quá 10 phút. Bài kiểm tra được thiết kế dưới dạng 10 câu hỏi mô phỏng các tình huống giao thông

> Người dự kiểm tra đạt từ 35/50 điểm trở lên là đạt yêu cầu.

The exact simulation subspan is codepoints `[519,1045)` of the containing text;
SHA256 `a94e5348cacba3c5daa9339a3ad8b5f0b7e3e297179a7423f2bf6fbf8336db46`.
Whole text SHA256 `c14bb9b39a8a2b8ef1b608c8129b56d708c50d38a95d65af6fec4a4b842567e8`.

Prior source audit `reports/v83-quality-improvement/tt65-structure-audit-v1/audit.json`
SHA256 `07a6c6b8062471e8a7cfd2ddc515b8c83b76aafb30bf61d99e31f2b3227eb054`
traces the omission back to CLEAN and normative markdown, before chunking.
Normative markdown SHA256 `6817f5bab769650f9a26e31de884514a8319c3a5b2f70c84a2cc19d5865cedcf`.
Original PDF `data/laws/raw/LAW-TTATGTDB-2024_bundle/TT-65-2024-BCA.pdf`
SHA256 `99cb46231e3f555ae7c8949ff89445412cbfebc91452aa64b4c783b4252990e0`.
The prior rendered full physical/printed page 4 was visually rechecked in this
audit: it explicitly starts with `4. Thời gian, kết cấu bài kiểm tra và kết quả
kiểm tra kiến thức pháp luật theo mô phỏng đạt yêu cầu:` and separates clause 5.

An existing **unpromoted** heading candidate splits this body into
`TT-65-2024-BCA::dieu_6::khoan_4::0060`; candidate corpus SHA256
`0b76514fd2987e6d5b085e8c1a6a3e025efd448e6b46295f6c9cc83069cf9f21`, 5613 rows.
It is not the serving corpus used by either fresh run.

Safest next experiment: either hash-guarded subspan locator overlay, or a versioned
OCR-heading/split correction with independently reviewed identity migration and
reretrieval. Do not relabel all of clause3(e) as clause4, invent the historical
0028 identity, silently alter fresh metrics, or infer applicability after TT105.

## 2. ND168 Điều 50: wrong clause in Gold target, not absent body

Case `gqv2_val_040_rental_driver_license_requirements` is misleadingly named.
Its actual question concerns **integrated motorcycle/car GPLX point deduction**,
not rental requirements. Gold targets clause2(d/đ) IDs 0935/0936; the actual
matching content is **clause1(d/đ)**, not clause2.

Matching corpus records:

- `ND-168-2024::dieu_50::khoan_1::diem_d::1044`, page metadata 103–104;
  text SHA256 `01598c94e7004aec9b35faf7cc96f4767426a72bf4ebc526b0407d6a2f4ebba8`.
  Exact excerpt: `d) Trường hợp giấy phép lái xe tích hợp giấy phép lái xe không thời hạn (xe mô tô, xe tương tự xe mô tô) và giấy phép lái xe có thời hạn`.
  The rest explicitly assigns the non-expiring or expiring component according
  to motorcycle versus car/specified four-wheel vehicle used in the violation.
- `ND-168-2024::dieu_50::khoan_1::diem_dd::1045`, page metadata 103–104;
  text SHA256 `c27cafb08c658cb21c948df9f8f29a08364173fdbd09dca3a57c1aaecd98716a`.
  Exact body after carried clause heading:
  `đ) Không trừ điểm giấy phép lái xe khi giấy phép lái xe đó đang trong thời`
  newline `hạn bị tước quyền sử dụng giấy phép lái xe.`

Normative source in the original corpus workspace:
`C:/PROJECT/GP-corpus-clean-v2/data/laws/workspace_v2/documents/normative/ND-168-2024.md`,
SHA256 `788e024aaaf9e332552b811466cd9e7b64a34cec8bf00ae9a7f322deb14e33b9`.
It places these points after `1. Nguyên tắc trừ điểm giấy phép lái xe` and before
`2. Thẩm quyền trừ điểm giấy phép lái xe`.

Original PDF `data/laws/raw/LAW-TTATGTDB-2024_bundle/ND-168-2024.pdf`, 111 pages;
SHA256 `7bb11b939d162499ab404aa41a940cce05dbf071d9cbae7a8898b00d4b4a48bd`.
Full physical/printed pages 103 and 104 were rendered with PyMuPDF (Poppler
not on PATH) and visually inspected using the PDF skill. Page103 explicitly
opens article50 clause1; page104 continues its points c,d,đ, then opens clause2
on authority and clause3 on procedure. This corroborates the clause1 location.

Safest fix: a separately versioned, independently audited Gold target correction
to the clause1(d/đ) records, preserving the original question ID/history and
recomputing a new benchmark edition. Canonical clause2→clause1 must **not** be
collapsed globally as an alias; it is a substantive locator correction. Keep the
current fresh scores unchanged. PDF/source attestation supports these locations,
not a general assertion that all OCR or date-validity metadata is correct.
