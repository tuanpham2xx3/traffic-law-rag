"""Rebase current source catalog and effect witnesses without old-offset reuse."""
import json
from pathlib import Path
from tools.data.all33_answer_units import ROOT,load_jsonl,sha_bytes,write_stage
from tools.data.all33_wave_authoring_preflight import _verify_stage_manifest
from tools.data.missing12_source_revision_bundle import replace_source_rows
from tools.data.missing12_effect_items import numbered_items


def main():
    bundle=ROOT/'reports/missing12-source-revision-bundle-v1'
    correction=ROOT/'reports/missing12-source-corrections-v2/ND-238-2026'
    effects_parent=ROOT/'reports/missing12-mixed-effect-items-v2'
    for stage in (bundle,correction,effects_parent):
        errors=_verify_stage_manifest(stage)
        if errors:raise ValueError(errors)
    registry=load_jsonl(bundle/'source-files.jsonl');old_units=load_jsonl(bundle/'answer-units.jsonl')
    old_source=next(r for r in registry if r['instrument_id']=='ND-238-2026')
    source=load_jsonl(correction/'source-registry-overlay.jsonl')[0]
    replacement=load_jsonl(correction/'answer-units.jsonl')
    for u in replacement:
        u.update(disposition='quarantined',reason='corrected_source_requires_new_fact_and_split_review',
                 semantic_reviewed=False,authoring_authorized=False,train_admitted=False)
    units=replace_source_rows(old_units,{old_source['source_id']:replacement})
    registry=replace_source_rows(registry,{old_source['source_id']:[source]})
    cache={};pins=set()
    reg={r['source_id']:r for r in registry}
    for u in units:
        r=reg[u['source_id']];p=Path(r['markdown_path'])
        if not p.is_absolute():p=ROOT/'data/laws/unified37/v1'/p
        if p not in cache:
            data=p.read_bytes();cache[p]=(sha_bytes(data),data.decode('utf-8-sig'));pins.add(p)
        digest,text=cache[p]
        if digest!=r['markdown_sha256'] or digest!=u['source_sha256'] or text[u['char_start']:u['char_end']]!=u['raw_quote']:
            raise ValueError('rebased_source_span_failed:'+u['unit_id'])
    if len(registry)!=37 or len({r['instrument_id'] for r in registry})!=33:raise ValueError('denominator_changed')
    if [u for u in old_units if u['source_id']!=old_source['source_id']]!=[u for u in units if u['source_id']!=source['source_id']]:
        raise ValueError('unrelated_units_changed')
    lineage=load_jsonl(bundle/'source-lineage.jsonl')
    lineage.append(dict(original_source_id=old_source['source_id'],revised_source_id=source['source_id'],
        original_sha256=old_source['markdown_sha256'],revised_sha256=source['markdown_sha256'],
        change='PDF_page2_missing_amendment_item_restored',receipt_manifest=str(correction/'manifest.json')))
    summary=dict(gate='CORRECTED_SOURCE_BUNDLE_FACT_SPLIT_REVIEW_PENDING',source_files=37,instruments=33,
        units=len(units),source_span_errors=0,updated_source='ND-238-2026',
        unrelated_units_preserved=True,original_sources_modified=False,authoring_authorized=0,train_admissions=0)
    out=ROOT/'reports/missing12-source-revision-bundle-v2'
    write_stage(out,{'source-files.jsonl':registry,'answer-units.jsonl':units,'source-lineage.jsonl':lineage,'summary.json':summary},
        schema='missing12-corrected-source-bundle-v2',inputs=[bundle/'manifest.json',correction/'manifest.json',Path(__file__),*sorted(pins)],passed=False)

    # Re-find source scopes/items in the NEW edition; no copied source offsets.
    scope=next(r for r in load_jsonl(correction/'source-scopes.jsonl') if r['outer_article']=='19')
    item_map={number:(scope['source_char_start']+lo,scope['source_char_start']+hi,quote)
              for number,lo,hi,quote in numbered_items(scope['exact_source_scope'],17)}
    effects=[];rebound=0
    for original in load_jsonl(effects_parent/'effect-items.jsonl'):
        row=dict(original)
        if row['source_instrument']=='ND-238-2026':
            number=row['effect_id'].rsplit('_',1)[1];lo,hi,quote=item_map[number]
            if quote!=row['exact_source_quote']:raise ValueError('unexpected_operative_content_change')
            row.update(source_md=source['markdown_path'],source_sha256=source['markdown_sha256'],
                       source_char_start=lo,source_char_end=hi,source_quote_sha256=sha_bytes(quote.encode()),
                       source_revision_id=source['source_id'])
            rebound+=1
        effects.append(row)
    effect_summary=dict(gate='SOURCE_ITEMS_REBOUND_TARGET_SEMANTIC_REVIEW_PENDING',items=len(effects),
        rebound_items=rebound,operative_quotes_changed=0,source_span_errors=0,
        authoring_authorized=0,train_admissions=0)
    write_stage(ROOT/'reports/missing12-mixed-effect-items-v3',
        {'effect-items.jsonl':effects,'summary.json':effect_summary},schema='missing12-mixed-effect-items-rebased-v3',
        inputs=[effects_parent/'manifest.json',correction/'manifest.json',out/'manifest.json',Path(__file__)],passed=False)
    print(json.dumps(dict(source_bundle=summary,effects=effect_summary)))


if __name__=='__main__':main()
