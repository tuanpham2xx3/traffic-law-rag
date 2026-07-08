# RF2 Real-corpus Sourcing Plan

Date: 2026-07-07

Status: `draft_sources_not_owner_approved`

This sourcing plan lists candidate real-corpus seeds for RF2. It is not a gold
fixture and does not approve any expected fact, citation, or legal answer.

RF2 target:

```text
minimum: 50 owner-reviewed cases
target: 80 cases
draft sourcing plan: 74 candidate cases across 8 groups
```

## Groups

| Group | Draft Count | Review Priority |
|---|---:|---|
| ND-168 penalty by behavior/vehicle | 18 | High |
| Penalty plus driver-license point deduction | 8 | High |
| Traffic rules from LAW-TTATGTDB-2024 | 14 | Medium |
| Vehicle registration, plate, transfer | 8 | High |
| Inspection, vehicle modification, emissions | 7 | High |
| License point recovery after all points deducted | 5 | High |
| Road infrastructure, connection, construction | 8 | High |
| Validity, transition, refusal | 6 | High |

## Top Seed Candidates

| # | Query Seed | Primary Chunk |
|---:|---|---|
| 1 | `xe may vuot den do bi phat bao nhieu` | `ND-168-2024::dieu_7::khoan_7::diem_c::0164` |
| 2 | `oto vuot den do bi phat bao nhieu` | `ND-168-2024::dieu_6::khoan_9::diem_b::0112` |
| 3 | `xe may khong doi mu bao hiem` | `ND-168-2024::dieu_7::khoan_2::diem_h::0142` |
| 4 | `xe may khong co giay phep lai xe` | `ND-168-2024::dieu_18::khoan_5::diem_a::0395` |
| 5 | `oto khong co giay phep lai xe` | `ND-168-2024::dieu_18::khoan_8::diem_b::0407` |
| 6 | `xe may chay qua toc do tren 20 kmh` | `ND-168-2024::dieu_7::khoan_8::diem_a::0167` |
| 7 | `oto nong do con tren 0 4 bi phat` | `ND-168-2024::dieu_6::khoan_11::diem_a::0115` |
| 8 | `chu xe khong khai bao truoc khi cai tao` | `ND-168-2024::dieu_32::khoan_2::diem_b::0583` |
| 9 | `nhieu loi cung luc thi tru diem the nao` | `ND-168-2024::dieu_50::khoan_2::diem_b::0933` |
| 10 | `khong bi tru diem 12 thang co phuc hoi diem khong` | `ND-168-2024::dieu_51::khoan_2::diem_a::0943` |
| 11 | `quy dinh nao nd168 hieu luc tu 2026` | `ND-168-2024::dieu_53::khoan_2::0982` |
| 12 | `den do co duoc di khong` | `LAW-TTATGTDB-2024::dieu_11::khoan_4::diem_c::0113` |
| 13 | `chuyen lan phai bao truoc khong` | `LAW-TTATGTDB-2024::dieu_13::khoan_2::0147` |
| 14 | `re phai co can bat xi nhan lien tuc khong` | `LAW-TTATGTDB-2024::dieu_15::khoan_2::0168` |
| 15 | `co duoc dung xe tren vach nguoi di bo khong` | `LAW-TTATGTDB-2024::dieu_18::khoan_4::diem_g::0190` |
| 16 | `xe may co duoc di vao cao toc khong` | `LAW-TTATGTDB-2024::dieu_25::khoan_3::0012` |
| 17 | `nguoi di bo qua duong o dau` | `LAW-TTATGTDB-2024::dieu_30::khoan_1::diem_b::0045` |
| 18 | `xe may cho hai nguoi khi nao duoc` | `LAW-TTATGTDB-2024::dieu_33::khoan_1::diem_c::0065` |
| 19 | `bien so dinh danh duoc giu bao lau` | `LAW-TTATGTDB-2024::dieu_36::khoan_3::diem_b::0125` |
| 20 | `thi cong tren duong dang khai thac phai bao dam gi` | `LAW-DUONGBO-2024::dieu_32::khoan_4::0348` |
| 21 | `dau noi vao duong cao toc bao lau co ket qua` | `ND-165-2024::dieu_28::khoan_5::diem_dd::0277` |
| 22 | `ban xe bao lau phai thu hoi dang ky bien so` | `TT-79-2024-BCA::dieu_6::khoan_5::diem_b::0045` |
| 23 | `xe moi co duoc mien kiem dinh lan dau khong` | `TT-47-2024-BGTVT::dieu_4::khoan_3::0029` |
| 24 | `xe may duoi 5 nam co phai kiem dinh khi thai khong` | `TT-47-2024-BGTVT::dieu_27::khoan_1::0226` |
| 25 | `oto bi tru het diem phuc hoi diem can thi gi` | `TT-65-2024-BCA::dieu_6::khoan_5::diem_b::0030` |

## Review Warnings

- ND-168 has OCR noise in some high-money and date chunks. Owner review is
  required for `0112`, `0115`, and `0981`.
- Use `ND-168-2024::dieu_53::khoan_2::0982` for the 2026 effective-date seed;
  `0981` contains OCR noise in the year text.
- TT-47 appendix/table areas and TT-79 form-heavy chunks can overmatch because
  they contain many repeated vehicle/registration terms.
- ND-165 has OCR noise in road connection and safety-review chunks; source
  verifier should confirm exact terms before freezing.
- Keep 4-6 refusal cases with missing vehicle/context to ensure the answer path
  does not invent citations.

## Required Before Promotion To Gold

Each seed must become a full RF2 case with:

```text
issues[]
answer_units[]
issue_expected_citations
forbidden_citations
forbidden_claims
source_provenance
review records
status: frozen
```

No seed in this file may be used as official RF2 pass evidence until the RF2
gold integrity and owner review gates pass.
