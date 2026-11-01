# Unified37 corpus implementation plan

> **For agentic workers:** use executing-plans for integration; independent source/table/relation discovery is delegated. Continue autonomously to a named terminal gate.

**Goal:** Gom37 file nguồn vào một edition, nối quan hệ pháp luật và tạo lớp bảng đọc hiểu được, có truy vết.

**Architecture:** Immutable source copies; separate document registry, legal relationship records, raw tables, contextual table units and review dispositions. Existing runtime/training datasets remain pinned until explicit downstream gates.

**Tech Stack:** Python3.12, pathlib/hashlib/json, existing Markdown/source-table artifacts, pypdf, pytest; no provider calls.

**Spec:** `docs/superpowers/specs/2026-11-01-unified37-corpus-design.md`.

## Global constraints

-37 source files/33 instruments; retain physical part identity and page coordinates.
- No source overwrite, automatic TRAIN admission, legal-validity certification or reused Gold/heldout content.
- No guessed numeric values, units, empty-cell meanings or merged-cell inheritance.
- Appendices/user approvals are retained with actual provenance; do not ask to reapprove settled cases.
- Each checkpoint records commands, artifacts, counts, gate and next action; routine failures are fixed and rerun.

## Review focus

1. A page number belongs to a physical PDF part, not automatically to a logical instrument.
2. Similar text/dedup edges are not legal amendment/repeal edges.
3. Historical review flags cannot certify current source/table binding.
4. Multi-row headers, repeated headers and mixed units must not produce wrong numeric facts.
5. Forms, blank values and unresolved merged cells must not become invented training answers.

## Task1 — Source and artifact inventory

Files: `reports/corpus-unification37-v1/{source,table,relation}-discovery.{json,md}`.

- [x] Delegate source/PDF binding discovery, table artifact discovery and legal relation discovery independently.
- [ ] Verify each returned input path/hash and exact37/33 counts.
- [ ] Record existing table approval and relationship gate limitations.

## Task2 — Immutable unified source bundle

Files: `tools/data/unified37_sources.py`, `tests/test_unified37_sources.py`; output `data/laws/unified37/v1/`.

Interface: `materialize_sources(discovery: dict, output: Path) -> dict`; copies source bytes, emits source/document registry and manifest. Refuses existing output or missing/hash-mismatched input.

- [ ] RED tests:37 count, alias normalization, duplicate destination, changed source bytes, missing PDF and page-part preservation.
- [ ] Implement and run tests; copy37 Markdown/PDF bindings with dedup only by exact PDF hash.
- [ ] Verify copied bytes and input manifests; commit tooling and checkpoint.

## Task3 — Legal relationships and context graph

Files: `tools/data/unified37_relations.py`, `tests/test_unified37_relations.py`; output `relationships/` in new edition.

Interface: `normalize_relationships(records: list[dict], documents: list[dict]) -> list[dict]`; preserve source evidence/disposition; classify explicit effect, citation and structural split links separately.

- [ ] RED tests for aliases/parts, unresolvable external target, unverified dates, structural edge classification, preserved literal source references and inherited blocked status.
- [ ] Import legal effects/timeline plus base source metadata; retain all original IDs and source hashes.
- [ ] Produce coverage by33 instruments and unresolved relations, without claiming complete legal-current graph.

## Task4 — Table inventory, context rendering and audit

Files: `tools/data/unified37_tables.py`, `tests/test_unified37_tables.py`; output `tables/`, `semantic/`, `review/`.

Interface: `extract_tables(text: str, source: dict) -> list[dict]`; `render_table_units(table: dict) -> list[dict]`. Preserve raw cells and row/column coordinates; every semantic value includes source caption, subject, column and explicit unit/notes where required.

- [ ] RED tests: units preserved, multiple unit contexts blocked, blank not0, repeated header not data, form schema-only, raw table unchanged, page marker binding and unresolved merged cells blocked.
- [ ] Reuse existing source-bound facts, label inherited review separately, scan every one of37 source files.
- [ ] Review numeric/high-risk tables against local PDF and prior source artifacts; correct only in new derivative.
- [ ] Produce combined HTML with source table/semantic statement/PDF plus exact pending reasons. No silent numerical conversion.

## Task5 — Final harness and release disposition

Files: `tools/eval/verify_unified37.py`; `reports/corpus-unification37-v1/final-summary.json` and `README.md`.

- [ ] Verify source hashes, relation endpoint/locator provenance, table coverage/dispositions and numeric-context conservation.
- [ ] Run focused tests, independent review and graphify AST update; record results.
- [ ] PASS only when mandatory source/context gates pass; otherwise `STOP_NOT_MET_TABLE_OR_RELATION_BINDING`, with exact high-risk records and safe semantic subset kept separate.
- [ ] Commit scoped work and report Vietnamese counts, path to one review bundle and next locked action.

## Continuation controller

Resume first unchecked step. Do not stop at copied sources or a smoke test. Question generation/training are downstream and do not start during this source-unification job. Do not lower gates to erase warning counts. A table with a disposition is inventoried; it is not automatically semantic-approved. Preserve all prior pins and protected source groups for the subsequent question pipeline.

## Checkpoint2026-11-01 — controlled terminal disposition

Task1 discovery complete:37 files/33 instruments, all37 PDF bindings found. Task2 materialized byte-identical37 Markdown +37 distinct PDF files,76 explicitly hashed source/registry artifacts. No recursive manifest mutation.

Task3 imported533 legal-effect rows,12 declared metadata relationships and4,404 discovery mentions separately;37 files/33 instruments scanned. New current binding derivative has363 unique sourcequote matches,83 absent,5 ambiguous,82 external-source. Target quotes293 unique;25 sourcequotes additionally match actual PDF text,94 have matching historical PDF hash/page witnesses (not new visual certification). Rechecked737 exact quote offsets/hashes.533 historical closure dispositions preserved separately from source-relative quote support.

Task4 extracted328 pipeblocks (195 table candidates/133 form candidates),1,978 contextual draft units; these are not logical-table or approved counts. Imported59 historical table manifest rows +582 facts. Current PDF identity/context checks yield437 reusable inherited facts; actual image review recovered120/145 formerly blocked fee facts, preserving edition-specific units and splitting mixed captions. TT155 p6 entire13-row table visually checked,26 region-value units derived with explicit exceptions/Điều4/5/6 dependencies. Final reusable inherited557/582 +26 newvisual =583 source-relative units; TRAIN admitted0.25 inherited remain blocked:18 TT47 missing historical identity proof,6 TT13P2 outside37,1 damagedVBHN08 p10 amount. Current expansion draft blocks not independently PDF-verified stay draft.

Task5 terminal gate: `STOP_NOT_MET_TABLE_OR_RELATION_BINDING`, not full-source/train readiness. Report `reports/corpus-unification37-v1/final-summary-v3.json`; user-facing index `data/laws/unified37/v1/review-v4/index.html`. BrowserQA1440x1000 and390x844: no document horizontal overflow, correctTT155PDF#page6 and zero console errors. Initial UI overflow fixed in newreview revision; oldreviews immutable. Local server port5513 was restarted after connection refused; Python session73126.

Independent integration review found mutable semantic receipts/enriched cells could self-replay after coordinated changes. Added separate reviewed-artifact pins and verifier checks before replay; observed RED→GREEN regression test on changed unit/notes receipt. This locks the reviewed derivative bytes; new corrections need a new approved revision. Also recompute363 sourcebinding count from actual per-edge statuses/cardinality. Reviewed pins scope is source-relative, not legal validity.

Commands: focused pytest on9 unified37 testfiles; `py -3.12 -m tools.eval.verify_unified37 --report reports/corpus-unification37-v1/final-summary-v3.json`; Playwright browser QA; `py -3.12 -m graphify update .` AST-only. Provider calls0, Gold/test contents unopened. Final test count and commit recorded in Git/final report.

Task1–4 inventory/tooling deliverables completed; uncertain scopes dispositioned and preserved. Task5 acceptance reached named STOP with exact evidence; not falsely marked universal PASS. Next locked action: resolve remaining table/source bindings and external/legal-effect dependencies in a new revision before blanket semantic/training promotion; source-relative safe subset can feed a later protected-split question pipeline. Do not demand repeat userapproval for existing appendices or d/đ.
