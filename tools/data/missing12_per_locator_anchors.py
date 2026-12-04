"""Check every target locator independently; no union-level false pass."""
import json
from pathlib import Path
from tools.data.all33_answer_units import ROOT,load_jsonl,normalized,write_stage,sha_bytes
from tools.data.all33_wave_authoring_preflight import _verify_stage_manifest
from tools.data import missing12_effect_anchor_audit as anchors


def main():
    parent=ROOT/'reports/missing12-mixed-effect-items-v2'
    errors=_verify_stage_manifest(parent)
    if errors:raise ValueError(errors)
    unit_file=ROOT/'reports/all33-coverage-v2-r26-reviewed-extra-facts/02-answer-units/answer-units.jsonl'
    units={u['unit_id']:u for u in load_jsonl(unit_file)}
    rows=[];pins=set()
    for effect in load_jsonl(parent/'effect-items.jsonl'):
        if effect['operation'] not in ('insert_phrase','replace_phrase','remove_phrase'):continue
        phrases=anchors.old_phrases(effect['exact_source_quote'],effect['operation'])
        if not phrases:raise ValueError('missing_old_phrase')
        for witness in effect['target_locator_witnesses']:
            wanted=phrases
            if effect['effect_id']=='ND-238-2026::outer_article_19::item_12':
                # Source item12 explicitly removes a different phrase in clause18
                # than in clause7. Never let one target satisfy the other.
                wanted=[phrases[1] if witness['locator']=='điểm đ khoản 18 Điều 32' else phrases[0]]
            checks=[]
            for phrase in wanted:
                matching=[]
                for uid in witness['unit_ids']:
                    u=units[uid];path=ROOT/'data/laws/unified37/v1'/u['source_md'];pins.add(path)
                    data=path.read_bytes();text=data.decode('utf-8-sig')
                    if sha_bytes(data)!=u['source_sha256'] or text[u['char_start']:u['char_end']]!=u['raw_quote']:
                        raise ValueError('target_binding_changed')
                    if normalized(phrase).casefold() in normalized(u['raw_quote']).casefold():matching.append(uid)
                checks.append(dict(phrase=phrase,matching_unit_ids=matching,found=bool(matching)))
            rows.append(dict(effect_id=effect['effect_id'],target_locator=witness['locator'],
                source_quote_sha256=effect['source_quote_sha256'],target_family=witness['family'],
                checks=checks,verdict='PASS_LITERAL_ANCHOR_AT_LOCATOR' if all(c['found'] for c in checks) else 'HOLD_ANCHOR_NOT_AT_LOCATOR',
                legal_effect_semantics_certified=False,authoring_authorized=False))
    summary=dict(gate='PER_LOCATOR_LITERAL_ANCHOR_AUDIT',locators_checked=len(rows),
        passed=sum(r['verdict'].startswith('PASS') for r in rows),
        held=[dict(effect_id=r['effect_id'],target_locator=r['target_locator']) for r in rows if r['verdict'].startswith('HOLD')],
        authoring_authorized=0,train_admissions=0,
        limits=['Literal phrase binding only; does not certify temporal validity or legal effects',
                'Replaced/inserted new rule content still needs semantic review',
                'Form and repeal-only effects are not part of this phrase audit'])
    write_stage(ROOT/'reports/missing12-per-locator-anchors-v1',{'locator-checks.jsonl':rows,'summary.json':summary},
        schema='missing12-per-locator-literal-anchor-audit-v1',
        inputs=[parent/'manifest.json',unit_file,Path(anchors.__file__),Path(__file__),*sorted(pins)],passed=False)
    print(json.dumps(summary,ensure_ascii=True))


if __name__=='__main__':main()
