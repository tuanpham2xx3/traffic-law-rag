import json
from pathlib import Path
from tools.data.question_pool_campaign import sha,digest
root=Path(__file__).parent
drafts=json.loads((root/'drafts.json').read_text(encoding='utf-8'))
reasons={
 's500_0102':'Three actual certificate categories replace the topic label; all three exactly match the visible enumeration.',
 's500_0165':'Verified Article26 heading establishes the registration facility actor; visible clause5 contains all three recipients and before15January deadline.',
 'coverage_309dd7981b2d544d':'General transport-minister authority and explicit military/police exception now both retained, avoiding incomplete broad authority answer.',
 's500_0109':'Fact now names the facility operating-eligibility certificate, matching the question and source rather than a vehicle inspection certificate.',
 'authoring-v3-02':'Night-shift amount now includes at-least-four-hours and22:00–06:00 definitions; day and half-shift amounts/caps remain exact.',
 's500_0098':'Additional wage-cost fact now includes actual work time and customer confirmation, matching the quoted condition.'}
reviews=[]
for d in drafts:
    assert d['query_complete'] and d['pair_tokens']<=384
    assert all(f['quote'] in d['positive_visible'] for f in d['facts'])
    if d['id']=='s500_0165':
        s=d['source_proof'];p=Path(s['verified_source_path']);assert sha(p)==s['verified_source_sha256']
        text=p.read_text(encoding='utf-8');start=text.index(s['heading_exact'])
        following=text.find('Điều 27.',start)
        assert d['passage'].split('\n\n',1)[1] in text[start:following if following!=-1 else None]
    reviews.append({'id':d['id'],'draft_sha256':digest(d),'fact_revision_sha256':d['fact_revision_sha256'],
        'reviewer':'Codex /root','positive_pass':True,'reason':reasons[d['id']],
        'negative_rejudge_required':True,'train_admitted':False})
out=root/'root-independent-review.json';assert not out.exists()
out.write_text(json.dumps({'reviews':reviews,'drafts_sha256':sha(root/'drafts.json'),'train_admitted':False},ensure_ascii=False,indent=2),encoding='utf-8')
print('6 repair positives independently reviewed; no TRAIN admission')
