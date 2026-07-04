# CIT-02 — Citation Data and Presentation Quality Campaign

Date: 2026-07-04
Status: implemented; immutable candidate validated, deployment promotion pending
Scope: citation metadata, OCR cleanup, corpus promotion, citation API, and FE
SourcePanel for the current 12-document corpus

Reviewed baseline (2026-07-04):

- 12 document IDs;
- 4,825 chunks in `data/laws/runtime/corpus/current`;
- mandatory sample
  `ND-168-2024::dieu_6::khoan_5::diem_a::0091`;
- existing uncommitted FE/API work must be preserved and reviewed before edits.

## 1. Objective

Turn the current citation display from raw corpus output:

```text
Decree 168 administrative sanctions TTATGTDB points GPLX
168/2024/Nd-CP
Chương II ... Mục 1 ... Điều 6 khoản 5 điểm a
Ngày hiệu lực: Chưa có thông tin
```

into a concise Vietnamese legal-source presentation:

```text
[1] Nghị định 168/2024/NĐ-CP
Điều 6 khoản 5 điểm a

Số hiệu: 168/2024/NĐ-CP
Ngày hiệu lực: 01/01/2025
Trạng thái: Đã xác minh
```

The detailed panel may show chapter/section breadcrumbs and the exact cited
text, but must not repeat the same long heading in every UI block.

## 2. Current defects

### Data defects

- English/internal document title is exposed:
  `Decree 168 administrative sanctions TTATGTDB points GPLX`.
- Official symbol casing/diacritics are not canonical:
  `168/2024/Nd-CP`.
- OCR errors exist in legal text and headings:
  - `điều khiến`;
  - `ô fô`;
  - `xe chớ`;
  - `hành vị`;
  - `¡Yượt`.
- Some deployed citation details still return `effective_date=null`.

### API/display defects

- `provision` includes chapter and section text instead of the compact legal
  locator.
- `heading_chain` is displayed as a second long repeated label.
- FE displays ISO date directly or falls back to “Chưa có thông tin”.
- FE accepts corpus titles without a canonical document-name fallback.
- The source list and source detail repeat title and provision excessively.

## 3. Architecture decision

Source ownership:

| Field | Source of truth |
|---|---|
| Canonical Vietnamese title | Corpus document metadata registry |
| Official symbol | Corpus document metadata registry |
| Article/clause/point | Structured `article_path` |
| Chapter/section breadcrumb | `heading_chain` / `article_path` |
| Effective date | Resolved validity metadata |
| Exact cited text | Cleaned corpus chunk text |
| Source verification status | Backend citation resolver/source verifier |
| Effective-date verification | Resolved validity metadata |
| Date formatting | FE locale presentation |

Do not:

- hardcode all 12 document titles only inside React;
- repair OCR only at render time;
- derive legal dates in FE;
- let an LLM rewrite cited legal text;
- patch files directly inside the live release.

`verifier_status` and `effective_date_verified` are independent:

- `verifier_status` describes whether the citation supports the answer;
- `effective_date_verified` describes whether the displayed effective date has
  evidence-backed validity metadata;
- neither field may be inferred from the other;
- missing/false verification must never render as “Đã xác minh”.

## 3.1 Implementation preflight (Phase 0)

Before CIT-02A:

1. Record the exact 12-document ID set and 4,825 chunk-ID baseline from the
   validated current release.
2. Save a machine-readable baseline inventory for candidate diffing.
3. Confirm the dirty-worktree diff for all planned files; preserve unrelated
   user changes, especially the current FE citation display work.
4. Run the existing citation resolver, citation API, chunking, validity, and FE
   contract tests.
5. Define the OCR application point and ID policy:
   - text-only corrections run after structural chunking;
   - heading corrections may update display headings but must not silently
     change `article_path` or chunk IDs;
   - any approved structural correction requires an explicit citation-ID
     migration map.
6. Freeze the contract decisions for appendix/table-only citations and for
   backward compatibility when `effective_date_verified` is absent.

Phase 0 gate:

- baseline inventory exists and matches the validated current release;
- no unexplained document or chunk-ID delta;
- overlapping worktree changes are understood;
- baseline tests are green, or failures are recorded before implementation.

## 4. Target citation contract

Backend response:

```json
{
  "id": "ND-168-2024::dieu_6::khoan_5::diem_a::0091",
  "doc_id": "ND-168-2024",
  "title": "Nghị định 168/2024/NĐ-CP",
  "official_symbol": "168/2024/NĐ-CP",
  "provision": "Điều 6 khoản 5 điểm a",
  "article_path": {
    "chapter": "Chương II",
    "section": "Mục 1",
    "article": "Điều 6",
    "clause": "5",
    "point": "a"
  },
  "heading_chain": [
    "Chương II",
    "Mục 1",
    "Điều 6. Xử phạt, trừ điểm giấy phép lái xe..."
  ],
  "text": "5. Phạt tiền ...",
  "effective_date": "2025-01-01",
  "effective_date_verified": true,
  "verifier_status": "passed"
}
```

API remains snake_case. FE maps it to the existing camelCase `Citation` type.

## 5. Workstreams

### CIT-02A — Canonical document registry

Create one reviewed metadata record for each of the current 12 documents:

- canonical Vietnamese title;
- canonical official symbol;
- document type;
- issuer;
- default effective date and verification state;
- short display name.

Candidate location:

```text
data/laws/metadata/documents.yaml
```

Rules:

- one `doc_id` maps to exactly one canonical record;
- corpus build fails for missing/duplicate current document IDs;
- official symbol normalization happens during build, not in FE;
- internal English retrieval labels must not become public titles.

Gate:

- all 12 current documents covered;
- the exact document-ID set matches the Phase 0 baseline;
- no public citation title starts with internal labels such as `Decree`,
  `LAW-`, `ND-`, or task/topic text;
- exact expected title and symbol tests exist for every document.

### CIT-02B — OCR correction ledger

Create a deterministic correction layer for confirmed OCR defects.

Artifacts:

```text
data/laws/metadata/ocr_corrections.yaml
data/laws/eval/citation_quality/ocr_audit.md
```

Each correction must include:

- document ID;
- source chunk ID or stable source location;
- original text;
- corrected text;
- official PDF/page or official-source reference;
- reviewer status.

Rules:

- only evidence-backed corrections;
- no broad fuzzy replacement over all legal text;
- do not let AI paraphrase statutory language;
- correction changes content hash and corpus fingerprint;
- preserve an audit trail without exposing local paths in API responses.

Mandatory regression fixture:

`ND-168-2024::dieu_6::khoan_5::diem_a::0091`.

Gate:

- known sample OCR defects are gone;
- legal meaning, amounts, vehicle classes, article/clause/point and punctuation
  are preserved;
- no unrelated chunk text changes.

### CIT-02C — Corpus builder integration

Update the corpus build so every released chunk receives:

- canonical `title`;
- canonical `official_symbol`;
- resolved top-level validity fields;
- cleaned `text`;
- cleaned `heading_chain`;
- compact structured `article_path`;
- updated `content_hash`.

Inputs:

- current raw/preprocessed legal text;
- document registry;
- validity metadata;
- OCR correction ledger.

Build order:

```text
ingest/preprocessed source
→ canonical document metadata
→ structured chunking and stable IDs
→ reviewed OCR corrections with explicit text/heading target
→ recompute cleaned text, enriched text, and base content hash
→ validity inheritance/override and validity hash
→ lookup/BM25
→ manifest/checksums
→ immutable candidate release
```

Integration requirements:

- load and validate the registry in the builder, not in React;
- apply canonical title/symbol before chunk serialization;
- a text correction must update `text`, derived `enriched_text`, and
  `content_hash` consistently;
- title/symbol-only changes must change the release fingerprint even when the
  legal-text content hash remains stable;
- deterministic rebuilds from identical inputs must be byte-identical.

Gate:

- 12 documents remain in scope;
- expected chunk count stays 4,825 unless separately approved;
- zero unexpected chunk-ID drift;
- all chunks have canonical title/symbol;
- every chunk has explicit `effective_date_verified`;
- release fingerprint changes when metadata or text changes.

### CIT-02D — Citation resolver contract

Update `traffic_rag/runtime/citations.py` to:

- return `effective_date_verified`;
- build compact `provision` from article/clause/point only;
- keep chapter and section in structured fields/breadcrumbs;
- preserve exact cleaned legal text;
- reject local paths and unsafe fields;
- fail closed for invalid corpus release.
- keep `verifier_status` semantically separate from date verification.

Compact provision precedence:

```text
article + clause + point
→ article
→ appendix/table locator
→ final heading
→ citation ID fallback
```

Example:

```text
Điều 6 khoản 5 điểm a
```

not:

```text
Chương II ... Mục 1 ... Điều 6 khoản 5 điểm a
```

Gate:

- single and batch resolve tests pass;
- no 503 for multiline legal text;
- no local source path leakage;
- validity fields match the deployed chunk.
- missing/false date verification is preserved and never upgraded from
  `verifier_status`.

### CIT-02E — FE SourcePanel redesign

Source list item:

```text
[1] Nghị định 168/2024/NĐ-CP
Điều 6 khoản 5 điểm a
```

Detail panel:

- status chip;
- canonical title;
- official symbol;
- compact provision;
- localized effective date;
- optional collapsed breadcrumb;
- exact cited text.

FE behavior:

- format `YYYY-MM-DD` as `DD/MM/YYYY` using a deterministic date-only helper;
- do not parse a date-only value through local timezone conversion;
- show “Chưa xác minh” when the date is missing or verification is false;
- show breadcrumb once;
- collapse long chapter/section text by default;
- retain raw citation ID only in diagnostic/accessible metadata;
- preserve mobile drawer and desktop side panel behavior.
- map `effective_date_verified` from API snake_case into the FE `Citation`
  type;
- treat an absent verification field as unverified for presentation safety;
- use citation-ID title parsing only as a degraded fallback, never as canonical
  metadata.

Files likely affected:

- `frontend/src/lib/citationDisplay.ts`;
- `frontend/src/components/SourcePanel.tsx`;
- `frontend/src/types.ts`;
- `frontend/src/index.css`;
- FE citation/API tests.

Gate:

- no repeated long provision;
- desktop and mobile snapshots/contract tests pass;
- keyboard and screen-reader labels remain meaningful;
- missing source details degrade safely.

### CIT-02F — Candidate release and deployment

1. Build an immutable candidate corpus release.
2. Validate checksums and manifest.
3. Run BE corpus/citation/source-verification tests.
4. Run retrieval regression tests.
5. Deploy candidate corpus before deploying FE presentation changes.
6. Promote through the existing release helper:
   - Linux/server: atomic symlink replacement;
   - environments without symlink support: validated staged directory copy as
     implemented by `traffic_rag/corpus_release.py`;
   - R2: upload immutable release, then update the `current` object layout.
7. Restart BE and verify readiness.
8. Smoke `/v1/citations/resolve`.
9. Deploy FE.
10. Smoke desktop and mobile SourcePanel.

Required live smoke citation:

```text
ND-168-2024::dieu_6::khoan_5::diem_a::0091
```

Expected:

- title `Nghị định 168/2024/NĐ-CP`;
- symbol `168/2024/NĐ-CP`;
- provision `Điều 6 khoản 5 điểm a`;
- effective date `2025-01-01` from API and `01/01/2025` in FE;
- corrected exact text;
- `verifier_status=passed`;
- no citation 503.

## 6. Test matrix

| Case | Expected result |
|---|---|
| Canonical title | Vietnamese official title |
| Canonical symbol | Correct casing and `NĐ-CP` |
| Compact provision | Article/clause/point only |
| Heading breadcrumb | Shown once, collapsible |
| Verified date | Localized `DD/MM/YYYY` |
| Missing/unverified date | “Chưa xác minh” |
| Missing verification flag | Treated as unverified, never inferred from source status |
| Delayed-effective exception | Exception date, not document default |
| OCR-corrected chunk | Exact reviewed legal text |
| Multiline text | Resolves without 503 |
| Missing citation ID | Listed in `missing` |
| Unsafe path payload | Resolver fails closed |
| Appendix/table-only locator | Compact legal locator, then safe fallback |
| Deterministic rebuild | Identical inputs produce byte-identical artifacts |
| Registry duplicate/missing ID | Build fails |
| OCR scope | Only ledger-targeted chunks change |
| History reload | Citation details resolve identically |
| Mobile panel | No overflow or duplicated headings |

## 7. Risks and controls

| Risk | Impact | Control |
|---|---|---|
| OCR correction changes legal meaning | Critical | Official-source evidence, exact diff review, and target-scoped ledger |
| OCR/heading correction drifts IDs | Historical citations fail | Text/display-heading corrections preserve structural paths; structural changes require migration map |
| FE hardcodes stale law metadata | Incorrect display | Corpus registry is source of truth |
| Wrong default effective date overrides exception | Incorrect legal status | Existing validity precedence and exception tests |
| Corpus/FE deploy order mismatch | Temporary null/ugly output | Deploy BE corpus/API before FE |
| Chunk IDs drift | Old history citations fail | Candidate diff gate |
| Cache serves previous corpus answer | Stale metadata | Fingerprint-based cache identity |
| Long headings still duplicate | Poor UX | Compact provision contract and UI tests |
| Date timezone shift | Wrong displayed day | Date-only formatter without timezone conversion |

Overall risk: **high for corpus text corrections**, **medium for API/FE
presentation**.

## 8. Rollback

Corpus rollback:

1. Repoint `corpus/current` to the prior immutable release.
2. Restart BE.
3. Verify health and one citation.

FE rollback:

1. Redeploy the previous Vercel build.
2. Keep the API response backward-compatible.

Rollback triggers:

- changed legal meaning;
- missing or wrong effective date;
- unexpected chunk-ID change;
- citation 5xx;
- source verification regression;
- retrieval regression;
- unusable mobile/desktop source panel.

## 9. Definition of done

CIT-02 is complete when:

- all 12 current documents have canonical public metadata;
- the mandatory ND-168 sample contains reviewed text;
- candidate corpus passes integrity and retrieval gates;
- citation API returns compact and complete metadata;
- FE displays canonical title, compact provision and localized date;
- no duplicated long heading remains;
- desktop/mobile/accessibility tests pass;
- production smoke passes;
- rollback is documented and verified.

Allowed final decisions:

- `promote_citation_quality_release`;
- `hold_for_ocr_evidence`;
- `rollback_candidate`;
- `campaign_invalid`.

## 10. Recommended order

1. Phase 0 baseline inventory, contract freeze, and dirty-worktree audit.
2. CIT-02A canonical document registry.
3. CIT-02B OCR correction ledger and ID policy.
4. CIT-02C corpus build integration.
5. CIT-02D resolver contract.
6. CIT-02E SourcePanel redesign.
7. CIT-02F candidate release, BE deployment, then FE deployment.
