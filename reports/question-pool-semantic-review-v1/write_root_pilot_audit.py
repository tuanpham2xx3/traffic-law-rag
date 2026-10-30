"""Record the root's actual independent reading; never generates model reviews."""
import json
from pathlib import Path
from tools.data.question_pool_campaign import rows, sha
from tools.data.question_pool_semantic_review import independent_pilot_gate, verify_review

root = Path(__file__).parent / 'packets-v2'
packets = rows(root / 'pilot.jsonl')
entries = json.loads((root / 'pilot-results.json').read_text(encoding='utf-8'))['reviews']
reasons = {
 'coverage_019429c486407b3e': 'Visible text explicitly names Minister of Health and the health database for both named driver groups; one authority fact answers the bounded question.',
 'coverage_033cc31b3184e60e': 'This is membership yes/no, not a request for the entire list. Visible point a directly lists traffic lights.',
 'amendment-question-001': 'Question explicitly asks according to the amendment excerpt. Its ownership condition and paper/electronic rental-contract alternatives appear together.',
 'amendment-question-002': 'Visible direct-submission branch gives same-working-day checking and written supplementation; facts do not substitute the postal/online one-day branch.',
 's500_0001': 'Visible common penalty lead-in applies to the rescue-vehicle overload point; amount 5 to 10 million and vehicle/action match. This verifies the excerpt, not present-day consolidated validity.',
 's500_0002': 'Visible paragraph identifies enforcement/debt recovery vehicles, missing origin/ownership, refusal to register and referral to auction-deciding place.',
 'amendment-question-003': 'All three requested dimensions are visible: two data categories, three-year storage and explicit exclusion of Article5 clause2. No enumeration outside this bounded clause is required.',
 'amendment-question-009': 'Visible parent clause supplies open unroofed truck and restraint safety; point a supplies at-least-five-ton category and 4.2m, with road-surface measurement stated in parent.',
 'amendment-question-011': 'Visible clause supports 100 percent, central budget, conditional interest and budgeted collection costs. All three question components are represented.',
 'amendment-question-012': 'Question is expressly limited to point a, where exactly the three quoted decree identifiers occur; no claim about all other repeal points.',
 'authoring-v3-02': 'Visible paragraph supports day/night/half-shift maxima and monthly cap for day and half-shift. Full clause also retains four-hour shift and night-time definitions for model access.',
 'authoring-v3-08': 'Visible clause names provincial executive proposer, same-level council decider and Budget Law plus related instruments; all requested roles and accounting basis match.',
}
audits=[]
for p,e in zip(packets,entries,strict=True):
    assert p['id']==e['id']
    rawpath=root/e['raw']; assert sha(rawpath)==e['raw_sha256']
    batch=[q for q in packets if q['packet_sha256'] in e['batch_packet_sha256']]
    reconstructed=verify_review(p,e,json.loads(rawpath.read_text(encoding='utf-8')),batch)
    assert reconstructed==e['decision'] and reconstructed['positive_pass'] is True
    audits.append({'id':p['id'],'packet_sha256':p['packet_sha256'],'fact_revision_sha256':p['fact_revision_sha256'],
                   'reviewer':'Codex /root','positive_pass':True,'reason':reasons[p['id']],
                   'scope':'semantic positive only; no negative/split/admission certification'})
gate=independent_pilot_gate(entries,audits)
assert gate['wave_locked'] is False
for name,value in [('root-independent-audit.json',audits),('root-independent-gate.json',{
    **gate,'pilot_packets_sha256':sha(root/'pilot.jsonl'),'pilot_results_sha256':sha(root/'pilot-results.json'),
    'reviewer':'Codex /root','review_count':len(audits),'semantic_stage_complete':False})]:
    path=root/name
    assert not path.exists(), 'immutable output already exists'
    path.write_text(json.dumps(value,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps(gate))
