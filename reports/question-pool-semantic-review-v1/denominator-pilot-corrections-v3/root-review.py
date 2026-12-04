"""Root read the pilot facts/quotes and corrected branches before recording this."""
import json
from pathlib import Path
from tools.data.question_pool_campaign import rows,sha,digest
root=Path(__file__).parent;parent=root.parent
units=rows(root/'proposed-units.jsonl')
packets=[]
for folder,name in [('denominator-pilot-v1','packets.json'),('denominator-complex-pilot-v2','all-packets.json')]:
    d=json.loads((parent/folder/name).read_text(encoding='utf-8'));packets.extend(d)
bodies={}
for p in packets:
    for b in p.get('bodies',p.get('target_bodies',[])):bodies[b['unit_id']]=b['text']
completion=json.loads((parent/'denominator-complex-completion-v3/result.json').read_text(encoding='utf-8'))
packet=json.loads((parent/'denominator-complex-completion-v3/packet.json').read_text(encoding='utf-8'))
for b in packet.get('bodies',packet.get('target_bodies',[])):bodies[b['unit_id']]=b['text']
for u in completion['response']['units']:
    units.append({**u,'id':completion['response']['id']+'::'+u['id'],'canonical_family':'ND-151-2024::dieu_11'})
reviews=[]
for u in units:
    assert u['quote'] in bodies[u['source_unit_id']],u['id']
    dependency='batch_1::p3' in u['id']
    reason=('Reference-only item points to the same article technical-parameter list; retain explicit dependency and do not count an extra standalone answer unit.' if dependency else
      'Root read fact and exact source quote with parent article context. Listed categories/conditions remain intact; no source rewriting or current-law claim. Independent branches are separate while their lists/conditions stay attached.')
    if 'batch_2::p10' in u['id']:reason='Generated Thai fragment replaced with source phrase thông qua; exact source-supported database connection remains intact.'
    if 'batch_3::p1' in u['id']:reason='Four independent information fields retain semicolon separation; legal-basis field no longer incorrectly modifies violation location.'
    if '::branch_' in u['id']:reason='Read full three amendment points: this branch preserves its actor, action, conditions, deadline and delivery channel; heading is separate locator.'
    reviews.append({'id':u['id'],'unit_sha256':digest(u),'reviewer':'Codex /root','source_relative_supported':True,
       'standalone_answer_unit':not dependency,'reason':reason})
out=root/'root-independent-review.json';assert not out.exists()
out.write_text(json.dumps({'reviews':reviews,'source_units_sha256':sha(root/'proposed-units.jsonl'),
 'completion_sha256':sha(parent/'denominator-complex-completion-v3/result.json'),
 'reviewed':len(reviews),'standalone_units':sum(r['standalone_answer_unit'] for r in reviews),
 'pilot_only':True,'whole_corpus_denominator_verified':False},ensure_ascii=False,indent=2),encoding='utf-8')
print(len(reviews))
