# Independent temporal code audit

2026-10-12. Source-only audit of local candidate code; no deployment was performed by this reviewer.

## Fixed in owned builder

`load_approvals` previously trusted the supplied review-report hash but did not verify that requested source IDs were actually approved by that report. A correctly hashed unrelated report could therefore promote an unreviewed source date. Regression reproduced the failure. The loader now requires the exact corpus pin, `PASS_SOURCE_DATES`, requested IDs within report approvals, each matching approved row with empty issues, and reviewed text SHA matching the actual pinned corpus body. Builder/source-review tests: 13 passed.

## Integration blockers and coverage limitations

1. Six new document metadata entries have no original `official_source_refs`. The provenance resolver demands nonempty HTTPS references and therefore returns unknown for these entries despite reviewed PDF dates. Preserve actual PDF URL/hash/page proof in a separate provenance field; do not invent a government URL or describe the project mirror as an official issuer website.
2. General-date extraction only accepts one unquoted general statement. ND166 contains a general date plus a delayed exception; LAW-TTATGTDB khoản 3 Điều 10 has a specific date, TT238 text may contain Markdown, and TT40 embeds the heading in the source body. These need explicit typed source roles to support date answers; a PDF approval alone cannot change the extractor grammar. Unknown must remain a recorded coverage failure when the question expects a supported date.
3. TT13 P2 has `operative_legal_content=false` in its overlay. The date provenance resolver does not enforce this role. Date inheritance can describe the parent document commencement, but does not make a form/template operative legal evidence.
4. `temporal_answer_service` is a local wrapper with explicit caller integration pending. Existing runtime `__init__.py` does not call it. Local tests are not deployed BE acceptance.

## Verified boundaries

Existing embedded validity states remain unchanged. Alias exceptions use dedicated witnesses, including LAW-TTATGTDB P1 Điều 10 khoản 3 and ND166 Điều 16 khoản 1 điểm đ. VBHN has no independent normative start and no promoted date.

The temporal event evaluator binds exact source hash and substring offsets, checks verified event flags, uses inclusive starts, and requires caller-audited coverage. Conditional events stay unknown. Events for other targets are ignored and cannot repeal an unrelated provision. Same-day competing events for the same target produce unknown rather than an arbitrary winning event.

The context/service receives query, date and corpus records; it does not consume Gold expected answers, required facts or expected statuses. It emits date-only statements and preserves unknown applicability. Gold authoring/review receives oracle labels for dataset preparation, not runtime input. Supplied-source evaluation must be distinguished from query-only retrieval evaluation.

Eight source witnesses have a PASS_SOURCE_DATES report, and 30 Gold cases have a separate source-relative review report. Neither is current-law certification. A commencement-date proof cannot establish external amendment/repeal completeness. Original PDF physical page provenance remains the citation basis; printed Công báo page labels are not substituted for physical PDF indices.
