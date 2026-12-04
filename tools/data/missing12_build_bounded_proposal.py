"""Create reviewed-unit proposal from independently checked scope disposition."""
import json
from pathlib import Path
from collections import Counter,defaultdict
from tools.data.all33_answer_units import ROOT,load_jsonl,sha_bytes,write_stage,normalized
from tools.data.all33_wave_authoring_preflight import _verify_stage_manifest
from tools.data.all33_bounded_revision import PROTECTED_INSTRUMENTS,certify_bounded_revision
from tools.data.all33_semantic_closure import _suspicious_pairs


def main():
    bundle=ROOT/'reports/missing12-source-revision-bundle-v2'
    atomic=ROOT/'reports/missing12-atomic-candidates-v1'
    proof=ROOT/'reports/missing12-scoped-partition-proof-v1'
    review=ROOT/'reports/missing12-scoped-partition-proof-review-v1'
    for s in (bundle,atomic,proof,review):
        if issues:=_verify_stage_manifest(s):raise ValueError(issues)
    reviewed=json.loads((review/'summary.json').read_text(encoding='utf-8'))
    if reviewed.get('gate')!='PASS_FINITE_SELECTED_SCOPE_RESIDUAL_DISPOSITION' or reviewed.get('errors'):
        raise ValueError('independent_scoped_disposition_not_passed')
    facts=load_jsonl(atomic/'atomic-candidates.jsonl');by={r['unit_id']:r for r in facts}
    if len(by)!=50:raise ValueError('not50_source_reviewed_units')
    receipts={r['unit_id']:r for r in load_jsonl(proof/'fact-disjointness.jsonl')}
    if set(receipts)!=set(by) or any(r['status']!='PASS_BOUNDED_RESIDUAL_DISJOINTNESS' for r in receipts.values()):
        raise ValueError('scope_receipts_do_not_cover_exact_selected_units')
    original=load_jsonl(bundle/'answer-units.jsonl');units=[]
    for old in original:
        u=dict(old)
        if u['unit_id'] in by:
            fact=by[u['unit_id']]
            u.update(disposition='eligible',reason='source_reviewed_atomic_focus_and_independently_proved_scoped_disjointness',
                     semantic_reviewed=True,heading_context=normalized(fact['complete_heading']))
            if fact['locator']['quoted_target']:
                inherited=fact['locator']['amendment_lead_witness']['exact_quote']
            elif fact['parent_unit_id']:
                inherited=next(r['raw_quote'] for r in original if r['unit_id']==fact['parent_unit_id'])
            else:inherited=''
            u['inherited_clause_context']=normalized(inherited)
            expected='\n'.join(dict.fromkeys(x for x in (u['heading_context'],u['inherited_clause_context'],u['quote']) if x))
            if expected!=fact['passage']:raise ValueError('source_context_receipt_mismatch')
        else:u.update(disposition='quarantined',reason='outside_this_bounded_source_claim_review',semantic_reviewed=False)
        u.update(authoring_authorized=False,train_admitted=False)
        units.append(u)
    units,summary=certify_bounded_revision(units,protected_instruments=PROTECTED_INSTRUMENTS,expected_instruments=33,minimum_eligible=50)
    summary.update(scope_disposition_kind='independently_verified_selected_fact_and_full_context_disjointness',
                   original_global_declaration_gate_still_STOP=True,full_declarations_certified=False)
    out=ROOT/'reports/missing12-bounded-proposal-v1'
    dispositions=[{k:u[k] for k in ('unit_id','source_id','instrument_id','disposition','reason')} for u in units]
    write_stage(out/'02-answer-units',{'answer-units.jsonl':units,'unit-dispositions.jsonl':dispositions,'summary.json':summary},
        schema='missing12-bounded-reviewed-unit-proposal-v1',inputs=[bundle/'manifest.json',atomic/'manifest.json',proof/'manifest.json',review/'manifest.json',Path(__file__)],passed=True)
    uf_groups=load_jsonl(proof/'family-groups.jsonl');components=[];membership=[];family_owner={}
    for group in uf_groups:
        fs=group['families'];cid='component::'+sha_bytes('\n'.join(sorted(fs)).encode())[:24]
        for f in fs:family_owner[f]=cid
        cu=[u for u in units if u['family'] in set(fs)];eligible=[u for u in cu if u['disposition']=='eligible']
        docs=sorted({u['instrument_id'] for u in cu});protected=set(docs)&PROTECTED_INSTRUMENTS
        if protected and eligible:raise ValueError('protected_component_received_eligible_unit')
        state='quarantined' if protected else 'candidate' if eligible else 'excluded'
        components.append(dict(component_id=cid,families=sorted(fs),instruments=docs,candidate_units=len(eligible),
            disposition=state,reasons=['protected_instrument_component'] if protected else [],
            semantic_duplicate_closure_reviewed=False,train_admitted=False))
    if len(family_owner)!=len({u['family'] for u in units}):raise ValueError('family_ownership_incomplete')
    state_by={c['component_id']:c['disposition'] for c in components}
    for u in units:
        cid=family_owner[u['family']]
        membership.append(dict(unit_id=u['unit_id'],family=u['family'],component_id=cid,component_disposition=state_by[cid]))
    candidate_text=defaultdict(list);factgroups=defaultdict(list)
    by_unit={u['unit_id']:u for u in units}
    for f in facts:
        cid=family_owner[f['family']];u=by_unit[f['unit_id']]
        candidate_text[cid].append(u['inherited_clause_context']+' '+u['quote']);factgroups[cid].append(f)
    pairs=_suspicious_pairs({cid:' '.join(v) for cid,v in candidate_text.items()})
    pair_packet=[dict(left_component_id=a,right_component_id=b,
        left=[dict(fact_id=f['fact_id'],claim=f['atomic_claim'],family=f['family']) for f in factgroups[a]],
        right=[dict(fact_id=f['fact_id'],claim=f['atomic_claim'],family=f['family']) for f in factgroups[b]]) for a,b in sorted(pairs)]
    csummary=dict(gate='SCOPED_COMPONENT_PROPOSAL_SEMANTIC_PAIR_REVIEW_PENDING',components=len(components),
        candidate_components=len(candidate_text),eligible_units=50,suspicious_pairs=len(pairs),
        semantic_duplicate_closure_reviewed=False,original_global_STOP_unchanged=True,authoring_allowed=False)
    write_stage(out/'03-components',{'components.jsonl':components,'unit-membership.jsonl':membership,
        'unresolved-relations.jsonl':load_jsonl(proof/'retained-residuals.jsonl'),
        'semantic-review-packet.jsonl':pair_packet,'summary.json':csummary},
        schema='missing12-scoped-component-proposal-v1',inputs=[out/'02-answer-units/manifest.json',proof/'manifest.json',review/'manifest.json',Path(__file__)],passed=False)
    print(json.dumps(csummary))


if __name__=='__main__':main()
