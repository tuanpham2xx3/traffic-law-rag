# V1 Validity Metadata Coverage Campaign

Date: 2026-07-04  
Status: completed; candidate v8 validated, canary-tested, and promoted  
Scope: all legal documents and all chunks in the current traffic-law corpus

## 1. Objective

Attach trustworthy validity metadata to every legal document in the project and
materialize the resolved metadata into every released corpus chunk.

The campaign must support:

- one default effective date at document level;
- exceptions at article/clause/point/chunk level;
- transitional provisions and delayed enforcement;
- explicit unknown values when a date has not been verified;
- citation detail responses that expose the effective date without FE inference;
- deterministic rebuild, validation, promotion, and rollback.

This campaign must not invent legal dates. A missing verified source remains
`null`.

## 2. Current baseline

Current release:

- corpus version: `corpus-v1-local-20260628`;
- documents: 7;
- chunks: 4,076;
- runtime citation endpoint: `/v1/citations/resolve`;
- metadata source: `data/laws/metadata/validity_overrides.yaml`;
- metadata merge helper: `traffic_corpus/validity.py`;
- live citation resolver currently reads `effective_date` from the chunk
  top-level.

Document inventory:

| Document ID | Chunk count |
|---|---:|
| `LAW-DUONGBO-2024` | 754 |
| `LAW-TTATGTDB-2024` | 880 |
| `ND-165-2024` | 647 |
| `ND-168-2024` | 986 |
| `TT-47-2024-BGTVT` | 368 |
| `TT-65-2024-BCA` | 55 |
| `TT-79-2024-BCA` | 386 |

Known gap:

- `apply_validity_metadata()` currently stores merged metadata under
  `chunk["validity"]`;
- the released corpus currently does not consistently contain that object;
- `CitationResolver` reads top-level `effective_date`, `effective_from`, or
  `valid_from`;
- therefore FE receives `"effective_date": null` even when an override exists.

## 3. Validity model

### 3.1 Precedence

The resolved value for a chunk follows:

```text
exact chunk override
→ most specific provision override
→ document default
→ null
```

An override must never be replaced by a broader document default.

### 3.2 Required document fields

```yaml
documents:
  ND-168-2024:
    effective_date: "2025-01-01"
    effective_date_verified: true
    status_hint: "in_force"
    source_chunk_ids:
      - "ND-168-2024::dieu_53::khoan_1::0981"
    validity_note: "General effective date; exceptions are declared separately."
```

### 3.3 Required exception fields

```yaml
chunks:
  "ND-168-2024::dieu_6::khoan_3::diem_m::<chunk-sequence>":
    effective_date: "2026-01-01"
    effective_date_verified: true
    source_chunk_ids:
      - "ND-168-2024::dieu_53::khoan_2::0982"
    validity_note: "Delayed effective date under the effectiveness provision."
```

The exact chunk ID must be taken from the rebuilt corpus, not guessed.

### 3.4 Unknown and conditional validity

Use:

```yaml
effective_date: null
effective_date_verified: false
status_hint: "conditional_effective_date"
validity_note: "Effective according to another legal instrument; fixed date not verified."
```

The schema must distinguish:

- date is known and verified;
- date is unknown;
- date is conditional;
- provision is transitional;
- provision has expired or was repealed.

## 4. Source policy

Allowed evidence:

1. Signed official PDF or official publication of the legal instrument.
2. Official government legal-document portal.
3. The instrument's own effectiveness and transitional provisions.
4. A later official amending, replacing, repealing, or correcting instrument.

Not sufficient by itself:

- model output;
- search-result snippets;
- news summaries;
- third-party legal aggregators;
- dates inferred only from document number or publication date.

Every verified date needs:

- `source_chunk_ids`, when the source provision exists in the corpus;
- an official source reference in the campaign evidence ledger;
- reviewer status and review date;
- a note for every exception or conditional date.

## 5. Campaign workstreams

### V1-A — Inventory and gap report

Tasks:

1. Enumerate every document and chunk in the current release.
2. Compare document IDs against `validity_overrides.yaml`.
3. Report:
   - document defaults present/missing;
   - verified/unverified dates;
   - exception provisions;
   - transition and repeal relationships;
   - overrides that reference missing chunk IDs.
4. Produce a zero-secret machine-readable report.

Artifacts:

- `data/laws/eval/validity_v1/inventory.json`;
- `data/laws/eval/validity_v1/gaps.md`;
- `data/laws/eval/validity_v1/evidence-ledger.yaml`.

Gate:

- exactly 7 current documents and 4,076 baseline chunks accounted for;
- no duplicate document ID;
- no dangling override silently ignored.

### V1-B — Schema hardening

Tasks:

1. Extend `traffic_corpus/validity.py` to accept and validate:
   - `effective_date_verified`;
   - optional official evidence reference;
   - conditional/transition status values.
2. Reject:
   - malformed ISO dates;
   - verified dates without evidence;
   - unknown fields;
   - missing referenced chunks;
   - document and chunk overrides that conflict without an explicit note.
3. Document precedence and null semantics.

Files likely affected:

- `traffic_corpus/validity.py`;
- `data/laws/metadata/validity_overrides.yaml`;
- `tests/test_validity_metadata.py`.

Gate:

- schema tests pass;
- invalid metadata fails before corpus build;
- `null` is preserved and never converted to an estimated date.

### V1-C — Seven-document evidence review

Review each current document:

1. `LAW-DUONGBO-2024`;
2. `LAW-TTATGTDB-2024`;
3. `ND-165-2024`;
4. `ND-168-2024`;
5. `TT-47-2024-BGTVT`;
6. `TT-65-2024-BCA`;
7. `TT-79-2024-BCA`.

For each document:

- verify the general effective date;
- inspect the effectiveness article;
- inspect transitional provisions;
- enumerate delayed-effective provisions;
- inspect amendment/repeal/replacement relationships;
- record unresolved conditional provisions as unknown;
- obtain a second review for every exception.

Special mandatory case:

- `ND-168-2024` general date and all delayed-effective provisions must be
  represented separately; the general 2025 date must not overwrite 2026
  exceptions.

Gate:

- all 7 documents have a reviewed default state;
- every known exception has a scoped override;
- unresolved dates are explicitly marked unverified.

### V1-D — Builder materialization

Tasks:

1. Ensure the production corpus build invokes `apply_validity_metadata()`.
2. Materialize resolved fields into each chunk:

```json
{
  "effective_date": "2025-01-01",
  "effective_date_verified": true,
  "validity_note": "...",
  "status_hint": "in_force",
  "validity": {
    "effective_date": "2025-01-01",
    "effective_date_verified": true
  }
}
```

3. Preserve the nested `validity` object for source verification.
4. Expose stable top-level fields for citation resolution.
5. Include validity metadata in content hash and release fingerprint.
6. Build lookup and BM25 artifacts from the same enriched chunk set.

Files likely affected:

- `traffic_corpus/validity.py`;
- the corpus build/release entry point;
- `traffic_rag/runtime/citations.py`;
- `traffic_rag/runtime/source_verification.py`;
- corpus release tests.

Gate:

- all 4,076 rebuilt chunks contain a resolved validity state;
- inheritance and override tests pass;
- validity changes alter release fingerprint;
- citation resolver and retriever read identical validity metadata.

### V1-E — Candidate release and validation

Tasks:

1. Build a new immutable candidate release.
2. Validate checksums and required files.
3. Run:
   - validity unit tests;
   - source verification tests;
   - citation API tests;
   - retrieval regression tests;
   - temporal-question gold cases.
4. Compare old and candidate release:
   - chunk count;
   - chunk IDs;
   - text changes;
   - effective-date coverage;
   - exception coverage;
   - retrieval metrics.

Promotion gates:

- chunk count remains 4,076 unless a separately approved corpus correction is
  included;
- zero unexpected chunk-ID changes;
- 100% of chunks have `effective_date_verified` set to `true` or `false`;
- 100% of verified dates have evidence;
- 100% of declared exception chunks retain their exception date;
- no temporal answer bypasses missing-validity fail-closed behavior;
- no citation API regression;
- no material retrieval regression.

### V1-F — Local-production canary

Tasks:

1. Deploy candidate release to a versioned directory.
2. Keep the current release intact.
3. Atomically point `corpus/current` to the candidate.
4. Restart one BE worker.
5. Test:
   - ordinary citation;
   - document with default date;
   - `ND-168-2024` delayed-effective exception;
   - conditional/unknown date;
   - temporal user question.
6. Monitor citation 5xx, refusal rate, retrieval latency, and cache behavior.

Gate:

- `/health/ready` passes;
- `/v1/citations/resolve` returns expected dates;
- general and exception dates differ where required;
- no `citation corpus unavailable`;
- no spike in controlled refusals.

## 6. Rollback

Rollback is release-level, not an in-place edit:

1. Preserve `corpus-v1-local-20260628`.
2. Repoint `corpus/current` to the previous release.
3. Restart BE.
4. Verify health and one citation.
5. Do not reuse answer cache entries across different corpus fingerprints.

Rollback triggers:

- checksum or manifest failure;
- missing exception date;
- verified date without evidence;
- citation resolver 5xx;
- retrieval regression;
- unexpected chunk-ID drift;
- temporal answers using an unverified date.

## 7. Test matrix

| Case | Expected result |
|---|---|
| Document default only | All document chunks inherit the default |
| Exact chunk exception | Exception wins over document default |
| Unknown date | `effective_date=null`, verified false |
| Conditional provision | Null date plus explicit conditional status |
| Transition end date | `transition_until` preserved |
| Repealed/replaced document | Relationship retained and source-linked |
| Missing source chunk | Build fails |
| Bad date format | Build fails |
| Multiline citation text | Citation resolves normally |
| Temporal answer without verified metadata | Answer fails closed |
| Release rollback | Previous corpus becomes ready |

## 8. Risks and controls

| Risk | Impact | Control |
|---|---|---|
| Applying one date to an entire instrument | Legally wrong exception date | Chunk override precedence |
| AI-invented date | Unsafe legal output | Official evidence requirement |
| Override references stale chunk ID | Exception silently lost | Dangling-reference build failure |
| Builder writes only nested validity | FE still receives null | Materialize nested and top-level fields |
| Corpus fingerprint unchanged | Stale cache serves old metadata | Include validity in hash/fingerprint |
| Rebuild changes chunk IDs/text | Retrieval regression | Diff gate and separate correction campaign |
| Conditional date forced to a fixed date | False legal certainty | Explicit null + conditional status |
| Manual edit of live corpus | Non-reproducible deployment | Immutable release and atomic promotion |

Overall campaign risk: **high**, because incorrect effective dates can change the
legal meaning of an answer. Implementation risk is medium if release promotion
and rollback remain immutable.

## 9. Completion criteria

The campaign is complete only when:

- all 7 documents are reviewed;
- all 4,076 chunks carry deterministic validity state;
- general and exception dates resolve correctly;
- official evidence is recorded for every verified date;
- candidate release passes all gates;
- local-production canary passes;
- rollback is tested;
- the final report lists unresolved dates rather than estimating them.

Allowed final decisions:

- `promote_validity_release`;
- `hold_for_evidence`;
- `rollback_candidate`;
- `campaign_invalid`.

## 10. Recommended execution order

1. V1-A inventory.
2. V1-B schema hardening.
3. V1-C official evidence review.
4. V1-D builder materialization.
5. V1-E candidate release and validation.
6. V1-F local-production canary.
7. Final report and promotion decision.
