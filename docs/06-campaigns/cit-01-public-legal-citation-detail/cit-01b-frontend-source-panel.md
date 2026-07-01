# CIT-01B — Frontend Source Panel Integration

## Objective

Upgrade the existing citation/source panel so users can inspect full public
legal text for verified citations.

## Current frontend surface

Existing files already include:

```text
frontend/src/types.ts
frontend/src/lib/api.ts
frontend/src/App.tsx
frontend/src/lib/api.test.ts
```

The frontend already has:

- `Citation` type;
- `normalizeCitations`;
- inline citation buttons;
- `SourcePanel`.

## Implementation checklist

- [ ] Extend `Citation` type with:
  - `docId`;
  - `officialSymbol`;
  - `articlePath`;
  - `headingChain`;
  - `fullText` or `text`;
  - `contentHash`;
  - `corpusVersion`;
  - `sourceUnavailable`.
- [ ] Add `resolveCitations(citationIds: string[])` API helper.
- [ ] Call backend `POST /v1/citations/resolve` after a final completed answer
  with citation IDs.
- [ ] Merge resolved details by exact ID into the active assistant message.
- [ ] Preserve citation markers and answer text if detail resolution fails.
- [ ] SourcePanel rendering:
  - title;
  - official symbol;
  - provision;
  - effective metadata;
  - verifier/source status;
  - full public legal text;
  - content hash/corpus version.
- [ ] Render source text as plain text, never unsanitized HTML.
- [ ] Hide source detail affordances for clarification prompts and non-final
  states.
- [ ] Keep source drawer keyboard/focus behavior on mobile.
- [ ] Keep `wrong_citation` feedback path available from final answer/source
  area.

## Tests

- [ ] `normalizeCitations` still supports string and object citations.
- [ ] `resolveCitations` sends only citation IDs.
- [ ] Detail merge preserves original citation order.
- [ ] SourcePanel shows full legal text and provision label.
- [ ] Unknown citation shows controlled fallback.
- [ ] Resolution failure does not erase the answer.
- [ ] SourcePanel does not render `source_md`, local paths, or raw HTML.
