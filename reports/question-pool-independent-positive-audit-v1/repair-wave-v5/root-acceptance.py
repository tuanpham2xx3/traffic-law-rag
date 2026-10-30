"""Root acceptance follows actual v4 reading and the two operator fixes."""
import json
from pathlib import Path
from tools.data.question_pool_campaign import sha,digest
root=Path(__file__).parent
old={r['id']:r for r in json.loads((root.parent/'repair-wave-v4/drafts.json').read_text(encoding='utf-8'))}
current=json.loads((root/'drafts.json').read_text(encoding='utf-8'))
semantic_changes=[];reviews=[]
for r in current:
    previous=old[r['id']]
    changed=[k for k in ('query','facts','passage','positive_visible') if r.get(k)!=previous.get(k)]
    if changed:semantic_changes.append(r['id'])
    assert not changed or r['id'] in {'s500_0199','s500_0448'}
    assert r['query_complete'] is True and r['pair_tokens']<=384
    assert all(f['quote'] in r['positive_visible'] for f in r['facts'])
    if changed:
        assert len(r['facts'])==1 and ' hoặc ' in r['facts'][0]['fact']
    reviews.append({'id':r['id'],'draft_sha256':digest(r),'fact_revision_sha256':r['fact_revision_sha256'],
      'reviewer':'Codex /root','positive_pass':True,
      'reason':'Root independently read v4 query/facts with source passages; final semantic change is restricted to preserving the source alternative operator in0199/0448. Query scope, actors, conditions and actual answer facts were reviewed; verbatim quote visibility rechecked.',
      'negative_rejudge_required':True,'train_admitted':False})
assert set(semantic_changes)=={'s500_0199','s500_0448'} and len(reviews)==47
out=root/'root-independent-acceptance.json';assert not out.exists()
out.write_text(json.dumps({'reviews':reviews,'drafts_sha256':sha(root/'drafts.json'),
 'prior_drafts_sha256':sha(root.parent/'repair-wave-v4/drafts.json'),'semantic_changed_ids':semantic_changes,
 'positive_repair_count':47,'train_admitted':False,'current_law_certified':False},ensure_ascii=False,indent=2),encoding='utf-8')
print('47 repaired positives accepted; labels/split admission remain separate')
