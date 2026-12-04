"""Rebind and rejudge the exact mixed effects after a pinned PDF correction."""
import json
from pathlib import Path
from tools.data.all33_answer_units import ROOT,load_jsonl,sha_bytes,write_stage,normalized
from tools.data.all33_wave_authoring_preflight import _verify_stage_manifest
from tools.data import missing12_effect_anchor_audit as anchors


def main():
    old=ROOT/'reports/missing12-mixed-effect-items-v1'
    correction=ROOT/'reports/missing12-source-corrections-v1/ND-238-2026'
    for stage in (old,correction):
        errors=_verify_stage_manifest(stage)
        if errors:raise ValueError(errors)
    revised_source=correction/'ND-238-2026.md';data=revised_source.read_bytes();text=data.decode('utf-8-sig')
    units_path=ROOT/'reports/all33-coverage-v2-r26-reviewed-extra-facts/02-answer-units/answer-units.jsonl'
    units={u['unit_id']:u for u in load_jsonl(units_path)}
    rows=[];checks=[];changed_quotes=[]
    for original in load_jsonl(old/'effect-items.jsonl'):
        row=dict(original)
        if row['source_instrument']=='ND-238-2026':
            quote=text[row['source_char_start']:row['source_char_end']]
            if quote!=row['exact_source_quote']:changed_quotes.append(row['effect_id'])
            row.update(source_md=str(revised_source.resolve()),source_sha256=sha_bytes(data),
                       exact_source_quote=quote,source_quote_sha256=sha_bytes(quote.encode()))
            row['source_revision_id']='ND-238-2026::semicolon-restored-v1'
        rows.append(row)
        if row['operation'] not in ('insert_phrase','replace_phrase','remove_phrase'):continue
        phrases=anchors.old_phrases(row['exact_source_quote'],row['operation'])
        if not phrases:raise ValueError('empty_anchor_extraction')
        phrase_checks=[]
        for phrase in phrases:
            found=sorted({i for w in row['target_locator_witnesses'] for i in w['unit_ids']
                          if normalized(phrase).casefold() in normalized(units[i]['raw_quote']).casefold()})
            phrase_checks.append(dict(old_phrase=phrase,matching_target_unit_ids=found,found_in_target_union=bool(found)))
        checks.append(dict(effect_id=row['effect_id'],source_quote_sha256=row['source_quote_sha256'],
            phrase_checks=phrase_checks,verdict='ANCHORS_FOUND_IN_TARGET_UNION' if all(c['found_in_target_union'] for c in phrase_checks) else 'HOLD',
            per_locator_alignment_certified=False,authoring_authorized=False))
    if changed_quotes!=['ND-238-2026::outer_article_19::item_12']:
        raise ValueError('unexpected_effect_quote_changes:'+str(changed_quotes))
    missing=sum(not c['found_in_target_union'] for r in checks for c in r['phrase_checks'])
    summary=dict(gate='REJUDGED_SOURCE_RELATIVE_ANCHORS_ONLY',effect_items=len(rows),
        rejudged_phrase_items=len(checks),phrase_checks=sum(len(r['phrase_checks']) for r in checks),
        missing_phrases=missing,changed_effect_quotes=changed_quotes,
        unresolved_appendix_locators=sum(len(r['unresolved_target_locators']) for r in rows),
        per_locator_alignment_certified=False,authoring_authorized=0,train_admissions=0,
        limits=['Union-level anchor checks do not certify every locator separately',
                'Seven appendix targets remain outside the current unit ledger',
                'No declaration closed or question authorized by this stage'])
    write_stage(ROOT/'reports/missing12-mixed-effect-items-v2',
        {'effect-items.jsonl':rows,'anchor-checks.jsonl':checks,'summary.json':summary},
        schema='missing12-mixed-effects-pdf-correction-rejudgment-v2',
        inputs=[old/'manifest.json',correction/'manifest.json',revised_source,units_path,
                Path(anchors.__file__),Path(__file__)],passed=False)
    print(json.dumps(summary,ensure_ascii=True))


if __name__=='__main__':main()
