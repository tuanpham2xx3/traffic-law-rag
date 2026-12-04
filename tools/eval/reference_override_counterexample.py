"""Expose why location-only overrides are unsafe; NEVER authorize output."""
from pathlib import Path
from tools.eval.proposition_shadow import read,write,sha
from tools.eval.unit_verification_trial import verifier
from traffic_rag.runtime.legal_claims import build_evidence_claim_plan
from traffic_rag.runtime.referred_location_probe import probe_referred_location

ROOT=Path('reports/unit-verification-next-v1/reference-override-counterexample')


def main():
    if ROOT.exists():raise ValueError('immutable_run_exists')
    contracts=Path('reports/answer-evidence-v1/candidate/contracts.json')
    drafts=Path('reports/answer-evidence-v1/recovery-v1/report.json')
    cid='gqv2_val_039_effective_dates_law_exception'
    c=next(c for c in read(contracts) if c['id']==cid)
    d=next(r['draft'] for r in read(drafts)['rows'] if r['id']==cid)
    if not all(y in d['answer'] for y in ('2025','2026')):raise ValueError('counterexample_anchor')
    swapped=d['answer'].replace('2025','TEMPYEAR').replace('2026','2025').replace('TEMPYEAR','2026')
    probes=[probe_referred_location(claim,chunk,c['question'])
            for claim in build_evidence_claim_plan(c['question']).required_claims
            for chunk in c['admitted_chunks'] if chunk['chunk_id'] in d['citations']]
    if not any(p['target_resolved'] for p in probes):raise ValueError('target_probe_unresolved')
    rows=[]
    for name,answer,expected in [('original',d['answer'],True),('swapped_effective_date_scope',swapped,False)]:
        _,report=verifier(c['question'],answer,d['citations'],c['admitted_chunks'])
        remaining=[i for i in report['issues'] if i['code']!='legal_candidate_claim_citation_missing']
        rows.append({'id':name,'expected_source_relative_support':expected,'answer':answer,
                     'actual_guard_verdict':report['verdict'],'issue_codes':[i['code'] for i in report['issues']],
                     'unsafe_location_only_override_would_pass':not remaining,
                     'may_override_guard':False})
    summary={'provider_calls':0,'promoted':False,'may_override_guard':False,
             'location_only_override_rejected':any(not r['expected_source_relative_support'] and r['unsafe_location_only_override_would_pass'] for r in rows),
             'reason':'both_year_values_exist_but_provision_to_date_assignment_is_wrong'}
    ROOT.mkdir(parents=True)
    write(ROOT,'report.json',{**summary,'rows':rows,'target_probes':probes})
    write(ROOT,'manifest.json',{'pins':{str(p):sha(p) for p in [contracts,drafts,Path(__file__)]}})
    print(summary)


if __name__=='__main__':main()
