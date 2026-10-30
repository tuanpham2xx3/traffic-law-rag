"""Root independently inspected these six controls and their direct evidence."""
import hashlib,json
from pathlib import Path
from tools.data.question_pool_campaign import sha
from tools.data.question_pool_semantic_review import STRICT_PROMPT,strict_adjudicate
root=Path(__file__).parent
packets=json.loads((root/'packets.json').read_text(encoding='utf-8'))
result=json.loads((root/'revalidated-results.json').read_text(encoding='utf-8'))
reasons={
 's500_0116':'Reject: query authority SởGTVT is absent from visible duty clause; action alone does not establish actor.',
 's500_0342':'Reject: same missing actor, despite valid inspection and certification wording.',
 's500_0472':'Reject: fact is a topic description while quote contains concrete arrangement/restraint/danger/view/lights/plate obligations.',
 'coverage_019429c486407b3e':'Accept: exact visible Minister of Health quote establishes named authority and database task.',
 'coverage_033cc31b3184e60e':'Accept: visible road-signal list expressly includes traffic lights; bounded membership question.',
 'amendment-question-001':'Accept: visible ownership condition and rental-contract paper/electronic alternatives directly answer source-relative question.'}
reviews=[]
for i,e in enumerate(result['reviews']):
    p=packets[i];assert p['id']==e['id']
    path=root/e['raw'];assert sha(path)==e['raw_sha256']
    raw=json.loads(path.read_text(encoding='utf-8'));assert raw['ok'] is True
    batch=packets[(i//2)*2:(i//2)*2+2]
    prompt=STRICT_PROMPT+json.dumps(batch,ensure_ascii=False)
    assert hashlib.sha256(prompt.encode()).hexdigest()==e['prompt_sha256']
    found=[v for v in raw['response']['reviews'] if v['id']==e['id']]
    assert found==[e['verdict']]
    decision=strict_adjudicate({**p,'negatives':[]},found[0]);assert decision==e['decision']
    expected=e['id'] not in {'s500_0116','s500_0342','s500_0472'}
    assert decision['schema_valid'] and decision['positive_pass']==expected
    reviews.append({'id':e['id'],'packet_sha256':e['packet_sha256'],'positive_pass':expected,'reviewer':'Codex /root','reason':reasons[e['id']]})
gate={'reviewer':'Codex /root','controls_independently_reviewed':reviews,'control_gate_passed':True,
 'wave_locked':False,'semantic_stage_passed':False,'revalidated_results_sha256':sha(root/'revalidated-results.json'),
 'packets_sha256':sha(root/'packets.json'),'prompt_sha256':sha(root/'prompt.txt'),
 'scope':'Allows bounded full original-packet rejudge only; no training admission.'}
out=root/'root-independent-gate.json';assert not out.exists()
out.write_text(json.dumps(gate,ensure_ascii=False,indent=2),encoding='utf-8')
print('6/6 independently checked; full rejudge permitted')
