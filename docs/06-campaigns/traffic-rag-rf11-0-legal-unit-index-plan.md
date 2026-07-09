# RF11.0 Legal Unit Index Plan

Status: done

## Goal

Build deterministic legal unit indexes from `data/laws/runtime/corpus/current/corpus_v1_chunks.jsonl` without modifying corpus chunks, OCR output, retrieval logic, Graphiti, or any LLM path.

RF11.0 is the prerequisite for RF11.1 `legal_evidence_pack_builder` and RF11.2 `citation_auditor`.

## Reality Check

The setup inventory confirms the runtime corpus already has enough deterministic signals:

- `chunk_id`, `doc_id`, `text`
- `article_path`, `heading_chain`, `level`
- `validity`, `effective_date`, `status_hint`, source refs
- chunk ids with paths such as `DOC::dieu_32::khoan_1::diem_b::0583`

The corpus does not expose explicit:

- `parent_id`
- `children_ids`
- `sibling_ids`
- location-to-chunk indexes

Important correction to the initial plan: parent ids in examples such as `ND-168-2024::dieu_32::khoan_1` are normalized legal location ids, not guaranteed corpus `chunk_id` values. Corpus chunk ids often include a trailing sequence suffix. RF11.0 therefore must separate:

- `legal_unit_id`: normalized deterministic location id, used for parent/child/sibling/location indexes.
- `chunk_id`: exact corpus chunk id, preserved for retrieval and citations.

## Package

Create `traffic_rag/legal_index/`:

- `schema.py`: dataclasses and constants.
- `parser.py`: deterministic chunk-id and `article_path` parsing.
- `builder.py`: build unit, location, parent-child, and sibling indexes.
- `validator.py`: non-LLM integrity checks and report generation.
- `store.py`: artifact read/write helpers.
- `__init__.py`: public API.

Create gate:

- `traffic_eval/gates/rf11_0_legal_unit_index_gate.py`

Create tests:

- `tests/test_rf11_0_legal_unit_index.py`

## Artifacts

Write to `data/laws/runtime/legal_index/current/`:

- `legal_unit_index.json`
- `legal_parent_child_index.json`
- `legal_location_index.json`
- `legal_sibling_index.json`
- `legal_index_manifest.json`
- `legal_index_validation_report.json`
- `legal_index_warnings.jsonl`

## Acceptance

Pass or pass-with-warnings when:

- corpus rows load successfully
- article, clause, and point levels are detected
- legal indexes are written
- parent-child relations exist for clause and point units
- validation report and warnings file are written
- no fatal parse/build failure occurs

Block when:

- corpus is missing or unreadable
- no rows load
- no article/clause/point units can be parsed
- output artifacts cannot be written

## Implementation Checklist

- [x] Inventory codebase and corpus schema.
- [x] Write RF11.0 plan.
- [x] Add legal index schema and parser.
- [x] Add builder, validator, and store.
- [x] Add RF11.0 gate.
- [x] Add focused tests.
- [x] Run RF11.0 tests.
- [x] Run RF11.0 gate on runtime corpus.
- [x] Update graphify index.

## RF11.0 Result

Gate command:

```powershell
py -3 -m traffic_eval.gates.rf11_0_legal_unit_index_gate --corpus data/laws/runtime/corpus/current/corpus_v1_chunks.jsonl --out-dir data/laws/runtime/legal_index/current --ci
```

Result:

- Decision: `rf11_0_legal_unit_index_pass_with_warnings`
- Corpus rows: `4825`
- Indexed units: `4811`
- Locations: `4427`
- Level counts: `article=494`, `clause=1580`, `point=2737`
- Warnings: `2725`

Warning profile:

- `missing_parent`: `2524`
- `duplicate_location`: `187`
- `unparsed_chunk_id`: `14`

These warnings are retained as RF11.1 design input. They do not block RF11.0 because parent-child relations exist for both clause and point units, no fatal validation errors were produced, and the index preserves corpus chunk ids without inventing text.
