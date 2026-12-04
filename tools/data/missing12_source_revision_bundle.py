"""Unify corrected source editions without dropping sibling PDF parts."""
import json
from pathlib import Path
from tools.data.all33_answer_units import ROOT,load_jsonl,sha_bytes,write_stage
from tools.data.all33_wave_authoring_preflight import _verify_stage_manifest


def replace_source_rows(old,replacements):
    original_ids={r['source_id'] for r in old}
    if not set(replacements)<=original_ids:raise ValueError('replacement_original_source_absent')
    return [r for r in old if r['source_id'] not in replacements]+[r for rows in replacements.values() for r in rows]


def main():
    old=ROOT/'reports/all33-coverage-v2-r26-reviewed-extra-facts/02-answer-units'
    registry_file=ROOT/'reports/all33-coverage-v2/01-registry/source-files.jsonl'
    registry=load_jsonl(registry_file);units=load_jsonl(old/'answer-units.jsonl')
    stages=[ROOT/'reports/missing12-tt105-scopes-v2',
            ROOT/'reports/missing12-source-corrections-v1/TT-65-2024-BCA',
            ROOT/'reports/missing12-source-corrections-v1/ND-238-2026']
    replacement_units={};replacement_registry={};lineage=[]
    for stage in stages:
        errors=_verify_stage_manifest(stage)
        if errors:raise ValueError(errors)
        overlay=load_jsonl(stage/'source-registry-overlay.jsonl')
        if len(overlay)!=1:raise ValueError('ambiguous_source_overlay')
        new=overlay[0]; originals=[r for r in registry if r['instrument_id']==new['instrument_id']]
        if len(originals)!=1:raise ValueError('replacement_needs_explicit_pdf_part')
        original=originals[0];sid=original['source_id']
        replacement_registry[sid]=[new];replacement_units[sid]=load_jsonl(stage/'answer-units.jsonl')
        lineage.append(dict(original_source_id=sid,original_sha256=original['markdown_sha256'],
            revised_source_id=new['source_id'],revised_sha256=new['markdown_sha256'],
            change='PDF_confirmed_text_correction',receipt_manifest=str(stage/'manifest.json')))
    # TT13 is a boundary-parser correction of P1 only, not a source-text change.
    boundary=ROOT/'reports/missing12-relation-scopes-v1'
    errors=_verify_stage_manifest(boundary)
    if errors:raise ValueError(errors)
    root_units=[u for u in load_jsonl(boundary/'root-bound-answer-units.jsonl') if u['instrument_id']=='TT-13-2025-BCA']
    ids={u['source_id'] for u in root_units}
    if len(ids)!=1:raise ValueError('ambiguous_tt13_source_part')
    sid=next(iter(ids));replacement_units[sid]=root_units
    lineage.append(dict(original_source_id=sid,revised_source_id=sid,change='outer_article_boundary_parser_only',
                        receipt_manifest=str(boundary/'manifest.json')))
    revised=replace_source_rows(units,replacement_units)
    new_sources={u['source_id'] for rows in replacement_units.values() for u in rows}
    # Previous semantic/split approvals are not carried onto corrected units.
    for u in revised:
        if u['source_id'] in new_sources:
            u.update(disposition='quarantined',reason='corrected_source_or_boundary_requires_new_fact_and_split_review',
                     semantic_reviewed=False,authoring_authorized=False,train_admitted=False)
    new_registry=replace_source_rows(registry,replacement_registry)
    source_map={r['source_id']:r for r in new_registry}
    if len(new_registry)!=37 or len({r['instrument_id'] for r in new_registry})!=33:
        raise ValueError('source_denominator_changed')
    if len({u['unit_id'] for u in revised})!=len(revised):raise ValueError('duplicate_unit_ids')
    cache={};pins=set()
    for u in revised:
        source=source_map[u['source_id']];path=Path(source['markdown_path'])
        if not path.is_absolute():path=ROOT/'data/laws/unified37/v1'/path
        if path not in cache:
            data=path.read_bytes();cache[path]=(sha_bytes(data),data.decode('utf-8-sig'));pins.add(path)
        digest,text=cache[path]
        if digest!=source['markdown_sha256'] or digest!=u['source_sha256']:
            raise ValueError('edition_mismatch:'+u['source_id'])
        if text[u['char_start']:u['char_end']]!=u['raw_quote'] or sha_bytes(u['raw_quote'].encode())!=u['quote_sha256']:
            raise ValueError('unit_source_span_mismatch:'+u['unit_id'])
    untouched_old=[u for u in units if u['source_id'] not in replacement_units]
    untouched_new=[u for u in revised if u['source_id'] not in new_sources]
    if untouched_old!=untouched_new:raise ValueError('untouched_source_units_modified')
    summary=dict(gate='UNIFIED_CORRECTED_SOURCES_FACT_SPLIT_REVIEW_PENDING',source_files=len(new_registry),
        instruments=33,units=len(revised),source_revisions=3,boundary_parser_revisions=1,
        revised_units=sum(u['source_id'] in new_sources for u in revised),
        unchanged_units=len(untouched_old),source_span_errors=0,
        sibling_pdf_parts_preserved=True,original_sources_modified=False,
        authoring_authorized=0,train_admissions=0)
    write_stage(ROOT/'reports/missing12-source-revision-bundle-v1',
        {'source-files.jsonl':new_registry,'answer-units.jsonl':revised,'source-lineage.jsonl':lineage,'summary.json':summary},
        schema='missing12-unified-corrected-source-bundle-v1',
        inputs=[old/'manifest.json',registry_file,boundary/'manifest.json',
                *[s/'manifest.json' for s in stages],Path(__file__),*sorted(pins)],passed=False)
    print(json.dumps(summary))


if __name__=='__main__':main()
