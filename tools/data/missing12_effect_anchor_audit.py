"""Verify old amendment phrases exist in bound targets, retaining mismatches."""
import json
import re
from pathlib import Path
from tools.data.all33_answer_units import ROOT,load_jsonl,sha_bytes,write_stage,normalized
from tools.data.all33_wave_authoring_preflight import _verify_stage_manifest


def old_phrases(quote,operation):
    quote=normalized(quote)
    if operation=='insert_phrase':
        return re.findall(r'vào (?:sau|trước) cụm từ [“"]([^”"]+)[”"]',quote)
    phrases=re.findall(r'cụm từ [“"]([^”"]+)[”"]',quote)
    return phrases[:1] if operation=='replace_phrase' else phrases if operation=='remove_phrase' else []


def main():
    stage=ROOT/'reports/missing12-mixed-effect-items-v1'
    errors=_verify_stage_manifest(stage)
    if errors:raise ValueError(errors)
    units_path=ROOT/'reports/all33-coverage-v2-r26-reviewed-extra-facts/02-answer-units/answer-units.jsonl'
    units={u['unit_id']:u for u in load_jsonl(units_path)}
    receipts=[]
    for row in load_jsonl(stage/'effect-items.jsonl'):
        if row['operation'] not in ('insert_phrase','replace_phrase','remove_phrase'):continue
        phrases=old_phrases(row['exact_source_quote'],row['operation'])
        if not phrases:raise ValueError('phrase_extraction_empty:'+row['effect_id'])
        source=ROOT/'data/laws/unified37/v1'/row['source_md']
        data=source.read_bytes();text=data.decode('utf-8-sig')
        if sha_bytes(data)!=row['source_sha256'] or text[row['source_char_start']:row['source_char_end']]!=row['exact_source_quote']:
            raise ValueError('source_effect_span_changed')
        checks=[]
        for phrase in phrases:
            matches=[]
            for witness in row['target_locator_witnesses']:
                for unit_id in witness['unit_ids']:
                    unit=units[unit_id]
                    if normalized(phrase).casefold() in normalized(unit['raw_quote']).casefold():matches.append(unit_id)
            checks.append(dict(old_phrase=phrase,matching_target_unit_ids=sorted(set(matches)),
                               found_in_supplied_target_union=bool(matches)))
        # Union-level matching is diagnostic, not per-locator legal proof.
        receipts.append(dict(effect_id=row['effect_id'],source_quote_sha256=row['source_quote_sha256'],
            operation=row['operation'],phrase_checks=checks,
            verdict='ANCHORS_FOUND_IN_TARGET_UNION' if all(c['found_in_supplied_target_union'] for c in checks) else 'HOLD_TARGET_PHRASE_ALIGNMENT',
            per_locator_alignment_certified=False,authoring_authorized=False))
    summary=dict(gate='ANCHOR_DIAGNOSTIC_NO_AUTHORING',reviewed_items=len(receipts),
        phrase_checks=sum(len(r['phrase_checks']) for r in receipts),
        missing_phrases=sum(not c['found_in_supplied_target_union'] for r in receipts for c in r['phrase_checks']),
        items_requiring_alignment=[r['effect_id'] for r in receipts if r['verdict'].startswith('HOLD')],
        per_locator_alignment_certified=False,authoring_authorized=0,train_admissions=0)
    write_stage(ROOT/'reports/missing12-mixed-effect-anchor-audit-v1',{'anchor-checks.jsonl':receipts,'summary.json':summary},
                schema='missing12-effect-anchor-diagnostic-v1',inputs=[stage/'manifest.json',units_path,Path(__file__)],passed=False)
    print(json.dumps(summary,ensure_ascii=True))


if __name__=='__main__':main()
