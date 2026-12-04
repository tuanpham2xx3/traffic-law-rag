"""Read-only exact-source and temporal contract check; no admission authority."""
import json
from pathlib import Path
from tools.data.all33_answer_units import ROOT,load_jsonl,sha_bytes
from tools.data.all33_wave_authoring_preflight import _verify_stage_manifest


def temporal_contract_errors(rows):
    errors=[];seen=[]
    for r in rows:
        if r['operation']!='deferred_commencement':continue
        t=r['target'];clause=t.get('clause');seen.append(clause)
        if t.get('instrument_id')!='TT-105-2026-BCA' or t.get('article')!='1' or t.get('point') is not None:
            errors.append('wrong_deferred_target')
        if r.get('effective_from')!='2027-07-01':errors.append('wrong_deferred_date:'+str(clause))
    if sorted(seen)!=['1','2','3']:errors.append('deferred_clause_set_incomplete')
    return errors


def witness_errors(w):
    path=Path(w['source_md']);data=path.read_bytes();text=data.decode('utf-8-sig')
    errors=[]
    if sha_bytes(data)!=w['source_sha256']:errors.append('source_hash_changed')
    lo=w['char_start'];hi=w['char_end']
    if not 0<=lo<hi<=len(text):errors.append('invalid_quote_bounds')
    quote=text[lo:hi]
    if quote!=w['exact_quote'] or sha_bytes(quote.encode())!=w['quote_sha256']:errors.append('exact_quote_changed')
    if not w['unit_ids']:errors.append('missing_unit_binding')
    return errors


def main():
    stage=ROOT/'reports/missing12-tt105-typed-effects-v1'
    errors=_verify_stage_manifest(stage)
    rows=load_jsonl(stage/'typed-effects.jsonl');held=load_jsonl(stage/'held-form-scopes.jsonl')
    errors+=temporal_contract_errors(rows)
    for r in rows:
        for side in ('source','target'):
            errors += [r['effect_id']+':'+side+':'+e for e in witness_errors(r[side])]
        if r['authoring_authorized'] is not False:errors.append('unexpected_authoring')
        if r['operation']=='ceases_effect' and r['effective_from']!='2026-07-01':errors.append('wrong_cessation_date')
        if r['operation']=='continues_temporarily' and r['effective_through_inclusive']!='2027-06-30':errors.append('wrong_temporary_end')
    for r in held:errors+=witness_errors(r['source'])
    if len(rows)!=21 or len(held)!=2:errors.append('reviewed_effect_set_changed')
    if sum(r['operation']=='ceases_effect' for r in rows)!=4:errors.append('cessation_scope_set_incomplete')
    if sum(r['operation']=='continues_temporarily' for r in rows)!=5:errors.append('continuation_scope_set_incomplete')
    print(json.dumps(dict(gate='PASS_TT105_PINNED_TYPED_EFFECTS_ONLY' if not errors else 'FAIL',
        effects=len(rows),held_form_scopes=len(held),errors=errors,authoring_authorized=0,current_law_certified=False)))
    raise SystemExit(bool(errors))


if __name__=='__main__':main()
