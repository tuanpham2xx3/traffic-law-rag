# CIT-01B — Frontend Source Panel Integration

Status: implemented and target-tested on 2026-07-01.

## Objective

Upgrade the existing citation/source panel so users can inspect full public
legal text for verified citations.

## Implemented files

```text
frontend/src/types.ts
frontend/src/lib/api.ts
frontend/src/App.tsx
frontend/src/lib/api.test.ts
```

## Runtime behavior

1. Final answer arrives with citation IDs.
2. FE immediately renders the answer and citation shells.
3. FE calls backend `POST /v1/citations/resolve` with only citation IDs.
4. FE merges returned details by exact ID into the assistant message.
5. Source panel shows title, official symbol, provision, full text, content
   hash, and corpus version.
6. If detail resolution fails, the answer stays visible and citations are
   marked with a controlled fallback.

## Completed checklist

- [x] Extended `Citation` type with:
  - `docId`;
  - `officialSymbol`;
  - `articlePath`;
  - `headingChain`;
  - `fullText` / `text`;
  - `contentHash`;
  - `corpusVersion`;
  - `corpusFingerprint`;
  - `sourceUnavailable`.
- [x] Added `resolveCitations(citationIds: string[])` API helper.
- [x] Added optional bearer token header when a Google/Supabase session is
  present.
- [x] Call backend `POST /v1/citations/resolve` after final completed answers.
- [x] Merge resolved details by exact ID into the active assistant message.
- [x] Preserve citation markers and answer text if detail resolution fails.
- [x] SourcePanel rendering includes:
  - title;
  - official symbol;
  - provision;
  - effective metadata fallback;
  - verifier/source status;
  - full public legal text;
  - content hash/corpus version.
- [x] Render source text as plain text, never unsanitized HTML.
- [x] Keep source drawer keyboard/focus behavior on mobile.

## Tests

Command:

```powershell
cd frontend
npm test -- --run src/lib/api.test.ts
```

Covered:

- [x] `normalizeCitations` supports string and object citations.
- [x] `resolveCitations` sends only citation IDs.
- [x] Detail merge preserves original citation order.
- [x] API mapper converts backend snake_case fields to FE camelCase fields.
